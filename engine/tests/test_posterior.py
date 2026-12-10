"""C2 tests: initial posterior p0 ∝ p_cnn / P_train × pi_ctx and the OOD rule."""

from __future__ import annotations

import math
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from engine_interface import Context, EngineConfig, EngineError

from engine.context import load_disease_ids
from engine.posterior import (
    ImageStart,
    InvalidProbabilities,
    SymptomOnlyStart,
    initial_posterior,
    load_posterior_config,
    load_train_prior,
)

ROOT = Path(__file__).resolve().parents[2]
DISEASES = sorted(load_disease_ids())
CFG = EngineConfig()
CTX = Context(
    sowing_date=date(2026, 6, 15), season="virippu", variety=None, today=date(2026, 7, 20)
)
UNIFORM = {d: 1 / len(DISEASES) for d in DISEASES}
TRAIN = load_train_prior()


def random_probs(seed: int, sharpness: float = 1.0) -> dict[str, float]:
    """A valid CNN distribution with max >= ood_max_prob (so the image path runs)."""
    rng = np.random.default_rng(seed)
    while True:
        p = rng.dirichlet(np.full(len(DISEASES), sharpness))
        if p.max() >= CFG.ood_max_prob:
            return {d: float(v) for d, v in zip(DISEASES, p / p.sum())}


def one_hot_ish(**kw: float) -> dict[str, float]:
    p = {d: 0.0 for d in DISEASES}
    p.update(kw)
    return p


def post(cnn, **kw) -> dict[str, float]:
    kw.setdefault("ctx", CTX)
    r = initial_posterior(cnn, kw.pop("ctx"), kw.pop("cfg", CFG), **kw)
    assert isinstance(r, ImageStart)
    assert r.mode == "image"
    return r.posterior


# --------------------------------------------------------------------------
# Shape of the result
# --------------------------------------------------------------------------
@pytest.mark.parametrize("flag", [True, False])
@pytest.mark.parametrize("seed", range(20))
def test_sums_to_one(seed, flag):
    p = post(random_probs(seed, 0.3), use_train_prior_correction=flag)
    assert math.fsum(p.values()) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize("flag", [True, False])
def test_all_values_positive_even_when_cnn_gives_zero(flag):
    # Nine classes exactly 0.0, as a float32 softmax can return.
    p = post(one_hot_ish(blast=1.0), use_train_prior_correction=flag)
    assert set(p) == set(DISEASES)
    assert all(v > 0 for v in p.values())
    assert all(v < 1 for v in p.values())


def test_keys_are_in_sorted_disease_order():
    assert list(post(random_probs(0))) == DISEASES


# --------------------------------------------------------------------------
# Identity: uniform P_train and uniform context leave the CNN unchanged
# --------------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(20))
def test_uniform_train_and_context_returns_cnn_probs(seed):
    cnn = random_probs(seed)  # Dirichlet(1): every value far above the 1e-6 floor
    p = post(cnn, train_prior=UNIFORM, pi_ctx=UNIFORM, use_train_prior_correction=True)
    # Equal up to float rounding of the log/exp round trip (~1e-16).
    for d in DISEASES:
        assert p[d] == pytest.approx(cnn[d], rel=1e-12, abs=0)


def test_uniform_c1_context_from_ctx_returns_cnn_probs():
    """The shipped C1 table is uniform today, so the real ctx path is an identity too."""
    cnn = random_probs(1)
    p = post(cnn, train_prior=UNIFORM, use_train_prior_correction=True)
    for d in DISEASES:
        assert p[d] == pytest.approx(cnn[d], rel=1e-12, abs=0)


# --------------------------------------------------------------------------
# Order independence
# --------------------------------------------------------------------------
def test_class_order_irrelevant():
    cnn = random_probs(3)
    pi = {d: w for d, w in zip(DISEASES, np.linspace(1, 3, len(DISEASES)))}
    pi = {d: v / sum(pi.values()) for d, v in pi.items()}
    base = post(cnn, train_prior=TRAIN, pi_ctx=pi, use_train_prior_correction=True)

    rev = list(reversed(DISEASES))
    rng = np.random.default_rng(7)
    shuffled = [DISEASES[i] for i in rng.permutation(len(DISEASES))]
    for order in (rev, shuffled):
        again = post(
            {d: cnn[d] for d in order},
            diseases=order,
            train_prior={d: TRAIN[d] for d in reversed(order)},
            pi_ctx={d: pi[d] for d in order},
            use_train_prior_correction=True,
        )
        assert again == base  # bit-for-bit, same key order
        assert list(again) == DISEASES


# --------------------------------------------------------------------------
# Bad input
# --------------------------------------------------------------------------
def test_missing_class_raises():
    cnn = random_probs(0)
    del cnn["tungro"]
    with pytest.raises(InvalidProbabilities, match="missing \\['tungro'\\]"):
        initial_posterior(cnn, CTX, CFG)


def test_missing_class_is_engine_error_and_value_error():
    cnn = random_probs(0)
    del cnn["normal"]
    with pytest.raises(EngineError):
        initial_posterior(cnn, CTX, CFG)
    with pytest.raises(ValueError):
        initial_posterior(cnn, CTX, CFG)


def test_extra_class_raises():
    cnn = {**random_probs(0), "leaf_smut": 0.0}
    with pytest.raises(InvalidProbabilities, match="extra \\['leaf_smut'\\]"):
        initial_posterior(cnn, CTX, CFG)


def test_missing_class_in_train_prior_raises():
    bad = {d: v for d, v in TRAIN.items() if d != "blast"}
    with pytest.raises(InvalidProbabilities, match="train_prior"):
        initial_posterior(random_probs(0), CTX, CFG, train_prior=bad,
                          use_train_prior_correction=True)


@pytest.mark.parametrize("bad", [-0.1, 1.5, float("nan"), float("inf")])
def test_bad_value_raises(bad):
    cnn = one_hot_ish(blast=0.9, tungro=0.1)
    cnn["hispa"] = bad
    with pytest.raises(InvalidProbabilities):
        initial_posterior(cnn, CTX, CFG)


def test_bad_sum_raises():
    with pytest.raises(InvalidProbabilities, match="sums to"):
        initial_posterior(one_hot_ish(blast=0.9, tungro=0.2), CTX, CFG)


def test_sum_within_contract_tolerance_accepted():
    post(one_hot_ish(blast=0.9 + 5e-7, tungro=0.1))


# --------------------------------------------------------------------------
# The P_train flag
# --------------------------------------------------------------------------
def test_flag_off_ignores_train_prior():
    cnn = random_probs(5)
    skewed = {d: v for d, v in zip(DISEASES, np.geomspace(1, 50, len(DISEASES)))}
    skewed = {d: v / sum(skewed.values()) for d, v in skewed.items()}
    a = post(cnn, train_prior=skewed, pi_ctx=UNIFORM, use_train_prior_correction=False)
    b = post(cnn, train_prior=UNIFORM, pi_ctx=UNIFORM, use_train_prior_correction=False)
    assert a == b
    for d in DISEASES:
        assert a[d] == pytest.approx(cnn[d], rel=1e-12, abs=0)


def test_flag_on_changes_result_with_real_train_prior():
    cnn = random_probs(5)
    on = post(cnn, pi_ctx=UNIFORM, use_train_prior_correction=True)
    off = post(cnn, pi_ctx=UNIFORM, use_train_prior_correction=False)
    assert on != off


def test_flag_default_is_on():
    assert load_posterior_config()["use_train_prior_correction"] is True


def test_flag_must_be_true_or_false(tmp_path):
    f = tmp_path / "posterior.yaml"
    f.write_text("use_train_prior_correction: yes\n")
    with pytest.raises(ValueError):
        load_posterior_config(f)


@pytest.mark.parametrize(
    "cnn, expected",
    [
        (dict(tungro=0.60, blast=0.40), dict(tungro=0.70, blast=0.30)),
        (dict(blast=0.90, bacterial_panicle_blight=0.10),
         dict(blast=0.64, bacterial_panicle_blight=0.36)),
    ],
)
def test_engine_md_worked_examples(cnn, expected):
    """ENGINE.md §3.2, flat pi_ctx, real P_train."""
    p = post(one_hot_ish(**cnn), pi_ctx=UNIFORM, use_train_prior_correction=True)
    for d, v in expected.items():
        assert p[d] == pytest.approx(v, abs=0.01)


# --------------------------------------------------------------------------
# OOD
# --------------------------------------------------------------------------
def at_max(m: float) -> dict[str, float]:
    rest = (1 - m) / (len(DISEASES) - 1)
    return {d: (m if d == "blast" else rest) for d in DISEASES}


def test_ood_at_threshold_is_not_ood():
    assert isinstance(initial_posterior(at_max(CFG.ood_max_prob), CTX, CFG), ImageStart)


def test_ood_just_below_threshold_triggers():
    r = initial_posterior(at_max(CFG.ood_max_prob - 1e-9), CTX, CFG)
    assert isinstance(r, SymptomOnlyStart)
    assert r.reason == "low_max_prob"
    assert r.mode == "symptom_only"
    assert r.max_prob == pytest.approx(CFG.ood_max_prob - 1e-9)
    assert not hasattr(r, "posterior")


def test_ood_flag_overrides_confident_cnn():
    r = initial_posterior(at_max(0.99), CTX, CFG, ood=True)
    assert isinstance(r, SymptomOnlyStart)
    assert r.reason == "ood_flag"


def test_ood_threshold_comes_from_config():
    cfg = EngineConfig(ood_max_prob=0.7)
    assert isinstance(initial_posterior(at_max(0.69), CTX, cfg), SymptomOnlyStart)
    assert isinstance(initial_posterior(at_max(0.70), CTX, cfg), ImageStart)


def test_bad_probs_raise_even_when_ood():
    cnn = at_max(0.99)
    del cnn["tungro"]
    with pytest.raises(InvalidProbabilities):
        initial_posterior(cnn, CTX, CFG, ood=True)


# --------------------------------------------------------------------------
# Generated train prior
# --------------------------------------------------------------------------
def test_train_prior_json_matches_splits_csv():
    r = subprocess.run(
        [sys.executable, str(ROOT / "engine" / "scripts" / "make_train_prior.py"), "--check"],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr


def test_train_prior_covers_classes_and_sums_to_one():
    assert sorted(TRAIN) == DISEASES
    assert math.fsum(TRAIN.values()) == pytest.approx(1.0, abs=1e-12)
    assert all(v > 0 for v in TRAIN.values())
