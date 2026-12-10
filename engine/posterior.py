"""C2: initial posterior p0 from the CNN, the train prior and the context prior.

    p0(d)  ∝  p_cnn(d) / P_train(d)  ×  pi_ctx(d | stage, season)      (ENGINE.md §3.1)

Each input is floored at ``EngineConfig.prob_floor`` and the product is taken in
log space, then normalised.  The P_train division is switched by
``use_train_prior_correction`` in engine/config/posterior.yaml (default ON).

OOD (ENGINE.md §7): if the CNN's ``ood`` flag is set or max p_cnn < ``ood_max_prob``,
no posterior is built from the CNN; ``SymptomOnlyStart`` is returned instead.

No question selection or answer updates here (that is C3).
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from engine_interface import Context, DiseaseId, EngineConfig, EngineError

from engine.context import (
    CONFIG_DIR,
    context_prior,
    load_context_table,
    load_disease_ids,
    load_stages_config,
    parse_simple_yaml,
)

# The contract: CNN probs must sum to 1 within this tolerance.
PROBS_SUM_TOL = 1e-6

OodReason = Literal["ood_flag", "low_max_prob"]


# --------------------------------------------------------------------------
# Errors (EngineError and ValueError: the contract says bad CNN probs -> ValueError)
# --------------------------------------------------------------------------
class InvalidProbabilities(EngineError, ValueError):
    """A probability map has missing / extra classes, a bad value, or a bad sum."""


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ImageStart:
    """Normal path: posterior built from the CNN.  Keys in sorted disease_id order."""

    posterior: dict[DiseaseId, float]
    mode: Literal["image"] = "image"


@dataclass(frozen=True)
class SymptomOnlyStart:
    """OOD path: the CNN output is not used.  The caller (C3 ``start``) runs the
    symptom-only start (prior = pi_ctx alone).  No posterior is carried."""

    reason: OodReason
    max_prob: float
    mode: Literal["symptom_only"] = "symptom_only"


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_posterior_config(path: Path | None = None) -> dict[str, Any]:
    """Read posterior.yaml.  ``use_train_prior_correction`` must be true or false."""
    raw = parse_simple_yaml((path or CONFIG_DIR / "posterior.yaml").read_text("utf-8"))
    flag = str(raw.get("use_train_prior_correction", "true")).lower()
    if flag not in ("true", "false"):
        raise ValueError(f"use_train_prior_correction must be true/false, got {flag!r}")
    return {"use_train_prior_correction": flag == "true"}


def load_train_prior(path: Path | None = None) -> dict[DiseaseId, float]:
    """P_train from engine/config/train_prior.json (made by make_train_prior.py)."""
    data = json.loads((path or CONFIG_DIR / "train_prior.json").read_text("utf-8"))
    prior = {str(k): float(v) for k, v in data["prior"].items()}
    _check_distribution(prior, sorted(prior), "train_prior", tol=1e-9)
    return prior


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
def _check_distribution(
    p: Mapping[DiseaseId, float],
    diseases: Sequence[DiseaseId],
    name: str,
    tol: float,
    require_positive: bool = True,
) -> None:
    keys, expected = set(p), set(diseases)
    if keys != expected:
        missing, extra = sorted(expected - keys), sorted(keys - expected)
        raise InvalidProbabilities(f"{name}: missing {missing}, extra {extra}")
    for d, v in p.items():
        if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > 1:
            raise InvalidProbabilities(f"{name}[{d!r}] = {v!r} is not in [0, 1]")
        if require_positive and v == 0:
            raise InvalidProbabilities(f"{name}[{d!r}] is 0")
    total = math.fsum(p.values())
    if abs(total - 1.0) > tol:
        raise InvalidProbabilities(f"{name} sums to {total}, not 1")


# --------------------------------------------------------------------------
# Logic
# --------------------------------------------------------------------------
def initial_posterior(
    cnn_probs: Mapping[DiseaseId, float],
    ctx: Context | None,
    cfg: EngineConfig = EngineConfig(),
    *,
    ood: bool = False,
    diseases: Sequence[DiseaseId] | None = None,
    train_prior: Mapping[DiseaseId, float] | None = None,
    pi_ctx: Mapping[DiseaseId, float] | None = None,
    use_train_prior_correction: bool | None = None,
) -> ImageStart | SymptomOnlyStart:
    """p0(d) ∝ p_cnn(d) / P_train(d) × pi_ctx(d), or the symptom-only signal.

    cnn_probs : A's temperature-scaled softmax; keys must equal ``diseases``,
                values in [0, 1], sum 1 ± 1e-6.  Otherwise InvalidProbabilities.
    ctx       : field context, turned into pi_ctx by C1.  May be None only if
                ``pi_ctx`` is given.
    ood       : A's OOD verdict (``CnnOutput.ood``).

    The keyword-only arguments default to the shipped config files; tests pass
    them to inject a known P_train / pi_ctx / flag.
    """
    ids = sorted(diseases if diseases is not None else load_disease_ids())
    # 0 is allowed here: a float32 softmax can underflow to exactly 0.0.
    _check_distribution(cnn_probs, ids, "cnn_probs", PROBS_SUM_TOL, require_positive=False)

    # OOD rule (contract): flag, or max probability strictly below the threshold.
    max_prob = max(cnn_probs.values())
    if ood:
        return SymptomOnlyStart(reason="ood_flag", max_prob=max_prob)
    if max_prob < cfg.ood_max_prob:
        return SymptomOnlyStart(reason="low_max_prob", max_prob=max_prob)

    if use_train_prior_correction is None:
        use_train_prior_correction = load_posterior_config()["use_train_prior_correction"]

    if pi_ctx is None:
        if ctx is None:
            raise ValueError("either ctx or pi_ctx is required")
        pi_ctx = context_prior(ctx, load_context_table(), load_stages_config(), ids)
    _check_distribution(pi_ctx, ids, "pi_ctx", tol=1e-9, require_positive=False)

    floor = cfg.prob_floor
    log_p = np.log(np.maximum([cnn_probs[d] for d in ids], floor))
    log_p += np.log(np.maximum([pi_ctx[d] for d in ids], floor))
    if use_train_prior_correction:
        if train_prior is None:
            train_prior = load_train_prior()
        _check_distribution(train_prior, ids, "train_prior", tol=1e-9, require_positive=False)
        log_p -= np.log(np.maximum([train_prior[d] for d in ids], floor))

    # Normalise in log space (log-sum-exp) for numerical safety.
    log_p -= log_p.max()
    p = np.exp(log_p)
    p /= p.sum()
    return ImageStart(posterior={d: float(v) for d, v in zip(ids, p)})
