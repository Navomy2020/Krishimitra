"""Integration test: schema.sql + B's CSVs + seed.py + C's engine interface.

Needs a PostgreSQL server whose user may create databases:

    set TEST_DATABASE_URL=postgresql://user:password@localhost:5432/postgres
    python -m pytest tests/knowledge -v

A throwaway database is created and dropped; the database in the URL is not
written to. Without TEST_DATABASE_URL these tests are SKIPPED, not passed.
"""

from __future__ import annotations

import csv
import os
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "docs" / "contracts"
SAMPLES = CONTRACTS / "samples"
sys.path[:0] = [str(ROOT / "app" / "knowledge"), str(CONTRACTS)]

URL = os.environ.get("TEST_DATABASE_URL")
if not URL:
    pytest.skip("TEST_DATABASE_URL is not set", allow_module_level=True)

import psycopg  # noqa: E402
from psycopg.conninfo import make_conninfo  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

import seed  # noqa: E402
from engine_interface import Ask, Context, EngineConfig, Escalate, UnknownQuestion  # noqa: E402
from stub_engine import StubEngine  # noqa: E402


def csv_rows(name: str) -> list[dict[str, str]]:
    with (SAMPLES / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def conn():
    name = f"krishi_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name} ENCODING 'UTF8' TEMPLATE template0")
        try:
            dsn = make_conninfo(URL, dbname=name)
            with psycopg.connect(dsn, autocommit=True) as c:
                c.execute((CONTRACTS / "schema.sql").read_text(encoding="utf-8"))
            assert seed.main(["--data", str(SAMPLES), "--dsn", dsn]) == 0
            with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as c:
                yield c
        finally:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


def same(cell: str, value: object) -> bool:
    """Does the database value say the same as the CSV cell?"""
    if cell == "":
        return value is None
    if isinstance(value, bool):
        return cell == ("true" if value else "false")
    if isinstance(value, (int, Decimal)):
        return Decimal(cell) == value
    if isinstance(value, list):
        return cell.split(";") == value
    return cell == value


@pytest.mark.parametrize("name", list(seed.TABLES))
def test_every_csv_value_is_in_the_database(conn, name: str) -> None:
    table, key, columns = seed.TABLES[name]
    stored = {tuple(r[k] for k in key): r for r in conn.execute(f"SELECT * FROM {table}")}
    expected = csv_rows(name)
    assert set(stored) == {tuple(r[k] for k in key) for r in expected}
    for row in expected:
        db = stored[tuple(row[k] for k in key)]
        wrong = {c: (row[c], db[t]) for c, t in columns.items() if not same(row[c], db[t])}
        assert not wrong, f"{table} {[row[k] for k in key]}: (csv, database) {wrong}"


def test_probabilities_follow_the_level_words(conn) -> None:
    weight = {"always": 0.9, "often": 0.6, "sometimes": 0.3, "rarely": 0.05}
    rows = conn.execute("SELECT * FROM likelihoods").fetchall()
    assert rows
    for r in rows:
        group = [x for x in rows if (x["disease_id"], x["question_id"])
                 == (r["disease_id"], r["question_id"])]
        assert sum(x["p"] for x in group) == 1
        expected = weight[r["level"]] / sum(weight[x["level"]] for x in group)
        assert float(r["p"]) == pytest.approx(expected, abs=2e-5)


def test_seeding_twice_changes_nothing(conn) -> None:
    def snapshot():
        return {t: conn.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"]
                for t, _, _ in seed.TABLES.values()}

    before = snapshot()
    assert seed.main(["--data", str(SAMPLES), "--dsn",
                      make_conninfo(URL, dbname=conn.info.dbname)]) == 0
    assert snapshot() == before


class DbRepo:
    """TEST-ONLY KnowledgeRepo. The real one belongs to member A."""

    def __init__(self, conn) -> None:
        self.conn = conn

    def _column(self, sql: str, *params: str) -> list:
        return [next(iter(r.values())) for r in self.conn.execute(sql, params)]

    def diseases(self):
        return self._column("SELECT id FROM diseases ORDER BY id")

    def questions(self):
        return self._column("SELECT id FROM symptom_questions ORDER BY id")

    def options(self, question_id):
        found = self._column("SELECT option_id FROM question_options "
                             "WHERE question_id = %s ORDER BY option_id", question_id)
        if not found:
            raise UnknownQuestion(question_id)
        return found

    def likelihood(self, disease_id, question_id, option_id):
        found = self._column("SELECT p FROM likelihoods WHERE disease_id = %s "
                             "AND question_id = %s AND option_id = %s",
                             disease_id, question_id, option_id)
        return float(found[0]) if found else 1 / len(self.options(question_id))

    # No data source is agreed for the two priors yet, so both are uniform here.
    def train_prior(self):
        return {d: 1 / len(self.diseases()) for d in self.diseases()}

    def context_prior(self, stage, season, variety):
        return self.train_prior()


def test_engine_can_run_a_question_session_from_the_database(conn) -> None:
    """Uses the stub engine: checks that data can be read, NOT that a diagnosis is right."""
    repo, engine, cfg = DbRepo(conn), StubEngine(), EngineConfig()
    ctx = Context(date(2026, 6, 15), "virippu", None, date(2026, 7, 20))
    step = engine.start_symptom_only(ctx, repo, cfg)
    asked = []
    while isinstance(step, Ask):
        q = step.question_id
        asked.append(q)
        for d in repo.diseases():
            assert sum(repo.likelihood(d, q, o) for o in repo.options(q)) == pytest.approx(1)
        step = engine.answer(step.state, q, repo.options(q)[0], repo, cfg)
    assert asked == sorted(r["id"] for r in csv_rows("questions"))
    assert isinstance(step, Escalate)
