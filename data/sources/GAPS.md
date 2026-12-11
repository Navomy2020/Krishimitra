# GAPS.md — Gaps, conflicts and review flags (DRAFT, Member B)

Created 2026-12-04, updated after the original PDFs were supplied. Open items; nothing here has been resolved.
Labels: SOURCE MISSING, PAGE UNREADABLE, NOT FOUND, NOT VERIFIED, EXPERT REVIEW REQUIRED, SCHEMA CONFIRMATION REQUIRED.

## A. Missing or unreadable sources
| # | Gap | Label | Effect |
|---|---|---|---|
| A1 | KAU POP 2024 edition not obtained; only the 2016 edition (15th ed.) is available. | SOURCE MISSING | All doses and products are from 2016 and may be outdated. Every treatment row needs this caveat until the 2024 book is checked. |
| A2 | Malayalam POP (2017): the text layer is garbled (legacy fonts). Pages render visually. | PAGE UNREADABLE (as text) | No Malayalam text can be extracted automatically; terms would have to be read from page images. |
| A3 | RESOLVED: the original English PDF was supplied. Printed page = PDF page minus 8, so page citations are exact for this edition. | RESOLVED | Cite printed pages. A human should still spot-check a few against the physical book. |
| A4 | IIRR Rice Clinic / riceportal.in / ricexpert.in not opened (redirect loop in my tool); no PDFs saved. | SOURCE MISSING | No IIRR facts. |
| A5 | IRRI rice-diseases chapters are Google Drive PDFs, not downloaded into `sources/`. IRRI Knowledge Bank not opened. | SOURCE MISSING | No IRRI facts can be cited yet. |
| A6 | NRRI Technology Brief No. 6 only read through a web fetch; the second NRRI record not opened. | NOT VERIFIED | No CRRI facts can be cited yet. |
| A7 | APS Compendium (paid book) not available. | SOURCE MISSING | Symptom differentials only; check college library. |

## B. POP (2016) coverage gaps found while reading the rice chapter
| # | Gap | Label |
|---|---|---|
| B1 | No symptom or management text for bacterial_panicle_blight in the rice chapter. | NOT FOUND |
| B2 | No symptom or management text for downy_mildew. | NOT FOUND |
| B3 | Tungro: no symptom or management text (only variety reaction, ETL, and leaf hopper vector advice). | NOT FOUND |
| B4 | Hispa: symptoms present, but no management or dose; not listed in Table 10. | NOT FOUND |
| B5 | Bacterial leaf streak: only a one-line symptom description. | NOT VERIFIED (thin) |
| B6 | Favourable weather/conditions for blast and brown spot are not stated in the disease text. | NOT FOUND |
| B7 | No pre-harvest interval (PHI) for any fungicide or antibiotic in Table 11. The only waiting periods found are for the insecticides quinalphos (7 days) and malathion (3 days) in the notes after Table 10. | NOT FOUND. Leave `phi_days` empty; the generator must not drop or invent these. |
| B8 | No repeat-spray interval (`repeat_days`) for any disease in Table 11. | NOT FOUND |
| B9 | No crop-stage limits (`stage_min_das` / `stage_max_das`) for fungicide use, except ETL stage groups in Table 8 and "at panicle emergence" / "before heading" wording for some diseases. | NOT FOUND |
| B10 | Water volume: POP gives 500 L (high volume) / 200 L (low volume) for fungicide spraying under the sheath blight notes, and 200/300/500 L per ha at 10/25/45 DAT for insecticide high-volume spraying. Not per product. | EXPERT REVIEW REQUIRED |
| B11 | Growth-stage table (seedling, tillering, panicle initiation, flowering, maturity by variety duration) is NOT a single table in POP. What exists: variety durations (Table 3), seedling age, fertilizer stages (Table 6), "panicle initiation about thirty days before flowering". | NOT FOUND (as a table) |
| B12 | No disease-by-season or disease-by-stage association table. Only ETL stage groups (Table 8) and variety susceptibility remarks (Table 3). | NOT FOUND |
| B13 | Table 11 (p.35) checked against the page image. Row 9 (Trifloxystrobin 25% + Tebuconazole 50%, 200 g/ha) really lists both brown spot and glume discolouration, and blast and sheath blight. The antibiotic doses are printed as "150 g-1 300 l-1 ha-1" (Streptocycline) and "1000 ml-1 500 l-1 ha-1" (Validamycin): the unit layout is ambiguous. | EXPERT REVIEW REQUIRED for the antibiotic dose units. Do not enter those two doses until clarified. |

## C. Product registration or restriction flags (Member B to check personally)
All products named in POP Table 10 and Table 11 are unchecked against CIB&RC and the Kerala Agriculture Department. Specific flags for Member B review: none decided by us. Examples that need checking before any treatment row is used: streptocycline (antibiotic), aureofungin, iprobenphos, carbendazim, mancozeb, quinalphos, thiophanate. This is a list of items to check, not a statement that any is restricted. NOT VERIFIED.

## D. Conflicts between sources
None recorded yet (only one source has been read).

## E. Questions for agricultural expert review
1. Does the 2024 POP change any blast, brown spot or BLB recommendation compared with 2016?
2. Where POP gives no PHI or repeat interval, what should the plan generator do (omit the field, warn, or ask for the label)?
3. Which stage cut-offs (seedling, vegetative, reproductive, ripening) should be used for varieties of different duration?
4. The likelihood levels (always / often / sometimes / rarely) for all draft questions.

## F. Schema and contract items
| # | Item | Label |
|---|---|---|
| F1 | Navya's schema.sql not available. | SCHEMA CONFIRMATION REQUIRED |
| F2 | The Day 0 contract files (sheets_format.md and others) were not in the supplied repository. | NOT FOUND |
| F3 | `KAU-POP-ML` as an extra source_id is a proposal. | NEEDS TEAM CONFIRMATION |
| F4 | ENGINE.md section 9 says B's seed script normalises likelihoods; the Day 0 brief said Navomy's script does. | NEEDS TEAM CONFIRMATION |

## G. Added during the Day-0 sample CSVs (2026-12-04)
| # | Gap | Label |
|---|---|---|
| G1 | brown_spot prevention: the POP p.36 preventive P. fluorescens programme names brown spot, so a seed-treatment row (`pv_brown_spot_01`) was added in B2. No other brown_spot preventive or cultural measure was found. | RESOLVED IN PART |
| G2 | Seed-treatment rates (Carbendazim, P. fluorescens, per kg of seed) are in POP but there is no column for them. Not entered. The proposed `application` column does allow the soil rate (P. fluorescens 2.5 kg/ha) to be stored. | SCHEMA CONFIRMATION REQUIRED |
| G3 | Rate ranges (Hexaconazole 800-1000 ml/ha, POP p.35) are stored using the proposed `rate_per_ha_max` column. If the team rejects the column, the row must be removed. | SCHEMA CONFIRMATION REQUIRED |
| G4 | POP does not say whether P. fluorescens is "organic". `organic` left empty in `tr_blast_03`. | EXPERT REVIEW REQUIRED |
| G5 | Propineb 50 WP appears twice in POP Table 11 (rows A4 and A6, p.35). Only one sample row entered. | EXPERT REVIEW REQUIRED |
| G6 | Likelihood levels in `likelihoods.csv` (16 rows) are Member B's reading of POP wording. Question `q_spot_centre` is a weak discriminator, since both diseases can show a grey centre. | EXPERT REVIEW REQUIRED |
| G7 | No PHI, repeat interval or crop-stage limit in POP for any sample fungicide, so those cells are empty. Registration status of all five sample products NOT VERIFIED. | NOT FOUND / NOT VERIFIED |
| G8 | Option `spindle` replaces Navomy's placeholder `diamond`. | NEEDS TEAM CONFIRMATION |

## G (continued). Added during B2 data entry (2026-12-08)
| # | Gap | Label |
|---|---|---|
| G9 | blast, brown_spot: POP doses conflict. Tebuconazole 250 EC is 750 ml/ha on p.35 and 300 ml/ha on p.364; Trifloxystrobin 25% + Tebuconazole 50% is 200 g/ha on p.35 and 250 g/ha on p.364. Doses not entered. | EXPERT REVIEW REQUIRED |
| G10 | brown_spot: Hexaconazole 5 EC (800-1000 ml on p.35, 500-1000 ml on p.363) and Mancozeb 75 WP (2 kg on p.35, 1500-2000 on p.362) differ. Table 11 (p.35) used, as it is rice-specific. | EXPERT REVIEW REQUIRED |
| G11 | blast: Carbendazim 50 WP spray lists blast on p.363, but Table 11 (p.35) does not. Not entered. | EXPERT REVIEW REQUIRED |
| G12 | bacterial_leaf_blight: Streptocycline has an unclear unit on p.35, 100-150 ppm on p.364 and 250 ppm on p.393. Not entered; adds to B13. | EXPERT REVIEW REQUIRED |
| G13 | bacterial_leaf_blight: copper hydroxide (2 g/l, ad hoc) and Streptocycline 250 ppm come only from the SRI annexure on p.393 (headed "Rice and Pulses"; BLB is item 2, after SRI). Table 11 does not list copper hydroxide for BLB, and prints a different Streptocycline dose (G12). Neither entered. | EXPERT REVIEW REQUIRED |
| G14 | bacterial_leaf_blight: P. fluorescens spray is 10 g/l on p.36 but 2% mixed with 2% cowdung extract in the p.393 annexure ("in organic management"). P.36 used; `organic` left empty for cowdung extract and P. fluorescens. | EXPERT REVIEW REQUIRED |
| G15 | bacterial_leaf_blight: bleaching powder 5 kg/ha in irrigation water (p.34). `application` has no irrigation-water value, so the dose is not stored. | SCHEMA CONFIRMATION REQUIRED |
| G16 | All: p.334 says not to use chemicals along with biocontrol agents. No column for this; the plan generator must not combine them. | SCHEMA CONFIRMATION REQUIRED |
| G17 | All: the Appendix 10 column header (p.358) assumes 500 l water per ha. Not per product, so `water_l_per_ha` left empty. Adds to B10. | EXPERT REVIEW REQUIRED |
