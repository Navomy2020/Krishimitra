#!/usr/bin/env python3
"""check_samples.py - Member B contract checker (Day 0 / B5).

Checks the Member B CSV tables, the sample plan and the message keys they use.
Needs only the Python standard library plus `jsonschema`.

Usage (from docs/contracts/):
    python check_samples.py
    python check_samples.py --samples samples --plan plan_sample_blast.json
    python check_samples.py --keys message_keys_b.yaml --keys message_keys.yaml
    python check_samples.py --samples ../../knowledge --no-plan   (real data folder)

Exit code 0 = no errors, 1 = errors found. WARN lines do not fail the run.

Message keys are read with a small text scan, NOT a YAML parser (PyYAML is not
allowed here). The YAML files themselves are checked by Member D's check_keys.py.
"""
import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

try:
    import jsonschema
except ImportError:
    sys.exit("jsonschema is required: pip install jsonschema")

HERE = Path(__file__).resolve().parent

# The 10 classes of the CNN (class_names.json order). Keep in sync with Member C.
CLASSES = ["bacterial_leaf_blight", "bacterial_leaf_streak", "bacterial_panicle_blight",
           "blast", "brown_spot", "dead_heart", "downy_mildew", "hispa", "normal", "tungro"]
# source_ids from data/sources/SOURCES.md
SOURCES = {"KAU-POP", "KAU-POP-ML", "IRRI", "IRRI-KB", "IIRR", "CRRI", "CRRI-2", "COMPENDIUM"}

COLUMNS = {
    "diseases.csv": ["id", "name_en", "name_ml", "pathogen", "plant_part", "pop_ref"],
    "questions.csv": ["id", "text_key", "image_hint", "separates", "evidence_ref"],
    "question_options.csv": ["question_id", "option_id", "label_key", "image_hint"],
    "likelihoods.csv": ["disease_id", "question_id", "option_id", "level", "evidence_ref",
                        "evidence_note", "reviewed_by"],
    "treatments.csv": ["id", "disease_id", "type", "application", "product", "rate_per_l",
                       "rate_per_ha", "rate_per_ha_max", "rate_unit", "water_l_per_ha",
                       "repeat_days", "phi_days", "stage_min_das", "stage_max_das", "organic",
                       "pop_ref", "reviewed_by", "notes"],
    "preventive_measures.csv": ["id", "disease_id", "text_key", "pop_ref"],
}

CITE_RE = re.compile(r"^([A-Z0-9][A-Z0-9-]*) p\.[0-9]+(-[0-9]+)?$")
KEY_RE = re.compile(r"^[a-z0-9_]+(?:\.[a-z0-9_]+)+$")  # same as D's check_keys.py
LEVELS = {"always", "often", "sometimes", "rarely"}
PLANT_PARTS = {"leaf", "stem", "panicle", "hill"}
TYPES = {"chemical", "biological", "cultural"}
APPLICATIONS = {"spray", "soil", "seed"}
RATE_UNITS = {"g", "ml", "kg", "litre"}

errors, warnings = [], []


def err(where, msg):
    errors.append(f"{where}: {msg}")


def warn(where, msg):
    warnings.append(f"{where}: {msg}")


def read_csv(path):
    """Return (header, rows). Rows are dicts with '_line' added."""
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        err(path.name, "file starts with a BOM; save as UTF-8 without BOM")
    if b"\r" in raw:
        if b"\r" in raw.replace(b"\r\n", b""):
            err(path.name, "file has a stray CR character; use LF line endings")
        else:
            warn(path.name, "CRLF line endings in the working copy (Git on Windows converts them; "
                            "the committed copy is LF, which is what the contract requires)")
    text = raw.decode("utf-8-sig")
    reader = csv.reader(text.splitlines())
    rows = list(reader)
    if not rows:
        err(path.name, "file is empty")
        return [], []
    header, out = rows[0], []
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != len(header):
            err(f"{path.name} line {i}", f"{len(r)} cells, header has {len(header)}")
            continue
        d = dict(zip(header, r))
        d["_line"] = i
        out.append(d)
    return header, out


def cite_ok(value):
    m = CITE_RE.match(value or "")
    return bool(m) and m.group(1) in SOURCES


def number(value, where, col, minimum=0, strict=False):
    if value == "":
        return None
    try:
        n = float(value)
    except ValueError:
        err(where, f"{col} '{value}' is not a number")
        return None
    if n < minimum or (strict and n == minimum):
        err(where, f"{col} {value} must be {'>' if strict else '>='} {minimum}")
    return n


def integer(value, where, col, minimum=0):
    if value == "":
        return None
    if not re.fullmatch(r"[0-9]+", value):
        err(where, f"{col} '{value}' is not a whole number")
        return None
    n = int(value)
    if n < minimum:
        err(where, f"{col} {n} must be >= {minimum}")
    return n


def scan_keys(path):
    """Text scan of a message-key YAML. Returns {key: {param_name: type}}."""
    keys, cur, in_params = {}, None, False
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.]+):\s*$", line)
        if m:
            cur, in_params = m.group(1), False
            if cur in keys:
                err(path.name, f"duplicate key {cur}")
            keys.setdefault(cur, {})
            continue
        if cur is None:
            continue
        if re.match(r"^  params:\s*\{\}\s*$", line):
            in_params = False
        elif re.match(r"^  params:\s*$", line):
            in_params = True
        elif in_params:
            pm = re.match(r"^    ([A-Za-z0-9_]+):\s*(\S+)\s*$", line)
            if pm:
                keys[cur][pm.group(1)] = pm.group(2)
            else:
                in_params = False
    return keys


def param_type_ok(ptype, value):
    if ptype == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if ptype.startswith("decimal"):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if ptype == "date":
        try:
            date.fromisoformat(value)
            return isinstance(value, str)
        except (TypeError, ValueError):
            return False
    if ptype == "unit_key":
        return isinstance(value, str) and value.startswith("unit.")
    return isinstance(value, str) and value != ""


def check_key_use(where, key, params, catalogue):
    if not KEY_RE.match(key):
        err(where, f"'{key}' is not a valid key")
        return
    if key not in catalogue:
        err(where, f"key '{key}' not found in the message key files")
        return
    declared = catalogue[key]
    params = params or {}
    if set(params) != set(declared):
        err(where, f"{key}: params {sorted(params)} differ from declared {sorted(declared)}")
        return
    for name, value in params.items():
        if not param_type_ok(declared[name], value):
            err(where, f"{key}: param {name}={value!r} does not match type {declared[name]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", default=str(HERE / "samples"))
    ap.add_argument("--plan", default=str(HERE / "plan_sample_blast.json"))
    ap.add_argument("--schema", default=str(HERE / "plan.schema.json"))
    ap.add_argument("--no-plan", action="store_true",
                    help="skip the sample plan (use for the empty or real knowledge/ folder)")
    ap.add_argument("--gaps", default=str(HERE.parent.parent / "data" / "sources" / "GAPS.md"))
    ap.add_argument("--keys", action="append",
                    help="message key YAML (repeat). Default: message_keys_b.yaml and message_keys.yaml here")
    a = ap.parse_args()
    sdir = Path(a.samples)

    # ---- message key catalogue -------------------------------------------
    key_files = [Path(k) for k in a.keys] if a.keys else \
        [p for p in (HERE / "message_keys_b.yaml", HERE / "message_keys.yaml") if p.exists()]
    if not key_files:
        err("keys", "no message key file found")
    catalogue, owner = {}, {}
    for kf in key_files:
        for k, p in scan_keys(kf).items():
            if k in catalogue:
                warn("keys", f"{k} is defined in both {owner[k]} and {kf.name} (remove one before merging; D's checker rejects duplicates)")
            catalogue[k] = p
            owner[k] = kf.name

    # ---- rule 1: headers --------------------------------------------------
    tables = {}
    for fname, cols in COLUMNS.items():
        path = sdir / fname
        if not path.exists():
            err(fname, "file missing")
            tables[fname] = []
            continue
        header, rows = read_csv(path)
        if header != cols:
            err(fname, f"header mismatch.\n      expected: {','.join(cols)}\n      found:    {','.join(header)}")
        tables[fname] = rows

    diseases, questions = tables["diseases.csv"], tables["questions.csv"]
    options, likes = tables["question_options.csv"], tables["likelihoods.csv"]
    treats, prevs = tables["treatments.csv"], tables["preventive_measures.csv"]

    # ---- diseases ---------------------------------------------------------
    dis_ids = set()
    for r in diseases:
        w = f"diseases.csv line {r['_line']}"
        if r["id"] in dis_ids:
            err(w, f"duplicate id {r['id']}")
        dis_ids.add(r["id"])
        if r["id"] not in CLASSES:
            err(w, f"id '{r['id']}' is not one of the 10 class names")
        if not r["name_en"]:
            err(w, "name_en is empty")
        if r["id"] != "normal":
            for c in ("pathogen", "plant_part"):
                if not r[c]:
                    err(w, f"{c} is empty")
            if r["plant_part"] and r["plant_part"] not in PLANT_PARTS:
                err(w, f"plant_part '{r['plant_part']}' not in {sorted(PLANT_PARTS)}")
        if r["pop_ref"] and not cite_ok(r["pop_ref"]):
            err(w, f"pop_ref '{r['pop_ref']}' is not '<source_id> p.<page>'")
        if not r["pop_ref"]:
            warn(w, "no pop_ref; a GAPS.md entry must exist")
        if r["name_ml"]:
            warn(w, "name_ml is filled; Day 0 leaves it empty (Member D merges)")

    # ---- questions --------------------------------------------------------
    q_ids, q_sep = set(), {}
    for r in questions:
        w = f"questions.csv line {r['_line']}"
        if not re.fullmatch(r"q_[a-z0-9_]+", r["id"]):
            err(w, f"id '{r['id']}' must match q_<topic>")
        if r["id"] in q_ids:
            err(w, f"duplicate id {r['id']}")
        q_ids.add(r["id"])
        check_key_use(w + " text_key", r["text_key"], {}, catalogue)
        sep = [s for s in r["separates"].split(";") if s]
        q_sep[r["id"]] = sep
        if len(sep) < 2:
            err(w, "separates needs at least two disease ids")
        for s in sep:
            if s not in dis_ids:
                err(w, f"separates: '{s}' not in diseases.csv")
        if not cite_ok(r["evidence_ref"]):
            err(w, f"evidence_ref '{r['evidence_ref']}' is not a valid citation")

    # ---- options ----------------------------------------------------------
    opt_ids, per_q = set(), {}
    for r in options:
        w = f"question_options.csv line {r['_line']}"
        if r["question_id"] not in q_ids:
            err(w, f"question_id '{r['question_id']}' not in questions.csv")
        if not re.fullmatch(r"[a-z0-9_]+", r["option_id"]):
            err(w, f"option_id '{r['option_id']}' must be lowercase letters, digits, underscore")
        pk = (r["question_id"], r["option_id"])
        if pk in opt_ids:
            err(w, f"duplicate (question_id, option_id) {pk}")
        opt_ids.add(pk)
        per_q.setdefault(r["question_id"], []).append(r["option_id"])
        check_key_use(w + " label_key", r["label_key"], {}, catalogue)
    for q in q_ids:
        if len(per_q.get(q, [])) < 2:
            err("question_options.csv", f"question {q} needs at least two options")

    # ---- likelihoods (rules 3, 6, 7, 8) -----------------------------------
    seen = {}
    for r in likes:
        w = f"likelihoods.csv line {r['_line']}"
        pk = (r["disease_id"], r["question_id"], r["option_id"])
        if pk in seen:
            err(w, f"duplicate row for {pk} (also line {seen[pk]})")
        seen[pk] = r["_line"]
        if r["disease_id"] not in dis_ids:
            err(w, f"disease_id '{r['disease_id']}' not in diseases.csv")
        if (r["question_id"], r["option_id"]) not in opt_ids:
            err(w, f"({r['question_id']}, {r['option_id']}) is not in question_options.csv")
        if r["level"] not in LEVELS:
            err(w, f"level '{r['level']}' must be one of {sorted(LEVELS)}")
        if not cite_ok(r["evidence_ref"]):
            err(w, f"evidence_ref '{r['evidence_ref']}' is not a valid citation")
        if not r["evidence_note"]:
            err(w, "evidence_note is empty")
        elif len(r["evidence_note"]) > 200:
            err(w, f"evidence_note is {len(r['evidence_note'])} characters (maximum 200)")
        if r["reviewed_by"]:
            err(w, "reviewed_by must be empty in Day 0 (no expert review yet)")
    expected = {(d, q, o) for q in q_ids for d in q_sep.get(q, []) for o in per_q.get(q, [])}
    for pk in sorted(expected - set(seen)):
        err("likelihoods.csv", f"missing row for {pk}")
    for pk in sorted(set(seen) - expected):
        err("likelihoods.csv", f"row {pk} is outside the questions' 'separates' scope")

    # ---- treatments (rules 2, 3, 4, 9, 10) --------------------------------
    t_by_id, t_ids = {}, set()
    for r in treats:
        w = f"treatments.csv line {r['_line']}"
        if r["id"] in t_ids:
            err(w, f"duplicate id {r['id']}")
        t_ids.add(r["id"])
        t_by_id[r["id"]] = r
        if r["disease_id"] not in dis_ids or r["disease_id"] == "normal":
            err(w, f"disease_id '{r['disease_id']}' must be in diseases.csv and not 'normal'")
        if not (r["id"].startswith(f"tr_{r['disease_id']}_") and re.fullmatch(r"tr_[a-z0-9_]+_[0-9]{2}", r["id"])):
            err(w, f"id '{r['id']}' must look like tr_<disease_id>_<nn>")
        if r["type"] not in TYPES:
            err(w, f"type '{r['type']}' not in {sorted(TYPES)}")
        if r["type"] in ("chemical", "biological"):
            if r["application"] not in APPLICATIONS:
                err(w, f"application '{r['application']}' not in {sorted(APPLICATIONS)}")
            if not r["product"]:
                err(w, "product is empty")
        per_l = number(r["rate_per_l"], w, "rate_per_l")
        per_ha = number(r["rate_per_ha"], w, "rate_per_ha")
        per_ha_max = number(r["rate_per_ha_max"], w, "rate_per_ha_max")
        if per_ha_max is not None:
            if per_ha is None:
                err(w, "rate_per_ha_max requires rate_per_ha")
            elif per_ha_max < per_ha:
                err(w, "rate_per_ha_max is smaller than rate_per_ha")
        has_rate = any(v is not None for v in (per_l, per_ha, per_ha_max))
        if has_rate and r["rate_unit"] not in RATE_UNITS:
            err(w, f"rate_unit '{r['rate_unit']}' not in {sorted(RATE_UNITS)}")
        number(r["water_l_per_ha"], w, "water_l_per_ha", strict=True)
        integer(r["repeat_days"], w, "repeat_days", 1)
        integer(r["phi_days"], w, "phi_days", 0)
        lo = integer(r["stage_min_das"], w, "stage_min_das")
        hi = integer(r["stage_max_das"], w, "stage_max_das")
        if lo is not None and hi is not None and hi < lo:
            err(w, "stage_max_das is smaller than stage_min_das")
        if r["organic"] not in ("", "true", "false"):
            err(w, f"organic '{r['organic']}' must be empty, true or false")
        if not cite_ok(r["pop_ref"]):
            err(w, f"pop_ref '{r['pop_ref']}' is not a valid citation")
        has_dose = has_rate or any(r[c] for c in ("water_l_per_ha", "repeat_days", "phi_days",
                                                  "stage_min_das", "stage_max_das"))
        if has_dose and not r["pop_ref"].startswith("KAU-POP"):
            err(w, "a dose, rate, interval or PHI needs a KAU-POP pop_ref")
        if r["reviewed_by"]:
            err(w, "reviewed_by must be empty in Day 0")
    gaps_path = Path(a.gaps)
    if gaps_path.exists():
        gaps = gaps_path.read_text(encoding="utf-8")
        if any(not r["phi_days"] for r in treats) and "PHI" not in gaps:
            warn("treatments.csv", "empty phi_days but GAPS.md never mentions PHI (approximate check)")
    else:
        warn("GAPS.md", f"not found at {gaps_path}; rule 10 not checked")

    # ---- preventive measures ----------------------------------------------
    pv_ids = set()
    for r in prevs:
        w = f"preventive_measures.csv line {r['_line']}"
        if r["id"] in pv_ids:
            err(w, f"duplicate id {r['id']}")
        pv_ids.add(r["id"])
        if not (r["id"].startswith(f"pv_{r['disease_id']}_") and re.fullmatch(r"pv_[a-z0-9_]+_[0-9]{2}", r["id"])):
            err(w, f"id '{r['id']}' must look like pv_<disease_id>_<nn>")
        if r["disease_id"] not in dis_ids:
            err(w, f"disease_id '{r['disease_id']}' not in diseases.csv")
        check_key_use(w + " text_key", r["text_key"], {}, catalogue)
        if not cite_ok(r["pop_ref"]):
            err(w, f"pop_ref '{r['pop_ref']}' is not a valid citation")

    # ---- rule 11: plan against schema -------------------------------------
    plan_path = Path(a.plan)
    plan = None
    if not a.no_plan:
        try:
            schema = json.loads(Path(a.schema).read_text(encoding="utf-8"))
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            err("plan", f"cannot load schema or plan: {e}")
    if plan is not None:
        jsonschema.Draft202012Validator.check_schema(schema)
        v = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
        for e in sorted(v.iter_errors(plan), key=lambda e: list(e.absolute_path)):
            path = "/".join(str(p) for p in e.absolute_path) or "(root)"
            err(f"{plan_path.name} {path}", e.message)
        if not any(e.startswith(plan_path.name) for e in errors):
            check_plan_rules(plan, plan_path.name, dis_ids, t_by_id, catalogue)

    # ---- report -----------------------------------------------------------
    print(f"Checked: {', '.join(COLUMNS)}" + ("" if a.no_plan else f", {plan_path.name}"))
    print(f"Rows: diseases={len(diseases)} questions={len(questions)} options={len(options)} "
          f"likelihoods={len(likes)} treatments={len(treats)} preventive={len(prevs)}")
    print(f"Message keys read: {len(catalogue)} from {', '.join(p.name for p in key_files)}")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"Result: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def check_plan_rules(plan, name, dis_ids, t_by_id, catalogue):
    """Business rules the JSON Schema cannot express."""
    if plan["disease_id"] not in dis_ids:
        err(name, f"disease_id '{plan['disease_id']}' not in diseases.csv")
    area = plan["field"]["area_ha"]
    for i, s in enumerate(plan["steps"]):
        w = f"{name} steps[{i}]"
        check_key_use(w + " text", s["text"]["key"], s["text"].get("params", {}), catalogue)
        if s["action"] != "spray":
            continue
        t = t_by_id.get(s["treatment_id"])
        if t is None:
            err(w, f"treatment_id {s['treatment_id']} not in treatments.csv")
            continue
        if t["disease_id"] != plan["disease_id"]:
            err(w, f"{t['id']} belongs to {t['disease_id']}, not {plan['disease_id']}")
        if s["product"] != t["product"]:
            err(w, f"product '{s['product']}' differs from treatments.csv '{t['product']}'")
        if s["pop_ref"] != t["pop_ref"]:
            err(w, f"pop_ref '{s['pop_ref']}' differs from treatments.csv '{t['pop_ref']}'")
        if s["unit"] != "unit." + t["rate_unit"]:
            err(w, f"unit {s['unit']} differs from treatment rate_unit '{t['rate_unit']}'")
        if t["rate_per_ha"] == "":
            err(w, f"{t['id']} has no rate_per_ha; quantity cannot be computed")
        elif abs(s["quantity"] - float(t["rate_per_ha"]) * area) > 1e-6:
            err(w, f"quantity {s['quantity']} != rate_per_ha {t['rate_per_ha']} x area_ha {area}")
        if s.get("water_l") is None and not t["water_l_per_ha"] == "":
            err(w, "treatments.csv has water_l_per_ha but the step has no water_l")
        if t["phi_days"] != "" and s.get("phi_warning") is None:
            err(w, "treatment has phi_days but the step has no phi_warning")
        p = s["text"].get("params", {})
        if "product" in p and p["product"] != s["product"]:
            err(w, "text param 'product' differs from step product")
        if "qty" in p and p["qty"] != s["quantity"]:
            err(w, "text param 'qty' differs from step quantity")
        if "unit" in p and p["unit"] != s["unit"]:
            err(w, "text param 'unit' differs from step unit")
        if "day" in p and p["day"] != s["day_offset"]:
            err(w, "text param 'day' differs from day_offset")
    for i, m in enumerate(plan["preventive"]):
        check_key_use(f"{name} preventive[{i}]", m["key"], m.get("params", {}), catalogue)
    check_key_use(f"{name} disclaimer", plan["disclaimer"]["key"], plan["disclaimer"].get("params", {}), catalogue)
    for i, s in enumerate(plan["steps"]):
        rd = s["text"].get("params", {}).get("recheck_date")
        if rd and rd != plan["next_check_date"]:
            err(f"{name} steps[{i}]", "recheck_date differs from next_check_date")


if __name__ == "__main__":
    sys.exit(main())
