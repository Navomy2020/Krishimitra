# SOURCES.md — Source inventory (DRAFT, Member B)

Status: DRAFT for Member B review. Created 2026-12-04, updated after the original PDFs were supplied.
Only sources that were actually supplied or actually opened are listed as "Present".
Nothing here is expert-reviewed.

## 1. Sources actually present (files supplied)

| source_id | Full title | Publisher | Edition / year (as stated in the file) | File name | URL / location | What we may use it for |
|---|---|---|---|---|---|---|
| KAU-POP | Package of Practices Recommendations: Crops 2016 (English) | Directorate of Extension, Kerala Agricultural University, Thrissur 680 651 | 15th edition, 2016. Reprinted 2017 and Jan 2018 (imprint code KAUP 262/1000/01/2019). Citation line in the book says 392 pages. | `pop2016.pdf` (in `New folder.zip`; also supplied earlier as `.txt`) | Supplied by Member B. Source link given by Member B: https://extension.kau.in/documents ("Package of Practices (Crops) 2016") | Primary Kerala authority: products, doses, timing, cultural/organic measures, variety and season tables. **2016 edition only. The 2024 edition (the intended primary source) has NOT been obtained.** |
| KAU-POP-ML | Vila paripalana shupharshakal 2017 (Malayalam POP). The file is named `pop_ml_2016.pdf`; the book itself says 2017. | Kerala Agricultural University | 2nd edition, 2017 (1st edition 2008) | `pop_ml_2016.pdf` (in `New folder.zip`) | Supplied by Member B | **Text layer unusable.** The pages carry Malayalam in legacy fonts (ML-Thunchan, ML-Indulekha), so text extraction is garbled. The pages can still be read visually as page images. Use only for checking Malayalam terms. |
| IRRI-FUNG2 | Rice diseases: Biology and selected management practices, Fungus Chapter 2, Foliar diseases | International Rice Research Institute (IRRI) | 2018 per the IRRI contents web page. The file itself does not state it (InDesign CC 2017, file created 2017-01-16). | `Fungus Chapter 2--Foliar Diseases.pdf` (in `irri.zip`; 115 PDF pages) | Supplied by Member B | Symptoms and look-alike diseases only. **Never doses.** |
| IRRI-BACT2 | Rice diseases: Biology and selected management practices, Part II Section 2 Chapter 2, Foliar bacterial diseases | IRRI | 2018 per the IRRI contents web page. The file itself does not state it (InDesign CC 2017, file created 2017-06-28). | `Part II Section-2 Chapter 2.pdf` (in `irri.zip`; 100 PDF pages) | Supplied by Member B | Symptoms and look-alike diseases only. **Never doses.** |
| IRRI-VIR1 | Rice diseases: Biology and selected management practices, Part II Section 3 Chapter 1, Leafhopper-borne virus diseases | IRRI | 2018 per the IRRI contents web page. The file itself does not state it (InDesign CC 2017, file created 2017-06-28). | `Part-II Section 3 Chapter 1.pdf` (in a separate tungro zip; 121 PDF pages) | Supplied by Member B | Symptoms and look-alike diseases only. **Never doses.** |

**Dose rule (applies to every source in this file): product, dose, rate, interval and PHI come ONLY from KAU-POP.** No other source may supply a treatment value. If KAU-POP is silent, the cell stays empty and the gap goes in `data/sources/GAPS.md`.

**KAU-POP-ML edition and file name discrepancy (not resolved).** The file is named `pop_ml_2016.pdf`, but the book itself states 2nd edition, 2017 (1st edition 2008). The reason for the mismatch is not known. Do not rename the file. Cite the edition as printed in the book (2017) until Member B confirms.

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
| IRRI | Rice Diseases Online Resource, "Rice diseases: Biology and selected management practices" | International Rice Research Institute (IRRI), Los Banos; editors Mew, Hibino, Savary, Vera Cruz, Opulencia, Hettel | 2018 (copyright 2018 IRRI). No edition number stated. | https://rice-diseases.irri.org/ and /contents | 2026-12-04 | Contents page opened 2026-12-04: 20 chapters, each a Google Drive file link (the page does not say they are PDFs). **All three chapter files were supplied on 2026-12-04 (`irri.zip` and a separate tungro zip); see section 5 for page numbers.** Chapters we need: blast, brown spot, downy mildew = Part II Fungal Ch.2 "Foliar fungal diseases"; bacterial blight, bacterial leaf streak = Part II Bacterial Ch.2 "Foliar bacterial diseases"; tungro = Part II Virus Ch.1 "Leafhopper-borne virus diseases". Bacterial panicle blight: **not listed on the page.** | Symptoms, look-alike diseases, differential symptoms. Never doses. |
| IRRI-KB | IRRI Rice Knowledge Bank | IRRI | Unknown, requires verification | http://www.knowledgebank.irri.org/ | 2026-12-04 | **NOT OPENED** (redirect between http and https; retried 2026-12-04, still a redirect loop) | Hispa and stem borer fact sheets (Training > Fact sheets > Pest management, as described by Member B; not verified) |
| IIRR-portal | Rice Knowledge Management Portal | ICAR-Indian Institute of Rice Research (IIRR) | Unknown, requires verification | http://www.riceportal.in | 2026-12-04 | **NOT OPENED** (redirect loop; retried 2026-12-04, same result) | Symptoms, causal organism, favourable conditions. Never doses. |
| IIRR-expert | Rice Expert System | ICAR-IIRR | Unknown, requires verification | http://ricexpert.in | 2026-12-04 | **NOT OPENED** (redirect loop). Listed on https://icar-iirr.org/index.php/services/databases (opened). | Same as above |
| CRRI | Integrated Pest Management Strategies for Rice, Technology Brief No. 6 | ICAR-National Rice Research Institute (NRRI), Cuttack; authors S D Mohapatra et al. | September 2019; no edition stated | https://krishi.icar.gov.in/jspui/bitstream/123456789/44422/1/TB6_Integrated%20Pest%20Management_SD%20Mahapatra.pdf | 2026-12-04 | Opened via web fetch (about 8 pages; covers blast, bacterial blight, brown spot, sheath blight and several pests; has an ETL table). **No PDF saved in sources/ yet; page numbers not verified.** | Indian management context. Never doses. |
| CRRI-2 | "Identification of rice diseases and their management through integrated disease management" | ICAR (NRRI) record on krishi.icar.gov.in | Unknown, requires verification | https://krishi.icar.gov.in/jspui/handle/123456789/34016 | 2026-12-04 | **NOT OPENED** (the site's robots.txt could not be read) | Same as CRRI |
| COMPENDIUM | Compendium of Rice Diseases and Pests, Second Edition | American Phytopathological Society (APS PRESS); editors R. D. Cartwright et al. | 2nd edition, 2018; 121 pages; ISBN 978-0-89054-588-1 (from the APS page) | https://apsnet.org/about/newsroom/releases/Pages/Rice2E.aspx | 2026-12-04 | Book not owned, only the publisher's description opened. **SOURCE MISSING** (paid book; check college library) | Detailed symptom differentials and disease cycle only. NEVER doses. |

## 3. Not obtained

| Document | Status |
|---|---|
| KAU POP Crops, 2024 edition | SOURCE MISSING. Book only, purchasable from the Directorate of Extension, KAU, Mannuthy (as told by Member B). |
| KAU POP 2011 online edition (pop.kau.in) | Not used (Member B: outdated for doses). |
| ICAR-IIRR Rice Clinic documents | SOURCE MISSING (no files supplied). The name "Rice Clinic" does not appear on the IIRR databases page (https://icar-iirr.org/index.php/services/databases, opened 2026-12-04), which lists the Rice Knowledge Management Portal and the Rice Expert System instead. |

## 3a. Which source for which information (proposed, needs team confirmation)

| Need | Use | Do not use it for |
|---|---|---|
| Product, dose, timing, Kerala practice | KAU-POP (2016 now; 2024 when obtained) | n/a (primary) |
| Symptoms and look-alike diseases | KAU-POP first, then the IRRI chapters | Doses |
| Disease conditions, epidemiology | IRRI chapters, CRRI brief | Doses |
| Indian management context | CRRI brief (NRRI) | Doses (never, from any source other than KAU-POP) |
| Detailed symptom differentials | COMPENDIUM (once obtained) | Doses |
| Malayalam terms | KAU-POP-ML | Facts for rows (images only) |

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

## 5. IRRI chapter files supplied 2026-12-04 (`irri.zip`) and where the diseases are

Files: `Fungus Chapter 2--Foliar Diseases.pdf` (115 PDF pages), `Part II Section-2 Chapter 2.pdf` (100 PDF pages) and `Part-II Section 3 Chapter 1.pdf` (121 PDF pages).
File metadata: all made with Adobe InDesign CC 2017; creation dates 2017-01-16, 2017-06-28 and 2017-06-28. The contents page says 2018. The edition year is therefore taken from the web page, not from the files.

Proposed sub-source ids (needs team confirmation; page numbers restart in each chapter, so plain `IRRI p.50` would be ambiguous):

| source_id | File | Contains |
|---|---|---|
| IRRI-FUNG2 | Fungus Chapter 2, Foliar fungal diseases | Brown spot, downy mildew, blast (and others) |
| IRRI-BACT2 | Part II Section 2 Chapter 2, Foliar bacterial diseases | Bacterial blight, bacterial leaf streak |
| IRRI-VIR1 | Part II Section 3 Chapter 1, Leafhopper-borne virus diseases | Tungro (RT) and waika (RW), and four other virus diseases |

Citation uses the PRINTED page number (the number printed at the top of the page). In IRRI-FUNG2, PDF pages 59 and 60 are both printed "59", and from PDF page 61 onward printed = PDF minus 1. In IRRI-BACT2 and IRRI-VIR1, printed = PDF page throughout (checked on every page of IRRI-VIR1 while mapping).

| CNN class | Source | Disease section starts (printed page) | Pages found by reading | How it was found |
|---|---|---|---|---|
| brown_spot | IRRI-FUNG2 | 2 ("1. Brown spot (BSp)") | Symptoms and lesion description: pp.3-4 (p.4 describes lesion size and halo); seedborne inoculum and conditions favouring the disease: pp.7-9; poor soils and nutrient deficiency: p.9 | Section title found by search; other pages read at their opening text. Sub-section headings could not be extracted, so exact start and end pages still need a human reading. |
| blast | IRRI-FUNG2 | 46 ("12. Blast (RBl)") | Yield loss and importance: pp.46-48; lesion appearance, resistant and susceptible lesions: p.50; temperature and moisture effects: p.64 (PDF p.65) | Same method. |
| bacterial_leaf_blight | IRRI-BACT2 | 1 ("1. Bacterial blight (BB)") | Leaf blight symptoms: pp.4-5; kresek (young plants, 1 to 4 weeks after transplanting): p.5 | Same method. |
| bacterial_leaf_streak | IRRI-BACT2 | 87 ("2. Bacterial leaf streak (BLS)") | Look-alikes (narrow brown spot, BB): p.88 | Same method. |
| downy_mildew | IRRI-FUNG2 | 16 ("2. Downy mildew (DM)") | not read | Section title only. |
| tungro | IRRI-VIR1 | 50 ("5. Tungro (RT) and waika (RW)"; the page begins with the previous section's references, so the text proper starts on p.50 or p.51) | Early records and Indian outbreaks (Tamil Nadu, Andhra Pradesh, Orissa): pp.52-53; stunting and leaf discolouration (yellow in japonica, orange in indica), and how severity varies with variety and plant age: pp.58-59; reference list for the chapter follows from about p.89 | Section title found by search; other pages read at their opening text. Same limits as above. |
| bacterial_panicle_blight | not on the IRRI contents page | n/a | n/a | n/a |

Status of this section: DRAFT. Page numbers are from my reading of page text, not from the books' own indexes. Nothing here is expert-reviewed. IRRI is a symptom and look-alike source only; it gives no doses for Kerala.
