"""Krishimitra diagnosis-engine CONTRACT (member C).  Types and signatures only.

Status: DRAFT for the Day-0 contracts meeting.  Python 3.11, stdlib only.

Design rules
------------
* Pure and stateless.  Every call takes state in and returns a new state.  A
  stores ``EngineState`` in ``cases.engine_state`` (JSONB).
* The engine never touches the database.  Knowledge comes through
  ``KnowledgeRepo``.
* IDs only, never text.  A maps IDs to message keys for D.
* Deterministic.  Same input -> same output.  Ties are broken by the smaller
  ``question_id`` (string order), then the smaller ``disease_id``.
* Every threshold lives in ``EngineConfig``.
* Disease ids are exactly the strings in ``disease_classifier_v1/class_names.json``.
  Nothing in the engine hard-codes the class list: it comes from
  ``repo.diseases()``.

Maths (full version in ENGINE.md)
---------------------------------
    p0(d)      ∝ p_cnn(d) / P_train(d) * pi_ctx(d | stage, season)     (DECISION TO CONFIRM)
    post(d)    ∝ post(d) * P(option | d, question)
    EIG(q)      = H(post) - sum_o P(o) * H(post | o),   P(o) = sum_d post(d) P(o | d)
    stop order  : max post >= confirm_threshold -> Confirm
                  questions asked == max_questions -> Escalate(low_confidence)
                  best EIG < min_info_gain_bits   -> Escalate(no_separating_question)
                  otherwise                       -> Ask(best question)
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Literal, Protocol, Sequence, TypeAlias

CONTRACT_VERSION = "0.1"

# --------------------------------------------------------------------------
# Plain aliases
# --------------------------------------------------------------------------
DiseaseId: TypeAlias = str
QuestionId: TypeAlias = str
OptionId: TypeAlias = str

Season = Literal["virippu", "mundakan", "puncha"]
Mode = Literal["image", "symptom_only"]
Stage = Literal["seedling", "vegetative", "reproductive", "ripening"]
CaseStatus = Literal["open", "confirmed", "escalated"]
EscalateReason = Literal["low_confidence", "no_separating_question", "ood"]
FollowupDay = Literal[7, 14]
FollowupStatus = Literal["IMPROVING", "STABLE", "WORSENING", "NOT_TREATED"]
FollowupAction = Literal["CONTINUE", "REPEAT", "SWITCH_OR_ESCALATE", "REMIND"]


# --------------------------------------------------------------------------
# Errors.  A maps these to HTTP codes.
# --------------------------------------------------------------------------
class EngineError(Exception):
    """Base class for every typed engine error."""


class UnknownQuestion(EngineError):
    """HTTP 422.  ``question_id`` is not in ``repo.questions()``, or it is a known
    question that is not the one currently pending (the last entry of
    ``state.asked`` that has no answer yet)."""


class QuestionAlreadyAnswered(EngineError):
    """HTTP 409.  ``question_id`` already appears in ``state.answers``."""


class InvalidOption(EngineError):
    """HTTP 422.  ``option_id`` is not in ``repo.options(question_id)``."""


class CaseAlreadyDecided(EngineError):
    """HTTP 409.  ``state.status`` is already 'confirmed' or 'escalated'."""


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Context:
    """Field context.  The growth stage is DERIVED from the dates, never passed in.

    ``season`` is passed in by A (A knows the Kerala calendar rules) and is NOT
    re-derived from ``sowing_date``; if the two disagree the engine trusts
    ``season``.  ``variety`` may be None (unknown); with no variety data in the
    knowledge base it has no effect on the prior.
    """

    sowing_date: date
    season: Season
    variety: str | None
    today: date


@dataclass(frozen=True)
class CnnOutput:
    """Classifier output, ALREADY temperature-scaled (T = 0.589) by A.

    ``probs`` must have exactly the keys of ``repo.diseases()`` and sum to 1
    (±1e-6), otherwise the engine raises ValueError.  ``ood`` is the verdict of
    A's input gate / OOD check.
    """

    probs: dict[DiseaseId, float]
    ood: bool


@dataclass(frozen=True)
class EngineConfig:
    """Every tunable number.  Defaults are placeholders, tuned in C4/C5."""

    confirm_threshold: float = 0.85
    max_questions: int = 3
    ood_max_prob: float = 0.40
    min_info_gain_bits: float = 0.02
    # Optional speed-up for a future model with many classes.  None = EIG over all
    # diseases.  k = EIG over the top-k diseases by posterior, renormalised.  The
    # posterior and the stop rules always use the full distribution.
    eig_top_k: int | None = None
    # Upper bounds (days after sowing) of seedling / vegetative / reproductive;
    # anything later is 'ripening'.  Placeholder; B to confirm with KAU POP.
    stage_bounds_days: tuple[int, int, int] = (20, 55, 90)
    # Floor applied to p_cnn, P_train and the context prior before dividing and
    # multiplying, so no posterior is exactly 0 or 1.
    prob_floor: float = 1e-6
    # Follow-up rule table (ENGINE.md section 10): at or above this share of hills
    # affected, the status is WORSENING.  Placeholder.
    followup_worsening_pct: int = 50


# --------------------------------------------------------------------------
# State and outputs
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class EngineState:
    """Everything the engine remembers between calls.  JSON-serialisable.

    posterior   : disease_id -> probability.  Sums to 1 (±1e-9), each in (0, 1).
    asked       : questions shown, in order.  The last one may still be unanswered.
    answers     : (question_id, option_id) pairs, in order.
    mode        : 'image' (CNN used) or 'symptom_only' (no photo, or OOD).
    engine_version : set by the implementation; A stores it with the case.
    status      : 'open' until a Confirm or Escalate is returned.  This is the
                  field that makes CaseAlreadyDecided possible.  (Addition to
                  the brief: without it the state cannot say the case is over.)
    """

    posterior: dict[DiseaseId, float]
    asked: tuple[QuestionId, ...]
    answers: tuple[tuple[QuestionId, OptionId], ...]
    mode: Mode
    engine_version: str
    status: CaseStatus = "open"

    def to_dict(self) -> dict[str, Any]:
        """JSON-compatible dict (tuples become lists).  Use for a JSONB column."""
        d = asdict(self)
        d["asked"] = list(self.asked)
        d["answers"] = [list(a) for a in self.answers]
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EngineState:
        """Inverse of ``to_dict``.  Raises ValueError on missing or unknown keys."""
        expected = {"posterior", "asked", "answers", "mode", "engine_version", "status"}
        if set(d) != expected:
            raise ValueError(f"EngineState keys {sorted(d)} != {sorted(expected)}")
        return cls(
            posterior={str(k): float(v) for k, v in d["posterior"].items()},
            asked=tuple(str(q) for q in d["asked"]),
            answers=tuple((str(q), str(o)) for q, o in d["answers"]),
            mode=d["mode"],
            engine_version=str(d["engine_version"]),
            status=d["status"],
        )

    def to_json(self) -> str:
        """Canonical JSON text (sorted keys, so equal states give equal text)."""
        return json.dumps(self.to_dict(), sort_keys=True)

    @classmethod
    def from_json(cls, s: str) -> EngineState:
        """Inverse of ``to_json``.  Round trip must be lossless."""
        return cls.from_dict(json.loads(s))


@dataclass(frozen=True)
class Ask:
    """Show question ``question_id`` next.  ``question_number`` is 1-based."""

    question_id: QuestionId
    question_number: int
    state: EngineState


@dataclass(frozen=True)
class Confirm:
    """Diagnosis reached.  ``disease_id == 'normal'`` means A issues NO treatment plan."""

    disease_id: DiseaseId
    posterior: float
    state: EngineState


@dataclass(frozen=True)
class Escalate:
    """Engine will not decide; hand the case to the KVK path (A defines the API)."""

    reason: EscalateReason
    state: EngineState


NextStep: TypeAlias = Ask | Confirm | Escalate


# --------------------------------------------------------------------------
# Knowledge access (A writes the Postgres version; tests use an in-memory one)
# --------------------------------------------------------------------------
class KnowledgeRepo(Protocol):
    """Read-only view of the knowledge base.  All methods must be deterministic."""

    def diseases(self) -> Sequence[DiseaseId]:
        """All disease ids, including 'normal'.  Must equal the CNN's class set."""
        ...

    def questions(self) -> Sequence[QuestionId]:
        """All question ids."""
        ...

    def options(self, question_id: QuestionId) -> Sequence[OptionId]:
        """Option ids of one question.  Raises UnknownQuestion if not found."""
        ...

    def likelihood(
        self, disease_id: DiseaseId, question_id: QuestionId, option_id: OptionId
    ) -> float:
        """P(option | disease, question), ALREADY normalised: for fixed
        (disease, question) the values over ``options(question_id)`` sum to 1.
        Always > 0 (a floor), so no answer can eliminate a disease.  If B has no
        row for the pair, return the uniform value 1 / len(options): the question
        then says nothing about that disease."""
        ...

    def train_prior(self) -> dict[DiseaseId, float]:
        """P_train(d): class frequencies of the CNN's TRAIN split
        (training/splits.csv).  Sums to 1, all > 0."""
        ...

    def context_prior(
        self, stage: Stage, season: Season, variety: str | None
    ) -> dict[DiseaseId, float]:
        """pi_ctx(d | stage, season [, variety]).  Sums to 1.  Uniform until B
        supplies data.  (Addition to the brief: the engine needs a source for
        pi_ctx and the repo is the only door to knowledge.)"""
        ...


# --------------------------------------------------------------------------
# Follow-up input / output
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class FollowupInput:
    """Farmer's Day-7 / Day-14 check-in answers.  ``pct_hills_affected`` is 0-100."""

    day: FollowupDay
    treatment_applied: bool
    new_lesions_on_new_leaves: bool
    patch_spreading: bool
    pct_hills_affected: int


@dataclass(frozen=True)
class FollowupResult:
    status: FollowupStatus
    action: FollowupAction


# --------------------------------------------------------------------------
# Derived context
# --------------------------------------------------------------------------
def growth_stage(ctx: Context, cfg: EngineConfig) -> Stage:
    """Stage from days after sowing = (ctx.today - ctx.sowing_date).days and
    ``cfg.stage_bounds_days``:  d <= b0 seedling, <= b1 vegetative,
    <= b2 reproductive, else ripening.  Raises ValueError if today < sowing_date."""
    raise NotImplementedError


# --------------------------------------------------------------------------
# The engine
# --------------------------------------------------------------------------
class Engine(Protocol):
    """Any implementation (StubEngine today, the real engine later) satisfies this."""

    engine_version: str

    def start(
        self, cnn: CnnOutput, ctx: Context, repo: KnowledgeRepo, cfg: EngineConfig
    ) -> NextStep:
        """Begin a case from a photo.

        1. If ``cnn.ood`` or max(cnn.probs) < cfg.ood_max_prob: behave as
           ``start_symptom_only`` (mode 'symptom_only', prior = pi_ctx alone).
           Whether that path may instead return Escalate('ood') is an open
           question for the contracts meeting.
        2. Else p0(d) ∝ max(cnn.probs[d], floor) / max(P_train(d), floor)
           * max(pi_ctx(d), floor), normalised.  mode = 'image'.
        3. Apply the stop rules (ENGINE.md §4).  The CNN alone may already be
           >= confirm_threshold -> Confirm with zero questions.
        """
        raise NotImplementedError

    def answer(
        self,
        state: EngineState,
        question_id: QuestionId,
        option_id: OptionId,
        repo: KnowledgeRepo,
        cfg: EngineConfig,
    ) -> NextStep:
        """Record one answer and decide again.

        Checks, in order: state.status != 'open' -> CaseAlreadyDecided;
        question_id already in state.answers -> QuestionAlreadyAnswered;
        question_id unknown or not the pending question -> UnknownQuestion;
        option_id not in repo.options -> InvalidOption.
        Then post(d) ∝ post(d) * repo.likelihood(d, q, o), normalise, and apply
        the stop rules.  The input state is never mutated.
        """
        raise NotImplementedError

    def start_symptom_only(
        self, ctx: Context, repo: KnowledgeRepo, cfg: EngineConfig
    ) -> NextStep:
        """Begin a case with no usable photo.  p0(d) ∝ pi_ctx(d) over all
        diseases.  mode = 'symptom_only'.  Same stop rules; with no CNN a
        Confirm is only possible after answers."""
        raise NotImplementedError

    def followup(
        self, inp: FollowupInput, cfg: EngineConfig = EngineConfig()
    ) -> FollowupResult:
        """C6 rules table: check-in answers -> status and action.  Pure.
        Raises ValueError if pct_hills_affected is outside 0-100.
        (``cfg`` is an addition to the brief so follow-up thresholds also live
        in EngineConfig.)"""
        raise NotImplementedError
