# SOURCES.md — Source inventory (DRAFT, Member B)

Status: DRAFT for Member B review. Created 2026-12-04, updated after the original PDFs were supplied.
Only sources that were actually supplied or actually opened are listed as "Present".
Nothing here is expert-reviewed.

## 1. Sources actually present (files supplied)

| source_id | Full title | Publisher | Edition / year (as stated in the file) | File name | URL / location | What we may use it for |
|---|---|---|---|---|---|---|
| KAU-POP | Package of Practices Recommendations: Crops 2016 (English) | Directorate of Extension, Kerala Agricultural University, Thrissur 680 651 | 15th edition, 2016. Reprinted 2017 and Jan 2018 (imprint code KAUP 262/1000/01/2019). Citation line in the book says 392 pages. | `pop2016.pdf` (in `New folder.zip`; also supplied earlier as `.txt`) | Supplied by Member B. Source link given by Member B: https://extension.kau.in/documents ("Package of Practices (Crops) 2016") | Primary Kerala authority: products, doses, timing, cultural/organic measures, variety and season tables. **2016 edition only. The 2024 edition (the intended primary source) has NOT been obtained.** |
| KAU-POP-ML | Vila paripalana shupharshakal 2017 (Malayalam POP). The file is named `pop_ml_2016.pdf`; the book itself says 2017. | Kerala Agricultural University | 2nd edition, 2017 (1st edition 2008) | `pop_ml_2016.pdf` (in `New folder.zip`) | Supplied by Member B | **Text layer unusable.** The pages carry Malayalam in legacy fonts (ML-Thunchan, ML-Indulekha), so text extraction is garbled. The pages can still be read visually as page images. Use only for checking Malayalam terms. |

**File facts checked on 2026-12-04**

| File | PDF pages | Text-readable? | Notes |
|---|---|---|---|
| `pop2016.pdf` | 401 | **Yes.** Text layer is clean English, so it is not a scanned book. | Printed page number = PDF page minus 8 (checked: PDF p.9 = printed p.1, PDF p.49 = printed p.41, Maize starts PDF p.50 = printed p.42, matching the Contents). Rice chapter = printed pp.1-41 = PDF pp.9-49. Document metadata has no title or edition; the PDF was processed with PDFsam (2020). |
| `pop_ml_2016.pdf` | 366 | **No** (garbled text, see above) | Printed-to-PDF page offset not checked. |

Proposed (needs team confirmation): `KAU-POP-ML` is a new source_id. The contract table lists only `KAU-POP`.

## 2. Web resources opened on 2026-12-04 (metadata only, no content copied)

These are websites, not files in `sources/`. Per the project rule they are not facts-for-verified-rows until saved
as dated PDFs in `sources/` and page-cited. Status shows what could actually be opened.

| source_id | Title | Publisher | Edition / year | URL | Access date | Status | Intended use |
|---|---|---|---|---|---|---|---|
| IRRI | Rice Diseases Online Resource, "Rice diseases: Biology and selected management practices" | International Rice Research Institute (IRRI), Los Banos; editors Mew, Hibino, Savary, Vera Cruz, Opulencia, Hettel | 2018 (copyright 2018 IRRI). No edition number stated. | https://rice-diseases.irri.org/ and /contents | 2026-12-04 | Page opened. The chapters are Google Drive PDF links (Part II: fungal, bacterial, virus chapters). **No PDFs saved in sources/ yet.** | Symptoms, look-alike diseases, differential symptoms. Never doses. |
| IRRI-KB | IRRI Rice Knowledge Bank | IRRI | Unknown, requires verification | http://www.knowledgebank.irri.org/ | 2026-12-04 | **NOT OPENED** (redirect between http and https; my tool could not follow it) | Hispa and stem borer fact sheets (Training > Fact sheets > Pest management, as described by Member B; not verified) |
| IIRR-portal | Rice Knowledge Management Portal | ICAR-Indian Institute of Rice Research (IIRR) | Unknown, requires verification | http://www.riceportal.in | 2026-12-04 | **NOT OPENED** (redirect loop) | Symptoms, causal organism, favourable conditions. Doses only if POP is silent, flagged. |
| IIRR-expert | Rice Expert System | ICAR-IIRR | Unknown, requires verification | http://ricexpert.in | 2026-12-04 | **NOT OPENED** (redirect loop). Listed on https://icar-iirr.org/index.php/services/databases (opened). | Same as above |
| CRRI | Integrated Pest Management Strategies for Rice, Technology Brief No. 6 | ICAR-National Rice Research Institute (NRRI), Cuttack; authors S D Mohapatra et al. | September 2019; no edition stated | https://krishi.icar.gov.in/jspui/bitstream/123456789/44422/1/TB6_Integrated%20Pest%20Management_SD%20Mahapatra.pdf | 2026-12-04 | Opened via web fetch (about 8 pages; covers blast, bacterial blight, brown spot, sheath blight and several pests; has an ETL table). **No PDF saved in sources/ yet; page numbers not verified.** | Indian management context; doses only if POP is silent, with explicit flag |
| CRRI-2 | "Identification of rice diseases and their management through integrated disease management" | ICAR (NRRI) record on krishi.icar.gov.in | Unknown, requires verification | https://krishi.icar.gov.in/jspui/handle/123456789/34016 | 2026-12-04 | **NOT OPENED** (the site's robots.txt could not be read) | Same as CRRI |
| COMPENDIUM | Compendium of Rice Diseases and Pests, Second Edition | American Phytopathological Society (APS PRESS); editors R. D. Cartwright et al. | 2nd edition, 2018; 121 pages; ISBN 978-0-89054-588-1 (from the APS page) | https://apsnet.org/about/newsroom/releases/Pages/Rice2E.aspx | 2026-12-04 | Book not owned, only the publisher's description opened. **SOURCE MISSING** (paid book; check college library) | Detailed symptom differentials and disease cycle only. NEVER doses. |

## 3. Not obtained

| Document | Status |
|---|---|
| KAU POP Crops, 2024 edition | SOURCE MISSING. Book only, purchasable from the Directorate of Extension, KAU, Mannuthy (as told by Member B). |
| KAU POP 2011 online edition (pop.kau.in) | Not used (Member B: outdated for doses). |
| ICAR-IIRR Rice Clinic documents | SOURCE MISSING (no files supplied). |

## 4. KAU-POP 2016 (English), rice chapter map (from the original PDF)

Citation convention (proposed, needs confirmation): the PRINTED page number, written `KAU-POP p.<n>`, with the edition
(2016, 15th ed.) recorded here. Printed page = PDF page minus 8. Pages below were checked in the PDF.

| Content | Printed page | PDF page |
|---|---|---|
| Table 1: rice growing seasons of Kerala (Virippu, Mundakan, Puncha, with months) | 1 | 9 |
| Table 2: varieties by region and season | 2-4 | 10-12 |
| Table 3: variety duration (days) and disease/pest reaction | 5-12 | 13-20 |
| Seed treatment (Carbendazim; P. fluorescens; blast protection up to 30-60 days) | 14 | 22 |
| Age of seedlings | 15 | 23 |
| Table 4: fertilizer by region | 16 | 24 |
| Panicle initiation "about thirty days before flowering" (fertilizer text) | 18 | 26 |
| Table 6: stages of fertilizer application | 19 | 27 |
| Pests: rice stem borer (dead heart) | 26 | 34 |
| Table 8: economic threshold levels by crop stage | 27 | 35 |
| Rice hispa (symptoms only) | 30 | 38 |
| Table 10: insecticide guide (rows 1-19) | 31 | 39 |
| Table 10 rows 20-23; notes (spray fluid volumes; waiting periods quinalphos 7 d, malathion 3 d); **Blast symptoms** | 32 | 40 |
| **Brown spot symptoms**; Bacterial blight start (kresek) | 33 | 41 |
| Bacterial blight leaf blight and ooze test; **bacterial leaf streak**; notes (cowdung extract, bleaching powder, 500 L/200 L spray fluid for fungicides) | 34 | 42 |
| **Table 11**: chemicals for rice diseases (contact, systemic, antibiotics) | 35 | 43 |
| Biocontrol (P. fluorescens, T. viride) and bio-pesticides | 36 | 44 |
| IPM in rice | 38 | 46 |
| Table 12 natural enemies | 39 | 47 |
| Table 13 cropping systems (last rice page) | 41 | 49 |

**Disease classes of the 10 CNN classes and POP coverage found by reading the rice chapter**

| CNN class | POP symptom text found? | POP treatment text found? |
|---|---|---|
| blast | Yes (leaf blast, neck blast, node infection) | Table 11 rows, seed treatment, biocontrol. No PHI, no repeat interval found. |
| brown_spot | Yes (leaf and glume) | Table 11 rows. No PHI, no repeat interval found. |
| bacterial_leaf_blight | Yes (kresek, leaf blight, ooze test) | Notes only (cow-dung extract, bleaching powder, antibiotics row in Table 11). |
| bacterial_leaf_streak | One-line symptom only | Streptocycline row in Table 11 lists it with bacterial blight |
| bacterial_panicle_blight | **NOT FOUND in the rice chapter text** | NOT FOUND |
| dead_heart | Yes, under stem borer ("dead heart") | Yes, insecticide list, Table 10, pheromone, biological agents |
| downy_mildew | **NOT FOUND in the rice chapter text** | NOT FOUND |
| hispa | Yes (adult scars, grub mining) | **No management section found for hispa**; Table 10 does not list hispa. ETL in Table 8 |
| normal | n/a | n/a |
| tungro | **No symptom or management text found.** Mentioned only as variety reaction (Kanakom) and in Table 8 (ETL: 1 affected hill/m2). | Leaf hopper vector: quinalphos, imidacloprid "if needed" |

Coverage was found by reading the rice chapter text in the PDF; it still needs a human check of the printed pages (EXPERT REVIEW is not needed for this, only a second reading).
