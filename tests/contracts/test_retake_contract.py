"""A farmer asked for a retake must be able to send a new photo to the same case.

    python -m pytest tests/contracts -v      (needs pyyaml)

These check the contract only; the behaviour needs tests in the backend.
"""

from __future__ import annotations

from pathlib import Path

import yaml

CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"
SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
KEYS = yaml.safe_load((CONTRACTS / "message_keys.yaml").read_text(encoding="utf-8"))
DIAGNOSE = SPEC["paths"]["/health/diagnose"]["post"]


def test_case_id_is_an_optional_diagnose_field() -> None:
    schema = SPEC["components"]["schemas"]["DiagnoseRequest"]
    assert schema["properties"]["case_id"]["format"] == "uuid"
    assert "case_id" not in schema["required"]


def test_retake_example_reuses_the_case_that_asked_for_it() -> None:
    request = (DIAGNOSE["requestBody"]["content"]["multipart/form-data"]
               ["examples"]["retake"]["value"])
    response = (DIAGNOSE["responses"]["200"]["content"]["application/json"]
                ["examples"]["retake"]["value"])
    assert response["state"] == "RETAKE"
    assert request["case_id"] == response["case_id"]


def test_retake_reason_has_a_message() -> None:
    response = (DIAGNOSE["responses"]["200"]["content"]["application/json"]
                ["examples"]["retake"]["value"])
    assert response["next"]["reason"]["key"] in KEYS
