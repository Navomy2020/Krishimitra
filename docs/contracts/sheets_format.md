# sheets_format.md — Member B knowledge CSV contract

Status: **DRAFT for the Day-0 Contracts Meeting (Member B).**
Not frozen. Nothing in this file is expert-reviewed.
Scope of the samples: **blast** and **brown_spot** only. Full data entry for all 10 classes is Days 2-4.

Legend for labels used below:
- **PROPOSAL** = my design choice, not yet agreed.
- **OPEN** = a question for a named teammate.
- **SCHEMA CONFIRMATION REQUIRED** = the mapping to Member A's `schema.sql` is not yet confirmed. Column names now follow `schema.sql`; the file `questions.csv` loads into table `symptom_questions`. `separates` is converted to an array and `p` is computed from `level` by the seed script. `evidence_note`, `notes` and the question `evidence_ref` stay in the CSV only.

---

## 1. File conventions

| Item | Rule |
|---|---|
| Location of samples | `docs/contracts/samples/` |
| Files | `diseases.csv`, `questions.csv`, `question_options.csv`, `likelihoods.csv`, `treatments.csv`, `preventive_measures.csv` |
| Encoding | UTF-8, no BOM |
| Delimiter | comma |
| Header row | required, exactly the column names and order in this file |
| Line endings | LF |
| Quoting | double quotes only when a value contains a comma, quote or newline |
| Empty value | empty cell. Never `0`, `N/A`, `null` or a space. |
| Booleans | `true` or `false` (lower case) |
| Lists in one cell | joined with `;` (no spaces) |
| Numbers | plain decimal, dot as separator, no units inside the cell |
| Farmer-facing text | never written in a CSV. Only message keys (`text_key`, `label_key`). English text is in the message-key YAML. |

## 2. Citation format

`<source_id> p.<page>`  (example: `KAU-POP p.35`)

- Several references: `KAU-POP p.32;KAU-POP p.35`
- Page range: `KAU-POP p.32-33`
- Pages are the **printed** page numbers of the book. For KAU-POP 2016 (15th ed.) the printed page = PDF page minus 8. The edition is recorded in `data/sources/SOURCES.md`.
- Allowed source_ids: `KAU-POP`, `IIRR`, `IRRI`, `COMPENDIUM`, `CRRI`. (`KAU-POP-ML` is a PROPOSAL for the Malayalam edition and is not used for facts.)
- A factual row with no citation is not allowed as verified sample data.
- Doses, rates, intervals and PHI must cite `KAU-POP` only.

## 3. ID conventions (PROPOSAL)

| ID | Pattern | Example |
|---|---|---|
| Disease id | exactly the strings in `training/class_names.json` (disease_classifier_v1) | `blast`, `brown_spot` |
| Question id | `q_<topic>`, lower case, digits and underscores | `q_lesion_shape` (matches the IDs used in `docs/contracts/test_engine_contract.py`) |
| Option id | short lower-case name, unique inside its question | `diamond` |
| Message key (question text) | `q.<topic>` | `q.lesion_shape` |
| Message key (option label) | `opt.<topic>.<option>` | `opt.lesion_shape.diamond` |
| Message key (preventive text) | `plan.prev.<disease>.<n>` | OPEN: naming to be agreed with Member D |
| Treatment id | `tr_<disease>_<nn>` | `tr_blast_01` |
| Preventive id | `pv_<disease>_<nn>` | `pv_blast_01` |

Message keys must also satisfy Member D's rules (`docs/contracts/message_keys.yaml` and `check_keys.py`): lower case, dot-separated, every key declared with `owner`, `en`, `ml`, `ml_status` and `params`.

---

## 4. Column definitions

For every table: "Maps to" is **SCHEMA CONFIRMATION REQUIRED** until Member A confirms each mapping.

### 4.1 `diseases.csv`

| Column | Meaning | Type | Required | Allowed values / rule | Citation | Maps to |
|---|---|---|---|---|---|---|
| `id` | Disease class id | text | yes | must equal one of the 10 strings in `class_names.json`; unique | n/a | SCHEMA CONFIRMATION REQUIRED |
| `name_en` | English display name | text | yes | non-empty | n/a | SCHEMA CONFIRMATION REQUIRED |
| `name_ml` | Malayalam display name | text | no | left empty in Day 0 (Member D merges) | n/a | SCHEMA CONFIRMATION REQUIRED |
| `pathogen` | Causal agent (fungus, bacterium, virus or insect pest) | text | yes, except `normal` (empty) | as stated by the source | covered by `pop_ref` | SCHEMA CONFIRMATION REQUIRED |
| `plant_part` | Main plant part affected | text | yes, except `normal` (OPEN: `normal` has no allowed value) | `leaf`, `stem`, `panicle`, `hill` | covered by `pop_ref` | SCHEMA CONFIRMATION REQUIRED |
| `pop_ref` | Where POP describes the disease | citation | yes when POP covers it | citation format | required | SCHEMA CONFIRMATION REQUIRED |

Validation: `id` values must all exist in `class_names.json`; if POP does not cover a disease, `pop_ref` stays empty and a GAPS.md entry must exist.

### 4.2 `questions.csv`

| Column | Meaning | Type | Required | Allowed values / rule | Citation | Maps to |
|---|---|---|---|---|---|---|
| `id` | Question id | text | yes | `q_` pattern, unique | n/a | SCHEMA CONFIRMATION REQUIRED |
| `text_key` | Message key of the question wording | text | yes | must exist in the message-key catalogue | n/a | SCHEMA CONFIRMATION REQUIRED |
| `image_hint_url` | Picture to show with the question | text (URL) | no | a URL, or empty. OPEN: hosting to be agreed with Member D | n/a | SCHEMA CONFIRMATION REQUIRED |
| `separates` | Disease ids the question helps tell apart | text list | yes | ids joined by `;`, each must exist in `diseases.csv`, at least two | n/a | SCHEMA CONFIRMATION REQUIRED (Member A may prefer a join table) |
| `evidence_ref` | Source for the symptom difference | citation | yes | citation format | required | SCHEMA CONFIRMATION REQUIRED |

### 4.3 `question_options.csv`

| Column | Meaning | Type | Required | Allowed values / rule | Maps to |
|---|---|---|---|---|---|
| `question_id` | The question the option belongs to | text | yes | must exist in `questions.csv` | SCHEMA CONFIRMATION REQUIRED |
| `option_id` | Option id | text | yes | unique within `question_id` | SCHEMA CONFIRMATION REQUIRED |
| `label_key` | Message key of the option label | text | yes | must exist in the message-key catalogue | SCHEMA CONFIRMATION REQUIRED |
| `image_hint_url` | Picture for the option | text (URL) | no | a URL, or empty; same open point as above | SCHEMA CONFIRMATION REQUIRED |

Primary key: (`question_id`, `option_id`). Each question needs at least two options. The "not sure" button is a Member D common key (`common.not_sure`). OPEN: whether it needs a likelihood row (see section 6).

### 4.4 `likelihoods.csv`

| Column | Meaning | Type | Required | Allowed values / rule | Maps to |
|---|---|---|---|---|---|
| `disease_id` | Disease | text | yes | exists in `diseases.csv` | SCHEMA CONFIRMATION REQUIRED |
| `question_id` | Question | text | yes | exists in `questions.csv` | SCHEMA CONFIRMATION REQUIRED |
| `option_id` | Option | text | yes | exists for that question | SCHEMA CONFIRMATION REQUIRED |
| `level` | How often this answer is expected for this disease | text | yes | `always`, `often`, `sometimes`, `rarely` (exact strings) | SCHEMA CONFIRMATION REQUIRED |
| `pop_ref` | Source page the level is based on | citation | yes | citation format | SCHEMA CONFIRMATION REQUIRED |
| `evidence_note` | Short paraphrase of the justification, with page reference | text | yes | short, paraphrased, no copied paragraphs (proposed maximum 200 characters), internal only, not shown to farmers | SCHEMA CONFIRMATION REQUIRED |
| `reviewed_by` | Expert who signed off | text | no | empty until an agricultural expert reviews | SCHEMA CONFIRMATION REQUIRED |

Primary key: (`disease_id`, `question_id`, `option_id`). Exactly one row per combination. Coverage must be complete: every disease in the scope x every option of every question. When POP does not describe a symptom for a disease, the level is `rarely` (not zero) and `evidence_note` says "not described" with the page of the section checked.

### 4.5 `treatments.csv`

| Column | Meaning | Type / unit | Required | Allowed values / rule | Maps to |
|---|---|---|---|---|---|
| `id` | Treatment id | text | yes | `tr_` pattern, unique | SCHEMA CONFIRMATION REQUIRED |
| `disease_id` | Disease | text | yes | exists in `diseases.csv`; never `normal` | SCHEMA CONFIRMATION REQUIRED |
| `type` | Kind of treatment | text | yes | `chemical`, `biological`, `cultural` | SCHEMA CONFIRMATION REQUIRED |
| `application` | **PROPOSED NEW COLUMN.** How the treatment is applied | text | yes for chemical and biological | `spray`, `soil`, `seed` (seed rates are not yet representable, see below) | SCHEMA CONFIRMATION REQUIRED |
| `product` | Product name exactly as POP writes it | text | for chemical and biological | never translated | SCHEMA CONFIRMATION REQUIRED |
| `rate_per_l` | Amount per litre of spray fluid | number; unit in `rate_unit` | no | >= 0 | SCHEMA CONFIRMATION REQUIRED |
| `rate_per_ha` | Amount per hectare. When POP gives a range, this is the lower value. | number; unit in `rate_unit` | no | >= 0 | SCHEMA CONFIRMATION REQUIRED |
| `rate_per_ha_max` | **PROPOSED NEW COLUMN.** Upper value of a POP dose range, per hectare. Empty when POP gives a single dose. | number; unit in `rate_unit` | no | requires `rate_per_ha`; must be >= `rate_per_ha` | SCHEMA CONFIRMATION REQUIRED |
| `rate_unit` | Unit of the rate | text | yes if any rate is given | `g`, `ml`, `kg`, `litre` (PROPOSAL, mirrors D's `unit.*` keys) | SCHEMA CONFIRMATION REQUIRED |
| `water_l_per_ha` | Spray fluid volume per hectare | number, litres | no | > 0 | SCHEMA CONFIRMATION REQUIRED |
| `repeat_days` | Days between repeat applications | integer, days | no | > 0; empty if POP gives none | SCHEMA CONFIRMATION REQUIRED |
| `phi_days` | Pre-harvest interval | integer, days | no | >= 0; empty if POP gives none | SCHEMA CONFIRMATION REQUIRED |
| `stage_min` | Earliest crop age for use | integer, days after sowing | no | >= 0 | SCHEMA CONFIRMATION REQUIRED |
| `stage_max` | Latest crop age for use | integer, days after sowing | no | >= `stage_min` if both given | SCHEMA CONFIRMATION REQUIRED |
| `organic` | Whether the option is organic | boolean | when supplied | `true` or `false` | SCHEMA CONFIRMATION REQUIRED |
| `pop_ref` | Citation for the row | citation | yes | must start with `KAU-POP` whenever any dose, rate, interval or PHI is present | SCHEMA CONFIRMATION REQUIRED |
| `reviewed_by` | Expert who signed off | text | no | empty until reviewed | SCHEMA CONFIRMATION REQUIRED |
| `notes` | Internal note | text | no | not shown to farmers; may record the doubt or the gap | SCHEMA CONFIRMATION REQUIRED |

Rules: product, dose, rate, interval and PHI come only from KAU-POP. A missing value stays empty and the gap is recorded in `data/sources/GAPS.md`. Product registration or restriction status is checked by Member B personally and is never decided in this file.

**Additions to the Day-0 column list (now in `schema.sql`).** The Day-0 brief lists 16 treatment columns. Member B proposes two more, `application` and `rate_per_ha_max`, so that POP's soil-application rates and dose ranges can be stored without picking a value or hiding the method. `schema.sql` has both, and also `water_l_per_ha`.

**Still not representable (OPEN, Navya and Navomy):** seed-treatment rates are per kg of seed (for example 10 g per kg), and there is no column for them. They are not entered.

### 4.6 `preventive_measures.csv`

| Column | Meaning | Type | Required | Allowed values / rule | Maps to |
|---|---|---|---|---|---|
| `id` | Preventive-measure id | text | yes | `pv_` pattern, unique | SCHEMA CONFIRMATION REQUIRED |
| `disease_id` | Disease | text | yes | exists in `diseases.csv` | SCHEMA CONFIRMATION REQUIRED |
| `text_key` | Message key of the instruction | text | yes | must exist in the message-key catalogue | SCHEMA CONFIRMATION REQUIRED |
| `pop_ref` | Source page | citation | yes | citation format | SCHEMA CONFIRMATION REQUIRED |

---

## 5. Likelihood-level definitions

No book directly supplies calibrated values for P(answer | disease). We derive a qualitative **level** from how the source describes a symptom. An agricultural expert must review every level.

| Level | Meaning |
|---|---|
| `always` | Characteristic, diagnostic or typical |
| `often` | Usually, commonly or listed among the main symptoms |
| `sometimes` | May occur, occasionally seen, or tied to certain stages or conditions |
| `rarely` | Not described for this disease, or described as absent. This is the floor: no option may have zero likelihood. |

## 6. OPEN CONTRACT QUESTION for Member C (Navomy): conversion and normalisation

Proposal from Member B (**not agreed, not implemented**):
- The CSV stores only the level word.
- A seed script converts levels to numbers: always = 0.9, often = 0.6, sometimes = 0.3, rarely = 0.05.
- These numbers do not add up to 1 across the options of a question, so values are normalised per (`disease_id`, `question_id`).

Questions for Navomy:
1. Does she accept qualitative levels in the CSV?
2. Are the 0.9 / 0.6 / 0.3 / 0.05 values acceptable?
3. Is normalisation per (`disease_id`, `question_id`) what the engine expects?
4. `docs/contracts/ENGINE.md` section 9 says the knowledge seed script does the normalisation, while the Member B Day-0 brief assumed the engine side does it. Who does it?
5. How should missing or incomplete likelihood data be handled (ENGINE.md currently says a missing row means uniform)?
6. Does the engine need extra likelihood fields? How will it use `evidence_note`?
7. Does the Day-0 "not sure" escape option need a likelihood row?
8. What ID format does she expect for questions and options (she uses `q_lesion_shape` in tests)?

## 7. Validation rules for `check_samples.py` (B5)

1. CSV headers match the columns above, in order.
2. Required columns are present and non-empty.
3. Allowed values are respected (`plant_part`, `type`, `application`, `level`, `organic`, `rate_unit`). `rate_per_ha_max`, when present, requires `rate_per_ha` and must not be smaller than it.
4. IDs follow the patterns and are unique; foreign keys exist.
5. Disease ids match `class_names.json`.
6. Every factual row has a citation in the correct format.
7. Likelihood coverage is complete for every disease x question x option in scope, with exactly one level each.
8. `reviewed_by` is empty unless an expert has reviewed (no names in Day 0).
9. No dose or rate without a `KAU-POP` reference.
10. Every missing POP value has a GAPS.md entry.
11. `plan_sample_blast.json` validates against `plan.schema.json`.
12. No free text in farmer-facing fields: only message keys.

OPEN: `check_keys.py` needs PyYAML, but the Day-0 brief limits `check_samples.py` to the standard library and `jsonschema`. Proposal: `check_samples.py` checks that keys exist in `message_keys.yaml` with a simple text scan, and the YAML itself is checked by `check_keys.py`.

## 8. CNN confusion pairs for Day 4 question priority

Source: `training/disease_classifier_v1/confusion_matrix.png`. **Read from the image by eye. There is no raw matrix file, so these counts are NOT VERIFIED.** The matrix covers the 1514 test images.

| Rank | True class | Predicted as | Count |
|---|---|---|---|
| 1 | `tungro` | `blast` | 7 |
| 2 | `downy_mildew` | `brown_spot` | 6 |
| 3 | `normal` | `tungro` | 3 |
| 4 | `blast` | `bacterial_leaf_blight` | 2 |
| 4 | `blast` | `normal` | 2 |
| 4 | `downy_mildew` | `blast` | 2 |
| 4 | `normal` | `hispa` | 2 |
| 4 | `normal` | `bacterial_panicle_blight` | 2 |

Marked for Day 4 / B3 question prioritisation. Note: POP 2016 has no symptom text for `tungro` or `downy_mildew` (see GAPS.md), so questions for the top two pairs will need other sources or expert input.

## 9. How Member B handled the open format points (PROPOSALS, see OPEN_QUESTIONS.md)

| # | Open point | What the Day-0 samples do | To confirm with |
|---|---|---|---|
| 1 | No "how applied" column, so a soil application looks like a spray | **Proposed new column `application`** (`spray`, `soil`, `seed`), added in `treatments.csv`. Seed-treatment rates (per kg of seed) are still not entered; a `rate_per_kg_seed` column would be needed. | Navya, Navomy |
| 2 | `normal` has no `plant_part` value | Only `normal` may leave `plant_part`, `pathogen` and `pop_ref` empty. No treatment rows exist for it. | Navya, Navomy |
| 3 | `check_keys.py` needs PyYAML, `check_samples.py` may use only the standard library and `jsonschema` | `check_samples.py` will check that each key exists in `message_keys.yaml` with a plain text scan. `check_keys.py` stays the validator for the YAML itself. | Member D, Navya |
| 4 | POP gives some rates as ranges (for example Hexaconazole 800-1000 ml/ha) | **Proposed new column `rate_per_ha_max`.** The lower value goes in `rate_per_ha`, the upper in `rate_per_ha_max`. Both values are POP's own. | Navya, Navomy |
| 5 | A POP product has no stated `organic` status | `organic` stays empty, never guessed. | Expert review |
| 6 | One-value `plant_part` for diseases that affect several parts | Samples use the main part (`leaf`). | Navya, Navomy |
| 7 | Question option naming differs from Navomy's test placeholders (`spindle` instead of `diamond`) | Samples use `spindle` because POP says "spindle shaped". Her test would need `diamond` renamed. | Navomy |
