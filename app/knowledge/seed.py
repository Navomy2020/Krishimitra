"""Load Member B's knowledge CSVs into the tables of docs/contracts/schema.sql.

    python app/knowledge/seed.py --data docs/contracts/samples --dry-run
    python app/knowledge/seed.py --data docs/contracts/samples --dsn postgresql://user:pass@host/db

The DSN may also come from the DATABASE_URL environment variable.

* Everything runs in one transaction: any error leaves the database unchanged.
* Rows are inserted or updated, never deleted. A row removed from a CSV stays in
  the database until someone removes it there.
* Nothing is invented: empty cells become NULL, missing classes are only reported.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLASS_NAMES = ROOT / "disease_classifier_v1" / "class_names.json"

WEIGHTS = {"always": Decimal("0.9"), "often": Decimal("0.6"),
           "sometimes": Decimal("0.3"), "rarely": Decimal("0.05")}
FIVE_DP = Decimal("0.00001")

# CSV file -> (table, primary key, {CSV column: table column}), in foreign-key order.
# CSV columns not listed here stay in the CSV only.
TABLES = {
    "diseases": ("diseases", ["id"],
                 {c: c for c in "id name_en name_ml pathogen plant_part pop_ref".split()}),
    "questions": ("symptom_questions", ["id"],
                  {c: c for c in "id text_key image_hint_url separates evidence_ref".split()}),
    "question_options": ("question_options", ["question_id", "option_id"],
                         {c: c for c in "question_id option_id label_key image_hint_url".split()}),
    "likelihoods": ("likelihoods", ["disease_id", "question_id", "option_id"],
                    {c: c for c in "disease_id question_id option_id level pop_ref reviewed_by".split()}),
    "treatments": ("treatments", ["id"],
                   {c: c for c in ("id disease_id type application product rate_per_l rate_per_ha "
                                   "rate_per_ha_max rate_unit water_l_per_ha repeat_days phi_days "
                                   "stage_min stage_max organic pop_ref reviewed_by").split()}),
    "preventive_measures": ("preventive_measures", ["id"],
                            {c: c for c in "id disease_id text_key pop_ref".split()}),
}


class SeedError(Exception):
    pass


def read_csv(path: Path, required: list[str], key: list[str]) -> list[dict]:
    """Rows as dicts, empty cells as None. Fails on missing columns or repeated keys."""
    if not path.is_file():
        raise SeedError(f"{path} not found")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise SeedError(f"{path.name}: missing columns {missing}")
        rows, seen = [], set()
        for line, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise SeedError(f"{path.name} line {line}: wrong number of cells")
            row = {k: (v if v != "" else None) for k, v in row.items()}
            pk = tuple(row[c] for c in key)
            if None in pk or pk in seen:
                raise SeedError(f"{path.name} line {line}: empty or repeated key {pk}")
            seen.add(pk)
            rows.append(row)
    return rows


def add_probabilities(likelihoods: list[dict], options: list[dict]) -> None:
    """Set row['p'] from the level words, normalised per (disease, question)."""
    option_ids: dict[str, set[str]] = {}
    for o in options:
        option_ids.setdefault(o["question_id"], set()).add(o["option_id"])

    groups: dict[tuple[str, str], list[dict]] = {}
    for row in likelihoods:
        if row["level"] not in WEIGHTS:
            raise SeedError(f"likelihoods: unknown level {row['level']!r}")
        groups.setdefault((row["disease_id"], row["question_id"]), []).append(row)

    for (disease, question), rows in groups.items():
        expected = option_ids.get(question, set())
        # A partial set of options would normalise to wrong probabilities.
        if len(expected) < 2 or {r["option_id"] for r in rows} != expected:
            raise SeedError(f"likelihoods: ({disease}, {question}) must have one row for each "
                            f"of at least two options: {sorted(expected)}")
        total = sum(WEIGHTS[r["level"]] for r in rows)
        for r in rows:
            r["p"] = (WEIGHTS[r["level"]] / total).quantize(FIVE_DP)
        # Put the rounding remainder on the largest option so the sum is exactly 1.
        max(rows, key=lambda r: r["p"])["p"] += 1 - sum(r["p"] for r in rows)


def load(data: Path) -> tuple[dict[str, list[dict]], list[str]]:
    """Read and check the CSVs. Returns (rows per file, warnings)."""
    tables = {name: read_csv(data / f"{name}.csv", list(columns), key)
              for name, (_, key, columns) in TABLES.items()}
    classes = json.loads(CLASS_NAMES.read_text(encoding="utf-8"))
    disease_ids = {r["id"] for r in tables["diseases"]}

    unknown = sorted(disease_ids - set(classes))
    if unknown:
        raise SeedError(f"diseases: ids not in class_names.json: {unknown}")

    # `separates` is an array in the database, so no foreign key protects it.
    for q in tables["questions"]:
        q["separates"] = (q["separates"] or "").split(";") if q["separates"] else []
        bad = [d for d in q["separates"] if d not in disease_ids]
        if bad:
            raise SeedError(f"questions: {q['id']} separates unknown diseases {bad}")

    add_probabilities(tables["likelihoods"], tables["question_options"])

    warnings = []
    absent = [c for c in classes if c not in disease_ids]
    if absent:
        warnings.append(f"{len(absent)} of {len(classes)} classes have no disease row, so the "
                        f"engine cannot run yet: {', '.join(absent)}")
    for name in ("likelihoods", "treatments"):
        unreviewed = sum(r["reviewed_by"] is None for r in tables[name])
        if unreviewed:
            warnings.append(f"{unreviewed} of {len(tables[name])} {name} rows are not expert-reviewed")
    return tables, warnings


def upsert_sql(table: str, columns: list[str], key: list[str]) -> str:
    # All names come from TABLES above; values are always passed as parameters.
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c not in key)
    return (f"INSERT INTO {table} ({', '.join(columns)}) "
            f"VALUES ({', '.join(['%s'] * len(columns))}) "
            f"ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}")


def seed(dsn: str, tables: dict[str, list[dict]]) -> None:
    import psycopg  # imported here so --dry-run works without the driver

    with psycopg.connect(dsn) as conn:  # commits on success, rolls back on error
        with conn.cursor() as cur:
            for name, (table, key, mapping) in TABLES.items():
                columns = list(mapping.values())
                sources = list(mapping)
                if name == "likelihoods":
                    columns.append("p")
                    sources.append("p")
                if tables[name]:
                    cur.executemany(upsert_sql(table, columns, key),
                                    [[row[c] for c in sources] for row in tables[name]])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Load the knowledge CSVs into PostgreSQL.")
    ap.add_argument("--data", required=True, type=Path, help="folder with the six CSV files")
    ap.add_argument("--dsn", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--dry-run", action="store_true", help="check the CSVs, do not connect")
    args = ap.parse_args(argv)
    if not args.dry_run and not args.dsn:
        ap.error("give --dsn or set DATABASE_URL (or use --dry-run)")

    try:
        tables, warnings = load(args.data)
        for w in warnings:
            print("WARN ", w)
        if not args.dry_run:
            seed(args.dsn, tables)
    except SeedError as e:
        print("ERROR", e, file=sys.stderr)
        return 1
    except Exception as e:
        if type(e).__module__.split(".")[0] != "psycopg":
            raise
        print("ERROR database:", e, file=sys.stderr)
        return 1

    counts = ", ".join(f"{TABLES[n][0]}={len(rows)}" for n, rows in tables.items())
    print(("Checked (nothing written): " if args.dry_run else "Loaded: ") + counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
