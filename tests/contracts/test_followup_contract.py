"""The API's follow-up fields must match the engine's FollowupInput and statuses.

    python -m pytest tests/contracts -v      (needs pyyaml, jsonschema)
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path
from typing import get_args

import pytest
import yaml
from jsonschema import Draft202012Validator

CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"
sys.path.insert(0, str(CONTRACTS))

from engine_interface import FollowupInput, FollowupStatus  # noqa: E402
from stub_engine import StubEngine  # noqa: E402

SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
SCHEMAS = SPEC["components"]["schemas"]
EXAMPLE = (SPEC["paths"]["/health/followup"]["post"]["requestBody"]["content"]
           ["multipart/form-data"]["examples"]["default"]["value"])
ENGINE_FIELDS = {f.name for f in dataclasses.fields(FollowupInput)} - {"day"}


def valid(answers: dict) -> bool:
    return Draft202012Validator(SCHEMAS["FollowupAnswers"]).is_valid(answers)


def test_answer_names_are_the_engine_field_names() -> None:
    schema = SCHEMAS["FollowupAnswers"]
    assert set(schema["properties"]) == set(schema["required"]) == ENGINE_FIELDS


def test_api_example_can_be_passed_to_the_engine() -> None:
    assert valid(EXAMPLE["answers"])
    StubEngine().followup(FollowupInput(day=EXAMPLE["day"], **EXAMPLE["answers"]))


@pytest.mark.parametrize("change", [
    {"applied_treatment": True},   # old name
    {"pct_hills_affected": 101},
    {"pct_hills_affected": 2.5},
    {"patch_spreading": "stable"},
])
def test_wrong_answers_are_rejected(change: dict) -> None:
    assert not valid({**EXAMPLE["answers"], **change})


def test_statuses_match_the_engine() -> None:
    assert SCHEMAS["FollowupStatus"]["enum"] == [s.lower() for s in get_args(FollowupStatus)]
