# Open contract questions from Member B (Knowledge / Agronomy Data)

Status: DRAFT. Written for asynchronous review. There is no meeting.

## How to use this file

- Each item has a **Default**: what Member B builds on until someone says otherwise.
- To change a default, reply on the pull request (or message Sulfa) with the item number and the change. Nothing here is agreed until it is replied to or merged without objection.
- Nothing in this file changes your own module. It only asks how Member B's data should look so your code can read it.
- Files referred to: `sheets_format.md`, `plan.schema.json`, `plan_sample_blast.json`, `message_keys_b.yaml`, `samples/*.csv`, `check_samples.py`, `../../data/sources/GAPS.md`.
- Run `python check_samples.py` in this folder to see the current state (0 errors expected).

## Member A (Navya): backend and database

You said you would write `schema.sql` from the contract. These are the points the CSV format leaves open.

| # | Question | Default until answered |
|---|---|---|
| A1 | Two **proposed new columns** in `treatments.csv`: `application` (`spray`, `soil`, `seed`) and `rate_per_ha_max` (upper value of a POP dose range). Accept them in the table? | Both kept. If rejected, they are dropped and the samples go back to 16 columns. |
| A2 | POP gives seed-treatment rates per kg of seed (for example 10 g per kg). No column can hold them. Add `rate_per_kg_seed`? | Not entered. Recorded in GAPS.md (G2). |
| A3 | `questions.separates` is a `;`-separated list of disease ids. Keep it as a list or make a join table? | List in the CSV. You may split it on import. |
| A4 | `normal` is one of the 10 classes but has no plant part, pathogen or treatments. May those columns be empty only for `normal`? | Yes. `normal` has no treatment or preventive rows. |
| A5 | `likelihoods.csv` stores a level word (`always`, `often`, `sometimes`, `rarely`), not a number. Store the word, the number, or both in the database? | CSV holds the word. See C1 for who converts it. |
| A6 | `plant_part` holds one value per disease (the main part). Is one value enough for diseases that affect several parts? | One value. |
| A7 | Citations are stored as text like `KAU-POP p.35`. Do you want them split into a source column and a page column? | Single text column, format checked by `check_samples.py`. |
| A8 | Will the API return the plan JSON as in `plan.schema.json` unchanged? | Yes, same structure. |

## Member C (Navomy): diagnosis engine

| # | Question | Default until answered |
|---|---|---|
| C1 | **Who converts and normalises likelihoods?** `ENGINE.md` section 9 says the knowledge seed script does; the Member B brief assumed the engine does. Proposed conversion: always 0.9, often 0.6, sometimes 0.3, rarely 0.05, normalised per (`disease_id`, `question_id`). Are these values and this normalisation what the engine expects? | Member B's CSV carries words only. B writes no conversion code until you decide. |
| C2 | Missing likelihood data: `ENGINE.md` says a missing row means uniform. Member B instead fills every combination (rows are complete). When POP does not describe a symptom for a disease, the level is `rarely`, never zero. Is that acceptable? | Complete rows, `rarely` as the floor. |
| C3 | Does the "not sure" button need likelihood rows? | No rows (Member B's assumption; the engine side is yours to decide). |
| C4 | Option id `spindle` replaces your placeholder `diamond` (POP says "spindle shaped"). Your contract test uses `diamond`. | Samples use `spindle`. Your test needs the rename. |
| C5 | Question and option ids use `q_<topic>` and short option ids (for example `q_lesion_shape`, `spindle`). Matches your tests? | Yes. |
| C6 | In the plan, `field.stage_das` and `field.days_to_harvest` may be `null` when the farmer does not know. Does your engine ever pass null? | Nullable. |
| C7 | `evidence_note` is internal. Does the engine need it, or any extra likelihood field? | Not used by the engine. |
| C8 | Stage cut-offs (20/55/90 in `ENGINE.md`) are placeholders. POP 2016 has no growth-stage table; Member B can only supply the page references (see SOURCES.md and GAPS.md). Do you still want them? | Member B supplies whatever POP states, flagged where it is missing. |
| C9 | **Context prior** (`repo.context_prior`): `ENGINE.md` says Member B supplies it, but no CSV layout exists in any contract, so no `context_prior.csv` has been created. Proposed layout: disease_id, stage, season, level word (the same four levels as likelihoods), evidence_ref. Do you agree with this shape? Member A also needs a table for it. | Uniform prior and no file until the layout is agreed. |

## Member D: client and language

| # | Question | Default until answered |
|---|---|---|
| D1 | **Duplicate keys.** Your placeholders `dx.blast`, `dx.brown_spot`, `q.lesion_shape`, `opt.lesion_shape.oval`, `opt.lesion_shape.streak` are also defined in `message_keys_b.yaml`. Your `check_keys.py` rejects duplicates, so one side must be removed when the files are merged. Your `diamond` placeholder becomes `spindle`. | Member B's file wins; delete your placeholders on merge. |
| D2 | **New key `plan.step.spray_no_water`.** `plan.step.spray` requires `water_l`, but KAU-POP gives no verified water volume for these sprays, and Member B will not invent one. Do you accept a variant without water (params: day, product, qty, unit)? | The sample plan uses the new key; the key is only a proposal until you accept it. |
| D3 | Naming of preventive keys: `plan.prev.<disease>.<item>`. OK? | Yes. |
| D4 | Allowed `unit.*` keys for quantities: `unit.ml`, `unit.g`, `unit.kg`, `unit.litre`. Does your list agree? | These four. |
| D5 | `image_hint` format (a relative image file name, or empty). What do you want? | Empty in all samples. |
| D6 | `check_keys.py` needs PyYAML, but `check_samples.py` may use only the standard library plus `jsonschema`. | `check_samples.py` reads keys with a plain text scan; `check_keys.py` stays the validator for the YAML. |
| D7 | `MESSAGE_KEYS.md` uses Tricyclazole 75% WP in its example. It does not appear in KAU-POP, so Member B will not use it as sample data. Please treat it as an illustration only. | Not used. |

## Plan structure (all three members)

- `plan.schema.json` checks structure only. The generator (B6) must enforce: quantity = `rate_per_ha` x `area_ha`, drop treatments by stage and pre-harvest interval, respect the organic or chemical preference.
- `water_l` and `phi_warning` are `null` in the sample, because KAU-POP gives neither for the fungicides (GAPS.md G7).
- The sample plan is **SAMPLE - NOT FOR FIELD USE**. Registration status of every product is NOT VERIFIED. Member B checks it personally before any real use.

## Known limits of Member B's data (not questions)

- KAU-POP 2024 has not been obtained. All doses are from the **2016** edition and must be checked against 2024 before real use.
- No expert has reviewed any row. `reviewed_by` is empty everywhere.
- Day 0 covers Blast and Brown spot only.
