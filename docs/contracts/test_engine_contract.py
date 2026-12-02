"""Contract tests: ANY engine implementation must pass these (member C).

Today they run against ``StubEngine``.  When the real engine lands, add it to
``ENGINES`` below; the same tests then run against both.

Tests marked ``@pytest.mark.real_engine`` need the real maths (EIG choice, stop
order, P_train term, Bayes update) and are SKIPPED for the stub.

Run:  python -m pytest docs/contracts/test_engine_contract.py -v
"""

from __future__ import annotations

import copy
import json
import math
from collections.abc import Callable, Sequence
from datetime import date

import pytest

from engine_interface import (
    Ask,
    CaseAlreadyDecided,
    CnnOutput,
    Confirm,
    Context,
    Engine,
    EngineConfig,
    EngineState,
    Escalate,
    FollowupInput,
    InvalidOption,
    KnowledgeRepo,
    NextStep,
    QuestionAlreadyAnswered,
    UnknownQuestion,
)
from stub_engine import StubEngine

# --------------------------------------------------------------------------
# Which engines to test.  Add the real engine here when it exists.
# --------------------------------------------------------------------------
ENGINES: list[Engine] = [StubEngine()]


def is_stub(engine: Engine) -> bool:
    return isinstance(engine, StubEngine)


@pytest.fixture(params=ENGINES, ids=lambda e: type(e).__name__)
def engine(request: pytest.FixtureRequest) -> Engine:
    eng: Engine = request.param
    return eng


@pytest.fixture(autouse=True)
def _skip_real_engine_tests(request: pytest.FixtureRequest, engine: Engine) -> None:
    if request.node.get_closest_marker("real_engine") and is_stub(engine):
        pytest.skip("needs the real engine's maths")


# --------------------------------------------------------------------------
# Toy knowledge table: 4 diseases, 3 questions.  Built from B-style level
# words and normalised per (disease, question), as ENGINE.md section 9 proposes.
# Pairs with no row are uniform (no information).
# --------------------------------------------------------------------------
DISEASES = ["blast", "brown_spot", "normal", "tungro"]
OPTIONS = {
    "q_lesion_shape": ["diamond", "oval", "streak"],
    "q_leaf_colour": ["yellow_orange", "brown", "green"],
    "q_spread": ["patches", "scattered"],
}
LEVEL = {"always": 0.9, "often": 0.6, "sometimes": 0.3, "rarely": 0.05}
RAW: dict[tuple[str, str], list[str]] = {
    ("blast", "q_lesion_shape"): ["always", "sometimes", "rarely"],
    ("brown_spot", "q_lesion_shape"): ["rarely", "always", "rarely"],
    ("blast", "q_leaf_colour"): ["sometimes", "often", "sometimes"],
    ("brown_spot", "q_leaf_colour"): ["rarely", "always", "rarely"],
    ("tungro", "q_leaf_colour"): ["always", "rarely", "rarely"],
    ("normal", "q_leaf_colour"): ["rarely", "rarely", "always"],
    ("tungro", "q_spread"): ["often", "sometimes"],
    ("blast", "q_spread"): ["sometimes", "often"],
}


class ToyRepo:
    """In-memory KnowledgeRepo with a flat context prior and flat P_train."""

    def diseases(self) -> Sequence[str]:
        return list(DISEASES)

    def questions(self) -> Sequence[str]:
        return list(OPTIONS)

    def options(self, question_id: str) -> Sequence[str]:
        if question_id not in OPTIONS:
            raise UnknownQuestion(question_id)
        return list(OPTIONS[question_id])

    def likelihood(self, disease_id: str, question_id: str, option_id: str) -> float:
        opts = OPTIONS[question_id]
        levels = RAW.get((disease_id, question_id))
        if levels is None:
            return 1.0 / len(opts)
        weights = [LEVEL[w] for w in levels]
        return weights[opts.index(option_id)] / sum(weights)

    def train_prior(self) -> dict[str, float]:
        return {d: 1.0 / len(DISEASES) for d in DISEASES}

    def context_prior(self, stage: str, season: str, variety: str | None) -> dict[str, float]:  # type: ignore[override]
        return {d: 1.0 / len(DISEASES) for d in DISEASES}


class SkewedTrainRepo(ToyRepo):
    def train_prior(self) -> dict[str, float]:
        return {"blast": 0.5, "brown_spot": 0.25, "normal": 0.15, "tungro": 0.10}


class FlatLikelihoodRepo(ToyRepo):
    """Every question is equally (un)informative: ties must go to the smaller id."""

    def likelihood(self, disease_id: str, question_id: str, option_id: str) -> float:
        return 1.0 / len(OPTIONS[question_id])


REPO: KnowledgeRepo = ToyRepo()
CTX = Context(sowing_date=date(2026, 6, 15), season="virippu", variety=None, today=date(2026, 7, 20))

BASE = EngineConfig()
# Never confirms on the posterior alone and never stops for low gain:
# the engine runs until max_questions.
NEVER_STOP = EngineConfig(confirm_threshold=1.01, min_info_gain_bits=-1.0)

CNNS: dict[str, dict[str, float]] = {
    "confident": {"blast": 0.96, "brown_spot": 0.02, "normal": 0.01, "tungro": 0.01},
    "ambiguous": {"blast": 0.45, "brown_spot": 0.40, "normal": 0.05, "tungro": 0.10},
    "degenerate": {"blast": 1.0, "brown_spot": 0.0, "normal": 0.0, "tungro": 0.0},
    "flat_ood": {"blast": 0.25, "brown_spot": 0.25, "normal": 0.25, "tungro": 0.25},
}
START_NAMES = [*CNNS, "symptom_only"]


def do_start(eng: Engine, name: str, cfg: EngineConfig, repo: KnowledgeRepo = REPO) -> NextStep:
    if name == "symptom_only":
        return eng.start_symptom_only(CTX, repo, cfg)
    return eng.start(CnnOutput(probs=dict(CNNS[name]), ood=False), CTX, repo, cfg)


PICKS: dict[str, Callable[[Sequence[str]], str]] = {
    "first": lambda opts: opts[0],
    "last": lambda opts: opts[-1],
}


def run_case(
    eng: Engine,
    first: NextStep,
    cfg: EngineConfig,
    pick: Callable[[Sequence[str]], str],
    repo: KnowledgeRepo = REPO,
) -> list[NextStep]:
    """Drive a case to a decision, answering each question with ``pick``."""
    steps = [first]
    step = first
    while isinstance(step, Ask):
        step = eng.answer(step.state, step.question_id, pick(repo.options(step.question_id)), repo, cfg)
        steps.append(step)
        assert len(steps) < 50, "engine never decided"
    return steps


def an_ask(eng: Engine, cfg: EngineConfig = NEVER_STOP) -> Ask:
    step = do_start(eng, "symptom_only", cfg)
    assert isinstance(step, Ask)
    return step


def a_confirm(eng: Engine) -> Confirm:
    cfg = EngineConfig(confirm_threshold=0.5, max_questions=0)
    step = do_start(eng, "confident", cfg)
    assert isinstance(step, Confirm)
    return step


def an_escalate(eng: Engine) -> Escalate:
    cfg = EngineConfig(confirm_threshold=1.01, max_questions=0)
    step = do_start(eng, "symptom_only", cfg)
    assert isinstance(step, Escalate)
    return step


def entropy_bits(post: Sequence[float]) -> float:
    return -sum(p * math.log2(p) for p in post if p > 0)


def reference_eig(repo: KnowledgeRepo, post: dict[str, float], q: str) -> float:
    """Independent EIG (bits) used to check the real engine's question choice."""
    h0 = entropy_bits([post[d] for d in sorted(post)])
    expected = 0.0
    for o in repo.options(q):
        joint = {d: post[d] * repo.likelihood(d, q, o) for d in post}
        p_o = sum(joint.values())
        expected += p_o * entropy_bits([joint[d] / p_o for d in sorted(post)])
    return h0 - expected


# --------------------------------------------------------------------------
# Fixture sanity
# --------------------------------------------------------------------------
def test_toy_likelihoods_are_normalised_and_positive() -> None:
    for d in DISEASES:
        for q, opts in OPTIONS.items():
            vals = [REPO.likelihood(d, q, o) for o in opts]
            assert abs(sum(vals) - 1.0) < 1e-9
            assert all(v > 0 for v in vals)


# --------------------------------------------------------------------------
# Posterior validity
# --------------------------------------------------------------------------
@pytest.mark.parametrize("cfg", [BASE, NEVER_STOP], ids=["base", "never_stop"])
@pytest.mark.parametrize("pick", PICKS)
@pytest.mark.parametrize("start_name", START_NAMES)
def test_posterior_sums_to_one_and_is_strictly_inside_0_1(
    engine: Engine, start_name: str, pick: str, cfg: EngineConfig
) -> None:
    steps = run_case(engine, do_start(engine, start_name, cfg), cfg, PICKS[pick])
    for step in steps:
        post = step.state.posterior
        assert set(post) == set(DISEASES)
        assert abs(sum(post.values()) - 1.0) <= 1e-9
        assert all(0.0 < p < 1.0 for p in post.values())


# --------------------------------------------------------------------------
# Question budget and repeats
# --------------------------------------------------------------------------
@pytest.mark.parametrize("max_q", [0, 1, 2, 3])
@pytest.mark.parametrize("start_name", START_NAMES)
def test_never_more_than_max_questions(engine: Engine, start_name: str, max_q: int) -> None:
    cfg = EngineConfig(max_questions=max_q, confirm_threshold=1.01, min_info_gain_bits=-1.0)
    steps = run_case(engine, do_start(engine, start_name, cfg), cfg, PICKS["first"])
    assert sum(isinstance(s, Ask) for s in steps) <= max_q
    assert not isinstance(steps[-1], Ask)


@pytest.mark.parametrize("pick", PICKS)
@pytest.mark.parametrize("start_name", START_NAMES)
def test_never_asks_the_same_question_twice(engine: Engine, start_name: str, pick: str) -> None:
    steps = run_case(engine, do_start(engine, start_name, NEVER_STOP), NEVER_STOP, PICKS[pick])
    asked = [s.question_id for s in steps if isinstance(s, Ask)]
    assert len(asked) == len(set(asked))
    assert all(q in OPTIONS for q in asked)


def test_question_number_is_one_based_and_matches_state(engine: Engine) -> None:
    steps = run_case(engine, do_start(engine, "symptom_only", NEVER_STOP), NEVER_STOP, PICKS["first"])
    asks = [s for s in steps if isinstance(s, Ask)]
    assert [a.question_number for a in asks] == list(range(1, len(asks) + 1))
    for a in asks:
        assert len(a.state.asked) == a.question_number
        assert a.state.asked[-1] == a.question_id


# --------------------------------------------------------------------------
# Determinism, purity, serialisation
# --------------------------------------------------------------------------
@pytest.mark.parametrize("start_name", START_NAMES)
def test_deterministic_same_inputs_same_output(engine: Engine, start_name: str) -> None:
    a = run_case(engine, do_start(engine, start_name, BASE), BASE, PICKS["last"])
    b = run_case(engine, do_start(engine, start_name, BASE), BASE, PICKS["last"])
    assert a == b
    assert [s.state.to_json() for s in a] == [s.state.to_json() for s in b]


def test_answer_does_not_mutate_the_input_state(engine: Engine) -> None:
    ask = an_ask(engine)
    before = copy.deepcopy(ask.state)
    engine.answer(ask.state, ask.question_id, REPO.options(ask.question_id)[0], REPO, NEVER_STOP)
    assert ask.state == before


@pytest.mark.parametrize("start_name", START_NAMES)
def test_engine_state_round_trips_through_json_unchanged(engine: Engine, start_name: str) -> None:
    steps = run_case(engine, do_start(engine, start_name, NEVER_STOP), NEVER_STOP, PICKS["first"])
    for step in steps:
        s = step.state
        assert EngineState.from_json(s.to_json()) == s
        assert EngineState.from_dict(json.loads(json.dumps(s.to_dict()))) == s
        assert s.engine_version == engine.engine_version
        assert json.loads(s.to_json())["engine_version"] == engine.engine_version
    assert engine.engine_version


def test_state_status_matches_step_type(engine: Engine) -> None:
    assert an_ask(engine).state.status == "open"
    assert a_confirm(engine).state.status == "confirmed"
    assert an_escalate(engine).state.status == "escalated"


# --------------------------------------------------------------------------
# Decisions and modes
# --------------------------------------------------------------------------
def test_confirm_carries_the_argmax_and_its_posterior(engine: Engine) -> None:
    c = a_confirm(engine)
    post = c.state.posterior
    assert c.disease_id == max(sorted(post), key=lambda d: post[d])
    assert c.posterior == pytest.approx(post[c.disease_id])


def test_normal_can_be_confirmed_like_any_class(engine: Engine) -> None:
    cnn = CnnOutput({"blast": 0.01, "brown_spot": 0.01, "normal": 0.97, "tungro": 0.01}, ood=False)
    cfg = EngineConfig(confirm_threshold=0.5)
    steps = run_case(engine, engine.start(cnn, CTX, REPO, cfg), cfg, PICKS["first"])
    last = steps[-1]
    assert isinstance(last, Confirm)
    assert last.disease_id == "normal"


@pytest.mark.parametrize("ood, probs", [
    (True, CNNS["confident"]),
    (False, CNNS["flat_ood"]),
], ids=["ood_flag", "low_max_prob"])
def test_ood_runs_symptom_only_or_escalates_ood(engine: Engine, ood: bool, probs: dict[str, float]) -> None:
    step = engine.start(CnnOutput(dict(probs), ood), CTX, REPO, BASE)
    if isinstance(step, Escalate):
        assert step.reason == "ood"
    else:
        assert step.state.mode == "symptom_only"


def test_photo_start_is_image_mode(engine: Engine) -> None:
    assert do_start(engine, "ambiguous", BASE).state.mode == "image"
    assert do_start(engine, "symptom_only", BASE).state.mode == "symptom_only"


def test_start_rejects_cnn_probs_that_do_not_match_the_repo(engine: Engine) -> None:
    with pytest.raises(ValueError):
        engine.start(CnnOutput({"blast": 1.0}, ood=False), CTX, REPO, BASE)
    with pytest.raises(ValueError):
        engine.start(CnnOutput({d: 0.5 for d in DISEASES}, ood=False), CTX, REPO, BASE)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
@pytest.mark.parametrize("make", [a_confirm, an_escalate], ids=["after_confirm", "after_escalate"])
def test_answer_after_a_decision_raises_case_already_decided(engine: Engine, make: Callable[[Engine], Confirm | Escalate]) -> None:
    decided = make(engine)
    q = next(iter(OPTIONS))
    with pytest.raises(CaseAlreadyDecided):
        engine.answer(decided.state, q, OPTIONS[q][0], REPO, BASE)
    with pytest.raises(CaseAlreadyDecided):  # takes priority over every other error
        engine.answer(decided.state, "no_such_question", "no_such_option", REPO, BASE)


def test_unknown_question_raises(engine: Engine) -> None:
    ask = an_ask(engine)
    with pytest.raises(UnknownQuestion):
        engine.answer(ask.state, "no_such_question", "x", REPO, NEVER_STOP)


def test_known_but_not_pending_question_raises_unknown_question(engine: Engine) -> None:
    ask = an_ask(engine)
    other = next(q for q in OPTIONS if q != ask.question_id)
    with pytest.raises(UnknownQuestion):
        engine.answer(ask.state, other, OPTIONS[other][0], REPO, NEVER_STOP)


def test_invalid_option_raises(engine: Engine) -> None:
    ask = an_ask(engine)
    with pytest.raises(InvalidOption):
        engine.answer(ask.state, ask.question_id, "no_such_option", REPO, NEVER_STOP)


def test_answering_the_same_question_again_raises(engine: Engine) -> None:
    first = an_ask(engine)
    second = engine.answer(first.state, first.question_id, OPTIONS[first.question_id][0], REPO, NEVER_STOP)
    assert isinstance(second, Ask)
    with pytest.raises(QuestionAlreadyAnswered):
        engine.answer(second.state, first.question_id, OPTIONS[first.question_id][0], REPO, NEVER_STOP)


def test_bad_state_is_not_accepted_back_after_a_failed_call(engine: Engine) -> None:
    """A failed answer() leaves the caller's state usable."""
    ask = an_ask(engine)
    with pytest.raises(InvalidOption):
        engine.answer(ask.state, ask.question_id, "no_such_option", REPO, NEVER_STOP)
    ok = engine.answer(ask.state, ask.question_id, OPTIONS[ask.question_id][0], REPO, NEVER_STOP)
    assert isinstance(ok, (Ask, Confirm, Escalate))


# --------------------------------------------------------------------------
# followup(): one test per status
# --------------------------------------------------------------------------
def fu(day: int = 7, applied: bool = True, new: bool = False, spread: bool = False, pct: int = 5) -> FollowupInput:
    return FollowupInput(day=day, treatment_applied=applied, new_lesions_on_new_leaves=new,  # type: ignore[arg-type]
                         patch_spreading=spread, pct_hills_affected=pct)


def test_followup_not_treated(engine: Engine) -> None:
    r = engine.followup(fu(applied=False))
    assert (r.status, r.action) == ("NOT_TREATED", "REMIND")


def test_followup_improving(engine: Engine) -> None:
    r = engine.followup(fu(pct=5))
    assert (r.status, r.action) == ("IMPROVING", "CONTINUE")


def test_followup_stable(engine: Engine) -> None:
    r = engine.followup(fu(new=True, pct=10))
    assert r.status == "STABLE"
    assert r.action in ("REPEAT", "SWITCH_OR_ESCALATE", "CONTINUE")


def test_followup_worsening(engine: Engine) -> None:
    r = engine.followup(fu(spread=True, pct=60))
    assert (r.status, r.action) == ("WORSENING", "SWITCH_OR_ESCALATE")


@pytest.mark.parametrize("pct", [-1, 101])
def test_followup_rejects_out_of_range_percent(engine: Engine, pct: int) -> None:
    with pytest.raises(ValueError):
        engine.followup(fu(pct=pct))


def test_followup_is_deterministic(engine: Engine) -> None:
    assert engine.followup(fu(new=True)) == engine.followup(fu(new=True))


# ==========================================================================
# Tests that need the real maths (skipped for the stub)
# ==========================================================================
@pytest.mark.real_engine
def test_initial_posterior_divides_by_p_train_and_multiplies_context(engine: Engine) -> None:
    repo = SkewedTrainRepo()
    cnn = CnnOutput(dict(CNNS["ambiguous"]), ood=False)
    cfg = EngineConfig(confirm_threshold=1.01)  # force a question so the state is visible
    step = engine.start(cnn, CTX, repo, cfg)
    prior = repo.train_prior()
    raw = {d: cnn.probs[d] / prior[d] for d in DISEASES}  # flat context cancels out
    total = sum(raw.values())
    for d in DISEASES:
        assert step.state.posterior[d] == pytest.approx(raw[d] / total, abs=1e-9)


@pytest.mark.real_engine
def test_answer_applies_bayes_update(engine: Engine) -> None:
    ask = an_ask(engine)
    q, o = ask.question_id, OPTIONS[ask.question_id][0]
    nxt = engine.answer(ask.state, q, o, REPO, NEVER_STOP)
    raw = {d: ask.state.posterior[d] * REPO.likelihood(d, q, o) for d in DISEASES}
    total = sum(raw.values())
    for d in DISEASES:
        assert nxt.state.posterior[d] == pytest.approx(raw[d] / total, abs=1e-9)
    assert nxt.state.answers == ((q, o),)


@pytest.mark.real_engine
def test_next_question_maximises_expected_information_gain(engine: Engine) -> None:
    step = do_start(engine, "symptom_only", NEVER_STOP)
    assert isinstance(step, Ask)
    post = step.state.posterior
    scores = {q: reference_eig(REPO, post, q) for q in OPTIONS}
    best = min(OPTIONS, key=lambda q: (-round(scores[q], 12), q))
    assert step.question_id == best
    # and again after one answer, over the questions not yet asked
    nxt = engine.answer(step.state, step.question_id, OPTIONS[step.question_id][0], REPO, NEVER_STOP)
    assert isinstance(nxt, Ask)
    left = [q for q in OPTIONS if q != step.question_id]
    scores2 = {q: reference_eig(REPO, nxt.state.posterior, q) for q in left}
    assert nxt.question_id == min(left, key=lambda q: (-round(scores2[q], 12), q))


@pytest.mark.real_engine
def test_eig_ties_go_to_the_smaller_question_id(engine: Engine) -> None:
    repo = FlatLikelihoodRepo()
    step = engine.start_symptom_only(CTX, repo, NEVER_STOP)
    assert isinstance(step, Ask)
    assert step.question_id == min(OPTIONS)


@pytest.mark.real_engine
def test_cnn_alone_can_confirm_with_zero_questions(engine: Engine) -> None:
    step = do_start(engine, "confident", BASE)
    assert isinstance(step, Confirm)
    assert step.disease_id == "blast"
    assert step.state.asked == ()


@pytest.mark.real_engine
def test_stop_rule_1_confirm_beats_max_questions(engine: Engine) -> None:
    cfg = EngineConfig(confirm_threshold=0.2, max_questions=0, min_info_gain_bits=100.0)
    assert isinstance(do_start(engine, "ambiguous", cfg), Confirm)


@pytest.mark.real_engine
def test_stop_rule_2_max_questions_beats_low_gain(engine: Engine) -> None:
    cfg = EngineConfig(confirm_threshold=1.01, max_questions=0, min_info_gain_bits=100.0)
    step = do_start(engine, "ambiguous", cfg)
    assert isinstance(step, Escalate) and step.reason == "low_confidence"


@pytest.mark.real_engine
def test_stop_rule_3_low_gain_escalates_no_separating_question(engine: Engine) -> None:
    cfg = EngineConfig(confirm_threshold=1.01, max_questions=3, min_info_gain_bits=100.0)
    step = do_start(engine, "ambiguous", cfg)
    assert isinstance(step, Escalate) and step.reason == "no_separating_question"


@pytest.mark.real_engine
def test_after_max_questions_without_confirmation_escalates_low_confidence(engine: Engine) -> None:
    steps = run_case(engine, do_start(engine, "symptom_only", NEVER_STOP), NEVER_STOP, PICKS["first"])
    last = steps[-1]
    assert sum(isinstance(s, Ask) for s in steps) == NEVER_STOP.max_questions
    assert isinstance(last, Escalate) and last.reason == "low_confidence"
