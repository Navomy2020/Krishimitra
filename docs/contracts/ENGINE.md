# Diagnosis engine contract (member C)

Status: **DRAFT for the Day-0 contracts meeting.** Code contract: `engine_interface.py`. Stand-in: `stub_engine.py`. Tests any implementation must pass: `test_engine_contract.py`.

Flow: photo → input gate (A) → CNN, temperature-scaled (A) → **engine (C)** → treatment plan (B) → Day-7/14 follow-up (C rules) → KVK escalation.

## 1. What the engine is

- **Pure and stateless.** Every call takes state in and returns a *new* state. A stores it in `cases.engine_state` (JSONB) via `EngineState.to_dict()` / `to_json()`. The state carries `engine_version`.
- **No database access.** Knowledge comes through `KnowledgeRepo` (`diseases`, `questions`, `options`, `likelihood`, `train_prior`, `context_prior`).
- **IDs only, no text.** A maps ids to message keys for D.
- **Deterministic.** Same input gives the same output. Posteriors are computed in sorted `disease_id` order. Ties: smaller `question_id` wins, then smaller `disease_id`.
- **All thresholds in `EngineConfig`** (defaults below). Nothing is a module constant.
- **Disease ids** are exactly the 10 strings in `disease_classifier_v1/class_names.json`. The engine never hard-codes the list; it reads `repo.diseases()`.

| `EngineConfig` field | Default | Meaning |
|---|---|---|
| `confirm_threshold` | 0.85 | Confirm when max posterior reaches this |
| `max_questions` | 3 | Hard cap on questions per case |
| `ood_max_prob` | 0.40 | CNN max probability below this = treated as OOD |
| `min_info_gain_bits` | 0.02 | Placeholder; tuned in C4/C5 |
| `eig_top_k` | `None` | `None` = EIG over all diseases; `k` = top-k only (future, many classes) |
| `stage_bounds_days` | (20, 55, 90) | Placeholder stage cut-offs; B to confirm |
| `prob_floor` | 1e-6 | Floor on `p_cnn`, `P_train`, `pi_ctx` |
| `followup_worsening_pct` | 50 | Placeholder for the follow-up table (§8) |

## 2. Types in one table

| Type | Fields |
|---|---|
| `Context` | `sowing_date`, `season` (`virippu`/`mundakan`/`puncha`), `variety` or None, `today`. Growth stage is derived from the dates. |
| `CnnOutput` | `probs` (already T = 0.589 scaled by A; keys = `repo.diseases()`; sums to 1), `ood` |
| `EngineState` | `posterior`, `asked`, `answers`, `mode` (`image`/`symptom_only`), `engine_version`, `status` (`open`/`confirmed`/`escalated`) |
| `Ask` | `question_id`, `question_number` (1-based), `state` |
| `Confirm` | `disease_id`, `posterior`, `state` |
| `Escalate` | `reason` (`low_confidence`/`no_separating_question`/`ood`), `state` |
| `FollowupInput` | `day` (7/14), `treatment_applied`, `new_lesions_on_new_leaves`, `patch_spreading`, `pct_hills_affected` (0-100) |
| `FollowupResult` | `status`, `action` |

`status` on `EngineState` is an addition to the original brief: without it the state cannot tell the engine that the case is over, so `CaseAlreadyDecided` could not be raised from state alone.

## 3. Initial posterior

### 3.1 Formula (DECISION TO CONFIRM)

```
p0(d)  ∝  p_cnn(d) / P_train(d)  ×  pi_ctx(d | stage, season)
```

then normalised so the values sum to 1. Before use, `p_cnn`, `P_train` and `pi_ctx` are each floored at `prob_floor`, so no posterior is ever exactly 0 or 1 (a float32 softmax can output exactly 0.0).

- `p_cnn`: A's temperature-scaled output.
- `P_train(d)`: class frequency in the **train split** (`training/splits.csv`, 7035 images; from 3.3% for `bacterial_panicle_blight` to 17.2% for `normal`).
- `pi_ctx`: context prior from B's data via `repo.context_prior(stage, season, variety)`. **Uniform until B provides it.**

**Why divide by `P_train`.** The CNN learned the class mix of its training set. Without the division, that mix would be counted once inside `p_cnn` and again if `pi_ctx` is also a "how common is this disease" prior.

**The architecture diagram writes `prior = softmax_T(CNN) × context`, without the `P_train` term.** The task division (C2) and this contract include it. This must be agreed.

### 3.2 What the `P_train` term actually does (worked examples, flat `pi_ctx`)

Train frequencies: blast 0.166, tungro 0.105, bacterial_panicle_blight 0.033.

| CNN says | After `/ P_train`, normalised |
|---|---|
| tungro 0.60, blast 0.40 | tungro **0.70**, blast 0.30 (rare class gains) |
| blast 0.90, bacterial_panicle_blight 0.10 | blast **0.64**, bacterial_panicle_blight 0.36 |

Consequences to discuss:

1. The confirm check at `start()` runs on `p0`, not on `p_cnn`. A CNN at 0.90 for a common class can fall below 0.85 and trigger questions.
2. With a flat `pi_ctx`, the division silently assumes all 10 diseases are equally common in Kerala fields. That is probably wrong (`normal` and `blast` likely dominate). It is only correct once `pi_ctx` carries a real field prevalence.
3. Alternatives: (a) keep the term and accept more questions (safer for rare classes); (b) drop it while `pi_ctx` is flat (matches the diagram); (c) keep it but only confirm-at-start on `p_cnn`. **C4 simulation should compare (a) and (b) on the hard pairs** (downy_mildew vs brown_spot, tungro vs blast) before this is frozen. Default in the contract: (a).

### 3.3 Context prior

`growth_stage(ctx, cfg)`: with `d = (today - sowing_date).days`, `d <= b0` seedling, `<= b1` vegetative, `<= b2` reproductive, otherwise ripening (`b0, b1, b2 = stage_bounds_days`). `today < sowing_date` raises `ValueError`.

`season` is taken from `Context` as given and is not re-derived from the sowing date. `variety` is passed through to the repo; the training data is 67% ADT45, so expect no signal from it for now.

## 4. Answering a question

```
post(d)  ∝  post(d) × P(option | d, question)
```

normalised. `P(option | d, question)` is `repo.likelihood(d, q, o)`. Because every likelihood is > 0, no answer can eliminate a disease.

`answer()` checks, in this order, and raises:

1. `CaseAlreadyDecided`, if `state.status` is not `open` (A: HTTP 409)
2. `QuestionAlreadyAnswered`, if the question is already in `answers` (409)
3. `UnknownQuestion`, if the question is not in the repo **or is not the pending question** (the last asked, unanswered one) (422)
4. `InvalidOption`, if the option is not in `repo.options(q)` (422)

## 5. Choosing the next question (expected information gain)

For every question `q` not yet asked:

```
P(o)        = Σ_d post(d) · P(o | d, q)
post(d | o) = post(d) · P(o | d, q) / P(o)
EIG(q)      = H(post) − Σ_o P(o) · H(post | o)
H(p)        = − Σ_d p(d) · log2 p(d)        (bits; 0·log 0 = 0)
```

The best question is the one with the highest EIG; ties go to the smaller `question_id`. All unasked questions are scored (cheap with ~10 diseases). If `eig_top_k = k`, sums run over the k most probable diseases, renormalised; the posterior and stop rules still use all diseases.

## 6. Stop rules (checked in this order, after `start()` and after every `answer()`)

| # | Condition | Result |
|---|---|---|
| 1 | `max post ≥ confirm_threshold` | `Confirm(argmax, post)` |
| 2 | questions asked = `max_questions` | `Escalate('low_confidence')` |
| 3 | best EIG < `min_info_gain_bits` (or no unasked question left) | `Escalate('no_separating_question')` |
| 4 | otherwise | `Ask(best question, number = asked + 1)` |

Rule 1 also runs in `start()`: the CNN alone may reach 0.85, which gives a `Confirm` with zero questions. Every returned step carries the new `EngineState`; its `status` is `confirmed` / `escalated` for the first three results and `open` for `Ask`.

## 7. Out-of-distribution and symptom-only

If `cnn.ood` or `max(p_cnn) < ood_max_prob`, `start()` runs in `symptom_only` mode: the posterior starts from `pi_ctx` alone over all diseases, then the same rules apply. `start_symptom_only(ctx, ...)` is the same path for "no photo".

Note: after the temperature (T = 0.589 sharpens the distribution), a max probability below 0.40 will be rare, so the `ood` flag from A's gate does most of the OOD work. In symptom-only mode with a flat prior and at most 3 questions, `Confirm` will often be out of reach and the result will be `Escalate`. Open question: should an OOD photo skip questions and return `Escalate('ood')` directly? The type allows it; the default here follows the brief (symptom-only).

## 8. The `normal` class

`normal` is a class like the others and can be confirmed. **`Confirm('normal')` means A issues no treatment plan** (and B's treatments table needs no `normal` rows). The follow-up flow does not start for it.

## 9. Likelihood format (proposal for B)

B's sheet stores level words: `always = 0.9`, `often = 0.6`, `sometimes = 0.3`, `rarely = 0.05`. **B's seed script normalises them per (disease, question)** so that `P(o | d)` sums to 1 over the options. `repo.likelihood` returns the normalised value.

Example, question "lesion shape", disease X: diamond = often (0.6), oval = sometimes (0.3), streak = rarely (0.05). Sum 0.95, so P = 0.63, 0.32, 0.05. The floor stays > 0 by construction.

A missing (disease, question) row means "no information": the repo returns `1 / n_options`.

## 10. Follow-up rules (C6 draft table)

`followup(inp, cfg)` is a pure function. Placeholder table, first matching row wins:

| # | Condition | Status | Action |
|---|---|---|---|
| 1 | `treatment_applied` is false | `NOT_TREATED` | `REMIND` |
| 2 | `patch_spreading` or `pct_hills_affected ≥ followup_worsening_pct` | `WORSENING` | `SWITCH_OR_ESCALATE` |
| 3 | `new_lesions_on_new_leaves`, day 7 | `STABLE` | `REPEAT` |
| 4 | `new_lesions_on_new_leaves`, day 14 | `STABLE` | `SWITCH_OR_ESCALATE` |
| 5 | otherwise | `IMPROVING` | `CONTINUE` |

Limits of this table, for the meeting: the input has **no baseline** (the % hills at diagnosis), so `pct_hills_affected` can only be compared with an absolute cutoff; and the original C6 also took a new-growth CNN disease-vs-normal probability, which this input does not carry. The MVP plan lists Day-7 only; Day 14 is in the type but may be deferred.

## 11. Errors → HTTP (for A)

| Exception | HTTP |
|---|---|
| `CaseAlreadyDecided` | 409 |
| `QuestionAlreadyAnswered` | 409 |
| `UnknownQuestion` | 422 |
| `InvalidOption` | 422 |
| `ValueError` (bad CNN probs, dates, percent) | 422 / 500, A's choice |

`Escalate` is **not** an error. It is a normal return value; A decides the API shape (see below).

## 12. To confirm in the contracts meeting

| # | Topic | Who | Proposal |
|---|---|---|---|
| 1 | `P_train` term in the initial posterior (§3) | A, B, C | Keep; compare with the diagram version in C4 |
| 2 | Likelihood normalisation and missing rows (§9) | B | Seed script normalises; missing = uniform |
| 3 | What `Escalate` means for the API: status code, case state, what A returns to D for each of the three reasons | A | Return 200 with `decision: ESCALATE` + reason, case state `ESCALATED` |
| 4 | Day-14 follow-up in or out of the MVP; missing baseline and CNN signal (§10) | A, C | Day 7 only for MVP |
| 5 | `normal` class means no plan (§8) | A, B | Yes |
| 6 | OOD photo: symptom-only questions or direct `Escalate('ood')` (§7) | A, C | Symptom-only |
| 7 | `repo.context_prior(...)` exists and B supplies data (§3.3) | A, B | Uniform until C4 |
| 8 | Stage cut-offs and season definition (§3.3) | B | Placeholders (20, 55, 90) |
| 9 | `EngineState.status` field added (§2) | A | Add to `cases.engine_state` schema |
