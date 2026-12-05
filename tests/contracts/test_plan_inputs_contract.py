"""The two plan questions must agree across API, database, plan schema and keys.

    python -m pytest tests/contracts -v      (needs pyyaml, jsonschema)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"


def text(name: str) -> str:
    return (CONTRACTS / name).read_text(encoding="utf-8")


SPEC = yaml.safe_load(text("openapi.yaml"))
REQUEST = SPEC["components"]["schemas"]["PlanRequest"]
PREFERENCES = REQUEST["properties"]["preference"]["enum"]


def valid(value: dict) -> bool:
    return Draft202012Validator(REQUEST).is_valid(value)


def test_preferences_match_plan_schema_and_database() -> None:
    assert PREFERENCES == json.loads(text("plan.schema.json"))["properties"]["preference"]["enum"]
    enum = re.search(r"CREATE TYPE plan_preference\s+AS ENUM \(([^)]*)\)", text("schema.sql"))
    assert enum and re.findall(r"'(\w+)'", enum.group(1)) == PREFERENCES


def test_harvest_days_may_be_unknown() -> None:
    assert valid({"preference": "organic", "days_to_harvest": None})


@pytest.mark.parametrize("bad", [
    {"preference": "chemical"},                          # question not answered
    {"days_to_harvest": 70},
    {"preference": "none", "days_to_harvest": 70},
    {"preference": "any", "days_to_harvest": -1},
])
def test_bad_requests_are_rejected(bad: dict) -> None:
    assert not valid(bad)


def test_every_choice_has_a_message() -> None:
    keys = yaml.safe_load(text("message_keys.yaml"))
    wanted = [f"ui.plan.preference_{p}" for p in PREFERENCES]
    wanted += ["ui.plan.preference_title", "ui.plan.days_to_harvest_label", "ui.plan.harvest_unknown"]
    assert [k for k in wanted if k not in keys] == []
