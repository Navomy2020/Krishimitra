"""Krishimitra diagnosis engine (Member C)."""

import sys
from pathlib import Path

# The frozen contract lives in docs/contracts/ and is not a package; make it
# importable as `engine_interface` (same name the contract's own tests use).
_CONTRACTS = str(Path(__file__).resolve().parents[1] / "docs" / "contracts")
if _CONTRACTS not in sys.path:
    sys.path.append(_CONTRACTS)
