# Day 0 Contract Review: Crop Health Agent

**Reviewed:** `origin/main` at `4b69862` (`docs/contracts/` is identical to local `main` at `139d4e0`).
**Also looked at (unmerged):** `origin/feat/D-mock-client`, `origin/feat/knowledge-contracts`, `origin/feat/knowledge-b3-empty-csvs`.
**Scope:** review only. No existing file was changed. This report is the only file added.

## Verdict: NOT READY for integration work

Each document is mostly sound on its own, and the existing checks pass on a clean LF copy. The documents do not fit each other: B's sample data does not load into A's schema, B's plan does not match A's API, A's API cannot express a photo retake, and the dose template can round a quantity wrongly.

**What can start now:** B1 (expert contact), C1 (context prior) and A1 (project skeleton, without freezing the schema) are not blocked. D can keep building screens, but against API examples that will change.
**What must wait:** A2 (DB models), B5 (seed), A6 (endpoints) and D's real wiring, until the Critical items are decided and merged.

Labels used: **[Verified]** = I ran it or read it directly in the files. **[Inferred]** = follows from the files but was not executed. **[Decision]** = the team must choose; I only suggest.

---

## 1. File presence

All 11 expected files exist. **None is missing.** [Verified]

| Member | Expected | Found at |
|---|---|---|
| A | `schema.sql`, `openapi.yaml` | `docs/contracts/` |
| B | `sheets_format.md`, `plan.schema.json`, `plan_sample_blast.json` | `docs/contracts/` |
| B | `diseases.csv`, `questions.csv`, `likelihoods.csv`, `treatments.csv` | `docs/contracts/samples/` (not the top folder; matches `sheets_format.md` §1) |
| C | `engine_interface.py` | `docs/contracts/` |
| D | `message_keys.yaml` | `docs/contracts/` |

Extra files, also reviewed: `question_options.csv`, `preventive_measures.csv`, `message_keys_b.yaml`, `check_samples.py`, `check_keys.py`, `OPEN_QUESTIONS.md`, `ENGINE.md`, `stub_engine.py`, `test_engine_contract.py`, `conftest.py`, `DECISIONS.md`, `MESSAGE_KEYS.md`, `SCREENS.md`.

**Branch state** [Verified]: three branches hold Day 0/Day 1 work that is not in `main`. Each merges into `main` without conflict when tried alone.

| Branch | Contains |
|---|---|
| `feat/D-mock-client` | client code, 6 new `err.*` keys, `docs/STATUS.md` |
| `feat/knowledge-contracts` | `check_samples.py` CRLF fix and `--no-plan`; question C9 (context prior) |
| `feat/knowledge-b3-empty-csvs` | header-only CSVs in `knowledge/` |

All contracts are marked DRAFT, and I found no record that all four members agreed them (gate G0).

---

## 2. Technical validation results

| Check | Result |
|---|---|
| `schema.sql` on an empty database | **Pass**, on a temporary PostgreSQL **18** cluster. Not run on PostgreSQL 16, the stated target. |
| Load B's sample CSVs into A's schema | **Fail**, see C1 |
| `openapi.yaml` (openapi-spec-validator) | **Pass** |
| OpenAPI JSON examples against their schemas (23; multipart examples skipped) | **Pass** |
| API example keys against both key files | **Fail**: 18 of 19 missing on `main`, 12 still missing with D's branch |
| `plan.schema.json` is a valid Draft 2020-12 schema; sample plan validates | **Pass** |
| B's sample plan against the API's `Plan` schema | **Fail**: `plan_id`, `summary`, `treatments` missing |
| Plan `disease_id` enum equals `class_names.json` minus `normal` | **Pass** |
| YAML, JSON, Python parse; CSVs not ragged | **Pass** |
| `pytest test_engine_contract.py` | **84 passed, 9 skipped** (skips are the real-maths tests, expected with the stub) |
| `mypy --strict` on `engine_interface.py`, `stub_engine.py` | **Pass** |
| `check_samples.py` on a clean LF export | **Pass**: 0 errors, 5 duplicate-key warnings |
| `check_samples.py` in this Windows working copy | **Fail: 6 errors** (CRLF), see H12 |
| `check_keys.py` on `main` | Exit 0, "0 errors", but also lists many missing keys, see M10 |
| `P_train` figures quoted in `ENGINE.md` vs `training/splits.csv` | **Match** |

**Not verified:** agronomic correctness, POP page citations and doses (I did not check them against the book), Malayalam wording, the confusion-matrix counts, and behaviour under Prism or in a browser.

Note: `check_keys.py` scans every `.md` file in the folder, so this report will add entries to its "Missing keys" list. That is not a contract defect.

---

## 3. Individual reviews

### A. Backend (`schema.sql`, `openapi.yaml`, `DECISIONS.md`)

**Good:** schema runs cleanly; constraints and comments are careful; `engine_state` JSONB matches the engine's design; the spec is valid and its examples match its own schemas.

**Problems:** knowledge tables were written without B's column list (C1). The API has gaps in the case flow (C3, C4, H5, H6) and still carries placeholder plan, question and option shapes (C2, H7). `DECISIONS.md` says `class_names.json` is in `training/` and "did not exist"; it is at `disease_classifier_v1/class_names.json`.

### B. Agricultural knowledge

**Good:** careful sourcing; empty cells rather than invented values; gaps logged in `GAPS.md`; sample data is internally consistent; the checker is thorough; open questions are listed with defaults.

**Problems:** `sheets_format.md` still says `schema.sql` does not exist (every "Maps to" cell is pending). Likelihood coverage is described two ways: §4.4 says every disease in scope × every option of every question, but `check_samples.py` requires only the diseases listed in `separates` (H1). Only 2 of 10 diseases are sampled, which is the agreed Day 0 scope. Product registration status is NOT VERIFIED and no row is expert-reviewed, as B states.

### C. Diagnosis engine (`engine_interface.py` and companions)

**Good:** the most complete contract: typed, pure, serialisable, with errors, a stub and tests that pass.

**Problems:** requires `sowing_date` and `season`, which A allows to be empty (H3); no way to accept "Not sure" (H2); follow-up input does not match the API (C5); missing-row behaviour distorts results with B's sparse scope (H1). `growth_stage()` is only a signature, so neither A nor the stub validates a future sowing date (M7). Initial-posterior formula is still marked "DECISION TO CONFIRM" and differs from the architecture diagram.

### D. Client and language (`message_keys.yaml`, `MESSAGE_KEYS.md`, `SCREENS.md`)

**Good:** broad catalogue with consistent structure, declared parameter types, and keys mapped to C's enums. D's `STATUS.md` already reports several mismatches found here.

**Problems:** keys needed by the API and the flow are absent (H7, H9); 73 of the 141 combined keys on `main` have no Malayalam and none are `native_reviewed`; `MESSAGE_KEYS.md` is truncated (M9); `SCREENS.md` is saved with escaped Markdown and duplicated at the repository root (L2).

---

## 4. Issues by severity

### Critical

**C1. B's data cannot be loaded into A's schema.** [Verified] Owners: A + B.
Loading the sample CSVs gave 0 diseases, 0 likelihoods, 0 treatments, 0 preventive rows (questions and options loaded).

| Table | CSV (B) | Schema (A) | Effect |
|---|---|---|---|
| diseases | `name_ml` empty (by design in Day 0) | `NOT NULL` | insert fails; all child rows fail on the foreign key |
| diseases | `normal` may omit `plant_part`, `pop_ref`; diseases not covered by POP may omit `pop_ref` | both `NOT NULL` | `normal` cannot be inserted. GAPS.md reports no POP symptom text for `tungro`, `downy_mildew`, `bacterial_panicle_blight` |
| treatments | `application`, `rate_per_ha_max`, `water_l_per_ha`, `notes` | no such columns | insert fails; spray vs soil, dose range and water volume would be lost |
| treatments | `stage_min_das`, `stage_max_das` | `stage_min`, `stage_max` | name mismatch |
| treatments | `organic` empty = unknown | `NOT NULL DEFAULT false` | an explicit NULL fails (verified); omitting the column silently records "not organic" |
| questions | file `questions.csv`, `image_hint`, `evidence_ref` | table `symptom_questions`, `image_hint_url`, no evidence column | renames and data loss |
| likelihoods | `evidence_ref`, `evidence_note` | `pop_ref`, no note column | rename and data loss |

This also breaks the engine: `repo.diseases()` must equal the CNN's 10 classes, otherwise `start()` raises `ValueError` on every photo. [Inferred]

**C2. Treatment plan has two incompatible shapes.** [Verified] Owners: A + B (D consumes).
`plan.schema.json` has `steps[]`, `field`, `preference`, `disclaimer`, `kcc_number`, `{key, params}` text. The API `Plan` is a marked placeholder with `summary`, `treatments[]`, English dose units and `repeat_days`/`phi_days`. B assumes the API returns B's JSON unchanged (OPEN_QUESTIONS A8); it does not.

**C3. A retake cannot be submitted.** [Inferred from the spec and schema] Owner: A.
`/health/diagnose` creates a case, may return `RETAKE`, and takes no `case_id`. `RETAKE` counts as an open case under `uq_cases_one_open_per_field`, and diagnose returns 409 for a field with an open case. The farmer is stuck. The same index keeps a `CONFIRMED` `normal` case open, and no contract says when it becomes `CLOSED`.

**C4. Plan inputs have no source.** [Verified] Owners: A + B + D.
The plan needs `preference` (organic/chemical/any), `days_to_harvest` and, per the task division, severity. No API request, DB column or message key collects preference or days to harvest. `cases.severity_pct` exists but nothing sets it.

**C5. Follow-up input does not match the engine.** [Verified] Owners: A + C (D renders).

| Engine `FollowupInput` | API example `answers` |
|---|---|
| `treatment_applied` | `applied_treatment` |
| `new_lesions_on_new_leaves` | `new_lesions` |
| `patch_spreading` (bool) | `spread: "stable"` (string) |
| `pct_hills_affected` | absent |

`answers` is an untyped object. D's four check-in questions follow the engine, not the API. Status case also differs: engine returns `IMPROVING`; the DB enum rejects it and expects `improving` (verified).

**C6. Dose quantity can be displayed wrongly.** [Verified in the key definition; rounding behaviour inferred] Owners: B + D.
`plan.step.spray_no_water` declares `qty: decimal(0)`, while `plan.step.spray` uses `decimal(2)`. Quantities are rate × area and are often fractional in kg. Arithmetic example using B's sample rate for `tr_brown_spot_02` (1.25 kg/ha): on 0.2 ha the quantity is 0.25 kg, which at 0 decimals displays as "0 kg". A renderer that honours the declared type would give an unsafe instruction.

### High

**H1. Missing likelihood rows favour unrelated diseases.** [Inferred] Owners: B + C.
B writes rows only for diseases in a question's `separates`. C treats a missing row as uniform (1/3 for three options), while a contradicted disease gets about 0.05. After an answer, diseases the question was never about gain against the ones it was. Decide: full 10-disease coverage, or a different missing-row rule.

**H2. "Not sure" cannot be sent.** [Verified] Owners: C + A + D.
D shows `common.not_sure`; B asks whether it needs rows (C3 in OPEN_QUESTIONS); the engine raises `InvalidOption` for any option not in the question; the API has no skip field.

**H3. Optional field data vs required engine data.** [Verified] Owners: A + C.
`sowing_date` and `season` are nullable in the DB and API; `Context` requires both. `DECISIONS.md` assumption 3 says the engine falls back to no context prior; the interface offers no such path.

**H4. `repo.context_prior` and `repo.train_prior` have no agreed data source.** [Verified] Owners: A + B + C.
No CSV or table for the context prior (question C9 is only on an unmerged branch). Nothing says whether A computes `P_train` from `training/splits.csv` at runtime or stores it.

**H5. No-photo path is contradictory.** [Verified] Owners: A + C + D. [Decision]
`DECISIONS.md` suggests out of scope; C and D include it. `/health/symptoms` takes a list of picks up front, but `start_symptom_only` takes none and the engine accepts only the pending question. D has no key or API support for starting symptom-only with zero picks. Low-confidence photos also route to symptom-only inside `start()`.

**H6. The "is this a follow-up?" flow is not in any contract.** [Verified] Owners: A + D.
The MVP plan requires it. There is no endpoint to supersede or close a case, no list of cases by field, the 409 error does not return the open `case_id`, and no message key asks the question.

**H7. API message keys do not exist in the catalogue.** [Verified] Owners: A + D + B.

| API uses | Catalogue has |
|---|---|
| `retake.blurry` | `gate.blurry` |
| `disease.blast` | `dx.blast` |
| `followup.continue_plan`, `followup.escalate_to_kvk` | `fu.action.*` |
| `q.lesion_color`, `opt.grey_center`, `opt.brown_all` | `q.spot_centre`, `opt.spot_centre.*` |
| `opt.lesion_diamond` / `lesion_oval` / `lesion_streak`, option id `diamond` | `opt.lesion_shape.spindle` / `oval` / `streak`, option id `spindle` |
| `plan.blast.summary`, `prev.balanced_nitrogen` | none; preventive keys are `plan.prev.<disease>.*` |
| `err.bad_request` and 5 others | only on D's unmerged branch |

The API example also shows a product, dose, repeat interval and PHI that are not in B's data (D7 in OPEN_QUESTIONS notes the same product is not in KAU-POP). Mock data on screen could be mistaken for advice. Remove or clearly mark it.

**H8. The two key files are not merged.** [Verified] Owners: B + D.
Five duplicate keys (`dx.blast`, `dx.brown_spot`, `q.lesion_shape`, `opt.lesion_shape.oval`, `opt.lesion_shape.streak`). D's client loads only its own copy, so every B-only key, including those in the sample plan, fails to render. That client copy has 130 keys against 136 in D's contract file (the six `err.*` keys are missing). `safeRender` then shows "Service is temporarily busy", which hides the real fault.

**H9. Parameter types that carry keys are not translated.** [Verified in D's branch `renderer.ts`] Owner: D.
`unit_key`, `disease_key` and `text_key` params are inserted as plain strings, so the farmer would see `unit.ml`. `MESSAGE_KEYS.md` does not define how nested keys resolve, or what string a `disease_key` holds.

**H10. Plan structure cannot express all of B's treatments.** [Verified] Owner: B.
`action` is only `spray`, `cultural`, `check`; treatment id, product and quantity are allowed only for `spray`. The soil application `tr_blast_04` cannot be represented. `tr_blast_03` has only `rate_per_l` and no water volume, so the required total `quantity` cannot be computed.

**H11. No contract rule blocks unreviewed data from plans.** [Verified] Owners: A + B. [Decision]
The task division says rows with `reviewed_by = NULL` are blocked. The schema, API and plan schema neither enforce this nor mark a plan as draft. Every current row is unreviewed.

**H12. B's checker fails on Windows as checked out.** [Verified] Owners: B + A.
Git `core.autocrlf=true` converts the CSVs to CRLF, giving 6 errors. The fix is on unmerged `feat/knowledge-contracts`; there is no `.gitattributes`.

### Medium

| ID | Issue | Owner |
|---|---|---|
| M1 | API allows 1-3 photos; the engine takes one `CnnOutput`. No rule for combining them. | A + C |
| M2 | `Diagnosis.confirmed = false` ("best guess") is never produced by the engine. | A + C |
| M3 | `EscalationStep.reason` mapping to `esc.reason.*` is not written down. `FollowupResponse` has no `action` code, so D cannot reliably decide to open the escalation screen. | A + D |
| M4 | `kvk_contact.name` is raw text, while D's `esc.kvk_contact` expects `kvk_name: text_key`. The KVK phone is a placeholder and the data source undecided. `esc.case_ref` types `case_id` as `int`; it is a UUID. | A + D |
| M5 | The API requires `lat`/`lon`; no screen text or key covers location. D has `name` and `panchayat` labels that the API and DB do not store. | A + D |
| M6 | The 422 example reports field `area_ha`; B's `image_hint` is a relative file name while A expects a URI. | A + B + D |
| M7 | No contract rejects a future sowing date (D has the error key; A's schemas allow it). | A + C |
| M8 | `dx.*` names exist for only `blast`, `brown_spot`, `normal`; 7 classes are missing (due with Day 1-4 data). | B |
| M9 | `MESSAGE_KEYS.md` ends inside an unclosed code block at the first example; naming, param types and merge rules are missing. | D |
| M10 | `check_keys.py` exits 0 when referenced keys are missing, validates only `message_keys.yaml`, and treats file names such as `plan.schema.json` as keys. | D |
| M11 | B5 (task division) requires every disease to have at least one treatment; GAPS.md shows POP gives none for some. The rule or the data scope must change. | B + A |
| M12 | The `P_train` term in the initial posterior is unconfirmed and differs from the architecture diagram. | C + A + B |
| M13 | No authentication; phone numbers are personal data and any case UUID gives access. Marked OPEN; decide before a pilot. | A |
| M14 | Wrong paths: `training/class_names.json` (`schema.sql`, `sheets_format.md`, `DECISIONS.md`) should be `disease_classifier_v1/class_names.json`. `sheets_format.md` §8 points to `training/disease_classifier_v1/confusion_matrix.png`; the file is `disease_classifier_v1/confusion_matrix.png`. | A + B |

### Low

| ID | Issue | Owner |
|---|---|---|
| L1 | `sheets_format.md` lists 5 allowed source ids; `check_samples.py` accepts 8. | B |
| L2 | `SCREENS.md` has backslash-escaped Markdown and exists twice (root and `docs/contracts/`). | D |
| L3 | `unit.per_cent` ("per cent") is described as the Kerala land unit "cent"; the English text is misleading. | D |
| L4 | Engine tests use their own toy option id `diamond`. They pass, so the rename B requests is for consistency only. | C |
| L5 | Engine signatures differ from those in the task division; the newer ones are better, so update the task division. | C |
| L6 | `rate_unit` is free text in the DB; B and the plan schema use a fixed set of four. | A |
| L7 | `docker-compose` is "decided" but not yet in the repository (expected in A1). | A |

---

## 5. Cross-member compatibility summary

| Interface | Status | Issues |
|---|---|---|
| Disease ids vs `class_names.json` | **Consistent** in all CSVs, plan enum, engine and sample keys | wrong path only (M14) |
| B data → A database | **Broken** | C1, H11 |
| B data → C engine | Partly: level words and ids fit; coverage rule does not | H1, H2, H4 |
| Likelihood conversion | **Consistent but unacknowledged**: `ENGINE.md` §9 and `DECISIONS.md` #7 both say B's seed script normalises, with the same weights. B's C1 question can be closed. | close it |
| C engine → A backend | Mostly fits (state, errors) | C5, H3, H5, M1, M2 |
| A API → D client | Shapes usable for questions; plan, retake and follow-up not | C2, C3, C5, H6, H7, M3-M5 |
| B plan → D renderer | **Broken** until keys are merged and nested params resolve | C6, H8, H9 |
| Architecture / MVP plan | Follows it, except | H5, H6, M12 |

---

## 6. Corrections by member

### A (Backend)
1. With B, align the knowledge tables with the CSVs: nullability of `name_ml`, `plant_part`, `pop_ref`, `organic`; add or reject `application`, `rate_per_ha_max`, `water_l_per_ha`, evidence columns; agree column names (C1).
2. Replace the placeholder `Plan` with a wrapper around `plan.schema.json` (C2).
3. Define the retake call and when cases close (C3); add the follow-up/supersede flow (H6).
4. Add inputs for preference, days to harvest and severity (C4).
5. Type the follow-up `answers` to match `FollowupInput`; document the status case mapping (C5).
6. Decide behaviour for missing sowing date/season (H3) and for the symptom path (H5).
7. Update example keys and option ids; mark or remove the example agronomy values (H7).
8. Add `.gitattributes` for LF (H12); fix M1-M7, M13, M14, L6.

### B (Knowledge)
1. Agree the schema changes with A (C1); answer or close the questions this report settles.
2. Change `qty` in `plan.step.spray_no_water` so fractions are not lost (C6, with D).
3. Settle likelihood coverage with C (H1).
4. Extend the plan schema for soil/biological applications, or state they are excluded (H10).
5. State how unreviewed rows are treated (H11); resolve the treatment-per-disease rule (M11).
6. Merge `feat/knowledge-contracts` and `feat/knowledge-b3-empty-csvs` (H12); update `sheets_format.md` (M14, L1).

### C (Engine)
1. Decide "Not sure" handling (H2) and the missing-row rule with B (H1).
2. Allow unknown sowing date/season, or require it of A (H3).
3. Agree the follow-up input with A (C5) and the multi-photo rule (M1).
4. Confirm the `P_train` term (M12) and the context-prior data shape with B (H4).

### D (Client and language)
1. Remove the five duplicate placeholders; define one merged catalogue that the client loads (H8).
2. Resolve `unit_key`, `disease_key`, `text_key` params in the renderer (H9).
3. Add keys for preference, days to harvest, location and the follow-up prompt; accept or reject `plan.step.spray_no_water` (C4, H6, M5).
4. Merge `feat/D-mock-client`.
5. Finish `MESSAGE_KEYS.md`, clean `SCREENS.md`, fix `check_keys.py` and `esc.case_ref` (M4, M9, M10, L2, L3).

---

## 7. Open decisions and suggested order

Suggestions only. [Decision]

1. **A + B:** knowledge-table columns and nullability (C1).
2. **A + B + D:** single plan shape and plan inputs (C2, C4, C6).
3. **A + D:** case lifecycle: retake, close, supersede, symptom path (C3, H5, H6).
4. **B + C:** likelihood coverage, "Not sure", context prior (H1, H2, H4).
5. **A + C:** follow-up fields, optional context (C5, H3).
6. **All:** merge the three branches, then agree and tag the contracts (G0).

**Exit criteria for "ready":** B's CSVs load into A's schema without edits; B's sample plan validates against the API's plan response; every API example key exists in one merged catalogue; follow-up field names match across API, engine and UI; `check_samples.py` and `check_keys.py` pass on a fresh Windows clone.
