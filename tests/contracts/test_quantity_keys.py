"""A dose must never be declared so coarsely that a real quantity displays as 0.

    python -m pytest tests/contracts -v      (needs pyyaml)
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"

QUANTITY_PARAMS = [
    (f"{path.name}:{key}", entry["params"]["qty"])
    for path in sorted(CONTRACTS.glob("message_keys*.yaml"))
    for key, entry in yaml.safe_load(path.read_text(encoding="utf-8")).items()
    if "qty" in entry["params"]
]


def test_quantity_keys_were_found() -> None:
    assert len(QUANTITY_PARAMS) >= 2


@pytest.mark.parametrize("where, declared", QUANTITY_PARAMS)
def test_quantity_keeps_at_least_two_decimals(where: str, declared: str) -> None:
    match = re.fullmatch(r"decimal\((\d+)\)", declared)
    assert match and int(match.group(1)) >= 2, f"{where}: qty is {declared}"
