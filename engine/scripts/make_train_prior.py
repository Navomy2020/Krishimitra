"""C2: generate engine/config/train_prior.json from training/splits.csv.

P_train(d) = (# TRAIN-split images labelled d) / (# TRAIN-split images).
Only rows with split == "train" are counted; val and test are ignored.

Usage (from the repo root):
    python engine/scripts/make_train_prior.py            # write the JSON
    python engine/scripts/make_train_prior.py --check    # fail if the JSON is stale

Stdlib only.  The output is generated, never typed by hand.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "training" / "splits.csv"
CLASS_NAMES = ROOT / "disease_classifier_v1" / "class_names.json"
OUT = ROOT / "engine" / "config" / "train_prior.json"


def build(splits: Path, class_names: Path) -> dict:
    names = json.loads(class_names.read_text(encoding="utf-8"))
    with splits.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "train"]
    counts = Counter(r["label"] for r in rows)

    unknown = set(counts) - set(names)
    if unknown:
        raise ValueError(f"labels not in class_names.json: {sorted(unknown)}")
    missing = [n for n in names if counts[n] == 0]
    if missing:
        raise ValueError(f"classes with no train images: {missing}")

    n = len(rows)
    return {
        "_generated_by": "engine/scripts/make_train_prior.py - do not edit by hand",
        "source": "training/splits.csv",
        "split": "train",
        "n_images": n,
        "counts": {d: counts[d] for d in sorted(names)},
        "prior": {d: counts[d] / n for d in sorted(names)},
    }


def render(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if the file is out of date")
    a = ap.parse_args()

    text = render(build(SPLITS, CLASS_NAMES))
    if a.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"{OUT.relative_to(ROOT)} is stale: rerun make_train_prior.py")
            return 1
        print("train_prior.json is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
