"""C2 evaluation: top-1 accuracy of (a) the CNN alone vs (b) the CNN with the
P_train correction, on training/preds_test.csv.

preds_test.csv must carry the full calibrated softmax, one ``p_<class>`` column
per class.  Make it with:
    cd training && python eval_onnx.py --save-preds preds_test.csv --save-probs

Both arms run through ``initial_posterior`` with a flat context prior (the test
images have no field context) and differ only in ``use_train_prior_correction``.
The OOD rule is switched off for the comparison (ood_max_prob = 0) so every image
gets a prediction; the number of images the default rule would send to
symptom-only is reported separately.

Usage (from the repo root):
    python engine/scripts/eval_c2.py [--preds training/preds_test.csv]

Prints a Markdown report.  Stdlib + numpy only.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "docs" / "contracts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from engine_interface import EngineConfig  # noqa: E402

from engine.context import load_disease_ids  # noqa: E402
from engine.posterior import ImageStart, initial_posterior, load_train_prior  # noqa: E402

# Allowed drift of a CSV row's sum from 1 (float32 written as text) before it is
# renormalised; anything worse is an error.
ROW_SUM_TOL = 1e-4


def read_rows(path: Path, diseases: list[str]) -> list[tuple[str, dict[str, float]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = [f"p_{d}" for d in diseases]
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(
                f"{path} has no probability columns {missing[:3]}...\n"
                "Regenerate it: cd training && python eval_onnx.py "
                "--save-preds preds_test.csv --save-probs"
            )
        rows = []
        for r in reader:
            p = {d: float(r[f"p_{d}"]) for d in diseases}
            s = math.fsum(p.values())
            if abs(s - 1) > ROW_SUM_TOL:
                raise SystemExit(f"{r['image_id']}: probabilities sum to {s}")
            rows.append((r["label"], {d: v / s for d, v in p.items()}))
    return rows


def argmax(p: dict[str, float]) -> str:
    # Ties go to the smaller disease_id (contract tie rule).
    return min(p, key=lambda d: (-p[d], d))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds", default=str(ROOT / "training" / "preds_test.csv"))
    a = ap.parse_args()

    diseases = sorted(load_disease_ids())
    train = load_train_prior()
    flat = {d: 1 / len(diseases) for d in diseases}
    no_ood = EngineConfig(ood_max_prob=0.0)
    default_cfg = EngineConfig()

    rows = read_rows(Path(a.preds), diseases)
    n = len(rows)
    labels = [lab for lab, _ in rows]

    def predict(p: dict[str, float], flag: bool) -> str:
        r = initial_posterior(p, None, no_ood, pi_ctx=flat, train_prior=train,
                              use_train_prior_correction=flag)
        assert isinstance(r, ImageStart)
        return argmax(r.posterior)

    pred_a = [predict(p, False) for _, p in rows]
    pred_b = [predict(p, True) for _, p in rows]
    # Sanity: arm (a) is the plain CNN argmax.
    assert pred_a == [argmax(p) for _, p in rows]
    n_ood = sum(max(p.values()) < default_cfg.ood_max_prob for _, p in rows)

    acc_a = sum(p == y for p, y in zip(pred_a, labels)) / n
    acc_b = sum(p == y for p, y in zip(pred_b, labels)) / n

    changed = [(y, pa, pb) for y, pa, pb in zip(labels, pred_a, pred_b) if pa != pb]
    fixed = sum(pa != y and pb == y for y, pa, pb in changed)
    broken = sum(pa == y and pb != y for y, pa, pb in changed)
    other = len(changed) - fixed - broken

    test_count = Counter(labels)
    out = []
    out.append(f"Test images: {n}. Source: `{Path(a.preds).relative_to(ROOT).as_posix()}`. "
               f"Context prior flat; OOD rule off for the comparison.\n")
    out.append("| Arm | Top-1 accuracy | Balanced accuracy (mean per-class) |")
    out.append("|---|---:|---:|")

    def recall(preds: list[str], d: str) -> float:
        idx = [i for i, y in enumerate(labels) if y == d]
        return sum(preds[i] == d for i in idx) / len(idx)

    bal_a = sum(recall(pred_a, d) for d in diseases) / len(diseases)
    bal_b = sum(recall(pred_b, d) for d in diseases) / len(diseases)
    out.append(f"| (a) CNN alone | {acc_a:.4f} | {bal_a:.4f} |")
    out.append(f"| (b) CNN / P_train | {acc_b:.4f} | {bal_b:.4f} |")
    out.append(f"| (b) − (a) | {acc_b - acc_a:+.4f} | {bal_b - bal_a:+.4f} |\n")

    out.append(f"Predictions changed by the correction: **{len(changed)} of {n}** "
               f"({len(changed) / n:.1%}): {fixed} wrong → right, {broken} right → wrong, "
               f"{other} wrong → still wrong.\n")
    out.append(f"Images the default OOD rule (max p_cnn < {default_cfg.ood_max_prob}) "
               f"would send to symptom-only: {n_ood}.\n")

    out.append("| Class | Test n | Test share | P_train | Acc (a) | Acc (b) | Δ |")
    out.append("|---|---:|---:|---:|---:|---:|---:|")
    for d in diseases:
        ra, rb = recall(pred_a, d), recall(pred_b, d)
        out.append(f"| {d} | {test_count[d]} | {test_count[d] / n:.3f} | {train[d]:.3f} | "
                   f"{ra:.4f} | {rb:.4f} | {rb - ra:+.4f} |")

    moves = Counter((pa, pb) for _, pa, pb in changed)
    out.append("\nChanged predictions, (a) → (b):\n")
    out.append("| (a) predicted | (b) predicted | count |")
    out.append("|---|---|---:|")
    for (pa, pb), c in sorted(moves.items(), key=lambda kv: (-kv[1], kv[0])):
        out.append(f"| {pa} | {pb} | {c} |")

    # Windows consoles default to cp1252, which cannot print the Markdown below.
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
