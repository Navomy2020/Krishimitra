"""StubEngine: a placeholder that satisfies the engine contract (member C).

A uses this until the real engine lands.  It has NO Bayesian logic:

* Questions: the first ``cfg.max_questions`` ids of ``sorted(repo.questions())``,
  always in that order, always all of them (it never confirms early, even if the
  CNN is already sure).
* Posterior: the CNN probabilities, floored and normalised.  No P_train term, no
  context prior, and answers do NOT change it.  (Symptom-only: uniform.)
* Decision after the questions: ``Confirm`` the CNN top-1 (ties: smaller
  disease_id).  In symptom-only mode there is no CNN top-1, so it returns
  ``Escalate('low_confidence')``.
* follow-up: the draft rule table from ENGINE.md section 10.

It does enforce every error the contract promises, so A can test the HTTP
mapping against it.
"""

from __future__ import annotations

from dataclasses import replace

from engine_interface import (
    Ask,
    CaseAlreadyDecided,
    CnnOutput,
    Confirm,
    Context,
    DiseaseId,
    EngineConfig,
    EngineState,
    Escalate,
    EscalateReason,
    FollowupAction,
    FollowupInput,
    FollowupResult,
    InvalidOption,
    KnowledgeRepo,
    NextStep,
    OptionId,
    QuestionAlreadyAnswered,
    QuestionId,
    UnknownQuestion,
)

STUB_VERSION = "stub-0.1"


def _normalise(raw: dict[DiseaseId, float], floor: float) -> dict[DiseaseId, float]:
    """Floor, then divide by the sum.  Iterates in sorted key order (determinism)."""
    keys = sorted(raw)
    floored = {k: max(raw[k], floor) for k in keys}
    total = sum(floored[k] for k in keys)
    return {k: floored[k] / total for k in keys}


def _argmax(post: dict[DiseaseId, float]) -> DiseaseId:
    """Highest probability; ties go to the smaller disease_id."""
    best = ""
    best_p = -1.0
    for k in sorted(post):
        if post[k] > best_p:
            best, best_p = k, post[k]
    return best


class StubEngine:
    engine_version: str = STUB_VERSION

    # ------------------------------------------------------------------
    def start(
        self, cnn: CnnOutput, ctx: Context, repo: KnowledgeRepo, cfg: EngineConfig
    ) -> NextStep:
        diseases = sorted(repo.diseases())
        if sorted(cnn.probs) != diseases:
            raise ValueError("cnn.probs keys do not match repo.diseases()")
        if abs(sum(cnn.probs.values()) - 1.0) > 1e-6:
            raise ValueError("cnn.probs must sum to 1")
        if cnn.ood or max(cnn.probs.values()) < cfg.ood_max_prob:
            return self.start_symptom_only(ctx, repo, cfg)
        state = EngineState(
            posterior=_normalise(dict(cnn.probs), cfg.prob_floor),
            asked=(),
            answers=(),
            mode="image",
            engine_version=self.engine_version,
        )
        return self._decide(state, repo, cfg)

    # ------------------------------------------------------------------
    def start_symptom_only(
        self, ctx: Context, repo: KnowledgeRepo, cfg: EngineConfig
    ) -> NextStep:
        uniform = {d: 1.0 for d in repo.diseases()}
        state = EngineState(
            posterior=_normalise(uniform, cfg.prob_floor),
            asked=(),
            answers=(),
            mode="symptom_only",
            engine_version=self.engine_version,
        )
        return self._decide(state, repo, cfg)

    # ------------------------------------------------------------------
    def answer(
        self,
        state: EngineState,
        question_id: QuestionId,
        option_id: OptionId,
        repo: KnowledgeRepo,
        cfg: EngineConfig,
    ) -> NextStep:
        if state.status != "open":
            raise CaseAlreadyDecided(state.status)
        if question_id in {q for q, _ in state.answers}:
            raise QuestionAlreadyAnswered(question_id)
        pending = state.asked[-1] if len(state.asked) > len(state.answers) else None
        if question_id not in repo.questions() or question_id != pending:
            raise UnknownQuestion(question_id)
        if option_id not in repo.options(question_id):
            raise InvalidOption(option_id)
        new_state = replace(state, answers=state.answers + ((question_id, option_id),))
        return self._decide(new_state, repo, cfg)

    # ------------------------------------------------------------------
    def followup(
        self, inp: FollowupInput, cfg: EngineConfig = EngineConfig()
    ) -> FollowupResult:
        if not 0 <= inp.pct_hills_affected <= 100:
            raise ValueError("pct_hills_affected must be 0-100")
        if inp.day not in (7, 14):
            raise ValueError("day must be 7 or 14")
        if not inp.treatment_applied:
            return FollowupResult("NOT_TREATED", "REMIND")
        if inp.patch_spreading or inp.pct_hills_affected >= cfg.followup_worsening_pct:
            return FollowupResult("WORSENING", "SWITCH_OR_ESCALATE")
        if inp.new_lesions_on_new_leaves:
            action: FollowupAction = "REPEAT" if inp.day == 7 else "SWITCH_OR_ESCALATE"
            return FollowupResult("STABLE", action)
        return FollowupResult("IMPROVING", "CONTINUE")

    # ------------------------------------------------------------------
    def _decide(
        self, state: EngineState, repo: KnowledgeRepo, cfg: EngineConfig
    ) -> NextStep:
        """Fixed script: ask the next question in sorted order, then finish."""
        script = sorted(repo.questions())[: max(cfg.max_questions, 0)]
        n = len(state.asked)
        if n < len(script):
            nxt = script[n]
            return Ask(nxt, n + 1, replace(state, asked=state.asked + (nxt,)))
        if state.mode == "image":
            top = _argmax(state.posterior)
            done = replace(state, status="confirmed")
            return Confirm(top, state.posterior[top], done)
        reason: EscalateReason = (
            "low_confidence" if n >= cfg.max_questions else "no_separating_question"
        )
        return Escalate(reason, replace(state, status="escalated"))
