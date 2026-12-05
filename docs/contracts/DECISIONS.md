# Krishimitra Crop Health Agent - Contract Decisions (Day 0)

Files: `schema.sql` (PostgreSQL 16), `openapi.yaml` (OpenAPI 3.1), this file.
Status: DRAFT for the contracts meeting. Author: Navya (A, Backend & integrator).

## 1. Decided

- **PostgreSQL 16** (not SQLite) for development and pilot.
- **Local Postgres via docker-compose** for everyone.
- **Images live in MinIO/S3; only object keys (`case_images.storage_key`) are stored in the DB.**
- Farmer-visible text is always `{key, params}`; D renders Malayalam/English.
- Photo limits: JPEG/PNG, max 5 MB per photo, max 3 photos.
- Treatment preference and days to harvest are asked just before the plan: `POST /health/plan/{case_id}` stores them on the case (`cases.preference`, `cases.days_to_harvest`) and issues the plan; `GET` returns the issued plan. Severity is not collected for now.
- Retake: the farmer sends new photos to `/health/diagnose` with the `case_id` of the case in state `RETAKE`. It stays the same case (so the one-open-case rule holds) and the photos are stored with `kind = 'retake'`. No limit on the number of retakes for now.
- Follow-up `answers` use the field names of the engine's `FollowupInput`. The engine returns status in upper case (`IMPROVING`); the gateway lower-cases it for the API and the database.
- `GET /health/plan/{case_id}` returns `{plan_id, plan}`. `plan` is member B's JSON, unchanged, as defined by `plan.schema.json`.

## 2. Open for the contracts meeting (my suggestion in bold)

| # | Question | Suggestion |
|---|----------|-----------|
| 1 | Follow-up on Day 7 only, or Day 7 + Day 14? | **Day 7 + 14** in the contract (`day IN (7,14)`); ship only Day 7 if time is short. |
| 2 | Weather in the context prior, or not? | **No for v1.** Use sowing date + season only; add weather later. |
| 3 | Is `/health/symptoms` (no-photo path) in scope? | **Out of scope for v1.** Endpoint stays in the spec as a mock only. |
| 4 | Rice-or-not check in the input gate? | **Yes**, cheap and avoids garbage diagnoses (`RETAKE` with `retake.not_rice`). |
| 5 | Scope of one-open-case rule: per field, or per field + disease? | **Per field** (simplest). ASSUMPTION implemented in `uq_cases_one_open_per_field`. |
| 6 | Keep `/farmers` and `/fields` endpoints? | **Yes.** Not in the daily plan, but the context prior needs sowing date and season. |
| 7 | How are level words (0.9 / 0.6 / 0.3 / 0.05) normalised so p sums to 1 per (disease, question)? | **Treat words as raw weights and divide by the sum over that question's options** (`p_i = w_i / sum_j w_j`). Seed script (B5) computes it, rounds to 5 dp, puts the rounding remainder on the largest option, and fails if the sum is not within 1e-4 of 1. Every question needs at least 2 options (a single option would force p = 1, which the CHECK rejects). |

## 3. Assumptions I made (not stated in the brief - please confirm)

1. `likelihoods.p` is `NUMERIC(6,5)`; `severity_pct` is `NUMERIC(5,2)`; `area_ha` is `NUMERIC(10,4)`; dose rates are `NUMERIC(10,3)`.
2. Phone numbers are E.164 (`+91...`); `district` is the Kerala district name and routes KVK escalation.
3. `fields.lat/lon/area_ha` are required; `variety`, `sowing_date`, `season` are nullable in DB and optional in the API (engine falls back to no context prior).
4. Extra constraints beyond the brief: `UNIQUE(case_id, day)` on followups; `sha256` must be 64 lowercase hex chars; `case_events` blocks UPDATE by trigger; `updated_at` is maintained by trigger.
5. FK delete rules: farmer -> fields -> cases -> events/images/plans/followups/escalations are `CASCADE`; `cases.diagnosis -> diseases` is `RESTRICT`; `cases.superseded_by` is `SET NULL`; knowledge children cascade from `diseases`/`symptom_questions`.
6. `treatments.id` and `preventive_measures.id` are TEXT (knowledge data); `stage_min/max` are INT days after sowing.
   Changed to fit B's CSVs: `treatments` has `application`, `rate_per_ha_max`, `water_l_per_ha`; `product` may be empty only for `cultural`; `organic` empty means unknown.
7. `pop_ref` is NOT NULL on `treatments` only. It is nullable on `diseases` (POP does not cover every class), `likelihoods` and `preventive_measures`. `diseases.name_ml` is nullable until translated; `plant_part` may be empty only for `normal`.
8. API: `Diagnosis.posterior` is a single number (posterior of `disease_id`), not a map. `NextStep` carries a `type` discriminator (`question|diagnosis|retake|escalation`).
9. API: `/health/symptoms` request is `{field_id, picks:[{question_id, option_id}]}` (my proposal).
10. API: `/health/followup` sends `answers` as a JSON-encoded multipart part; 409 is returned when the case is not in a state that accepts the call.
11. API: no auth (`security: []`) - OPEN, decide before the pilot. Error codes in examples (`PHONE_EXISTS`, `CASE_WRONG_STATE`, ...) are proposals.
12. `/health/diagnose` returns `409` if the field already has an open case; `RETAKE` and `ESCALATION` are returned as `next`, not as errors.
13. KVK contact fields in the escalate response (`name`, `phone`, `district`) are placeholders; the real KVK data source is undecided. KCC number is `1800-180-1551` as given.

## 4. Meeting checklist

**Member B (knowledge / plan)**
- `diseases.id` values must equal `training/class_names.json` (C owns that file; it did not exist when I wrote this).
- Agree level-word normalisation (#7) and that the seed script (B5) validates sum-to-1 per (disease, question).
- Agree `plan.schema.json` (openapi.yaml now references it) and set `plans.plan_schema_version` from it.
- Confirm numeric columns/units for treatments (`rate_unit`, per-L vs per-ha, `phi_days`, stage range).
- List all message keys (`text_key`, `label_key`, `plan.*`, `prev.*`) for D.

**Member C (CNN + engine)**
- Provide `class_names.json` and `preprocess.json`; I have not seen either.
- Confirm `top3` shape `[{disease_id, prob}]`, and that `engine_state` is an opaque blob the gateway only stores and returns.
- Confirm the confidence threshold behind `Diagnosis.confirmed`, and when the engine returns Retake / Escalation.
- Confirm the rice-or-not gate (#4), the weather decision (#2) and the cap of 3 questions.
- Confirm how the new-leaf photo changes `status`.

**Member D (app)**
- Run Prism on `openapi.yaml`; check every screen against the examples (question, diagnosis, retake, escalation, plan, errors).
- Own the message-key catalogue for ml/en, including error keys (`err.*`).
- Confirm multipart upload of up to 3 photos, the 5 MB client-side limit, and how resume uses `GET /health/cases/{id}`.
- Confirm whether the no-photo symptoms path is needed (#3) and the follow-up days (#1).
