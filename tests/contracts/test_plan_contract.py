"""The API plan response is A's wrapper around B's plan.schema.json.

    python -m pytest tests/contracts -v      (needs pyyaml, jsonschema)
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"


def read_json(name: str) -> dict:
    return json.loads((CONTRACTS / name).read_text(encoding="utf-8"))


SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
EXAMPLE = (SPEC["paths"]["/health/plan/{case_id}"]["get"]["responses"]["200"]
           ["content"]["application/json"]["examples"]["blast"]["value"])


def errors(value: object) -> list[str]:
    wrapper = SPEC["components"]["schemas"]["Plan"]
    assert wrapper["properties"]["plan"] == {"$ref": "./plan.schema.json"}
    # Resolve the relative reference to the file next to openapi.yaml.
    base = "https://krishimitra.local/contracts/openapi.yaml"
    registry = Registry().with_resource(
        "https://krishimitra.local/contracts/plan.schema.json",
        Resource.from_contents(read_json("plan.schema.json")))
    validator = Draft202012Validator({"$id": base, **wrapper}, registry=registry,
                                     format_checker=FormatChecker())
    return [e.message for e in validator.iter_errors(value)]


def test_api_example_is_valid() -> None:
    assert errors(EXAMPLE) == []


def test_api_example_is_b_sample_apart_from_the_case_id() -> None:
    sample = read_json("plan_sample_blast.json")
    sample["case_id"] = EXAMPLE["plan"]["case_id"]
    assert EXAMPLE["plan"] == sample


def test_b_sample_wrapped_is_valid() -> None:
    assert errors({"plan_id": EXAMPLE["plan_id"], "plan": read_json("plan_sample_blast.json")}) == []


def test_unwrapped_plan_is_rejected() -> None:
    assert errors(read_json("plan_sample_blast.json"))


@pytest.mark.parametrize("where", ["wrapper", "plan"])
def test_extra_field_is_rejected(where: str) -> None:
    bad = copy.deepcopy(EXAMPLE)
    (bad if where == "wrapper" else bad["plan"])["summary"] = "x"
    assert errors(bad)
