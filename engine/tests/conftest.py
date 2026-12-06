"""Make `import engine` and `import engine_interface` work from any directory."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "docs" / "contracts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
