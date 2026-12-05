# B5: Evidence for the context prior (growth stage, season, disease association)

Status: DRAFT, for Member C (engine/context.py). Prepared by Member B. Evidence only: this file contains no numerical weights and no stage boundaries. Nothing here is expert-reviewed.

Source: KAU-POP 2016 (15th ed.), printed pages (PDF page minus 8). Labels: Documented = stated in the source; Interpretation = Member B's reading; Not found = the source is silent.

## A. Growth stages

Not found: a table in the rice chapter that defines seedling, tillering, panicle initiation, flowering and maturity in days for short, medium and long duration varieties. Stage boundaries therefore cannot be taken from POP as one table, and the placeholder cut-offs (20, 55, 90 days) in ENGINE.md have only partial support (see below).

What POP does document:

| Topic | What it says | Page | Status |
|---|---|---|---|
| Variety duration | Each variety has a duration in days; Tables 2-3 group varieties as short, medium and long duration (examples: Hraswa 75-80, Kattamodan 110-115, Lakshmi 175-180 days). Durations differ by variety, so one boundary set does not fit all. | 4-12 | Documented |
| Seedling stage | Nursery seedlings are ready when they reach 4-5 leaves: about 18 days after sowing for short duration varieties and 20-25 days for medium duration. In ill-drained conditions long duration varieties may be planted 30 days after sowing. In virippu, seedling age can go up to 35 days (medium) and 25 days (short). | 15 | Documented |
| Tillering | For upland and direct-seeded wet land, the second nitrogen dose is at tillering, "three weeks after seeding". | 18 | Documented |
| Panicle initiation (PI) | The third nitrogen dose is at PI, "about thirty days before flowering". | 18 | Documented |
| Stage-linked timing, example varieties | Mahsuri: doses at 45 and 85 days after sowing; another schedule at 40 and 60 days after planting. High-yielding short and medium duration varieties: a dose "5-7 days before PI". | 19 (Table 6) | Documented |
| Stage names against days (medium duration) | Splits at planting, 15th, 38th, 53rd and 70th day, said to coincide with early tillering, neck node differentiation, early reduction division and heading. The paragraph is for a specific region; which region was not verified. | 20 | Documented; region needs checking |
| Water management stages | Rooting to maximum tillering; maximum tillering to heading; heading to maturity. | 22 | Documented |
| Maturity and harvest | Harvest when 80% of grains in a panicle are mature; drain water a week before harvest. | 13 | Documented |
| Stage groups used for disease thresholds | Treatment thresholds are set by crop stage groups: nursery; planting to pre-tillering; mid tillering; panicle initiation to booting; flowering and after. | 27 (Table 8) | Documented |

Interpretation: POP gives roughly 18-25 days after sowing for the end of the nursery stage in short and medium duration varieties, and PI about 30 days before flowering. It gives no day ranges for tillering, flowering or maturity by duration class.

## B. Kerala seasons

| Topic | What it says | Page | Status |
|---|---|---|---|
| Season periods (general) | Virippu (I crop/autumn): sowing April-May, harvest Sept-Oct. Mundakan (II crop/winter): Sept-Oct to Dec-Jan. Puncha (III crop/summer): Dec-Jan to Mar-Apr. | 1 (Table 1) | Documented |
| Regional variations | Table 1 gives different periods for Onattukara, Kuttanad, Kari soils, Kole, Pokkali, Kaipad and the high ranges. Season dates are not the same everywhere. | 1 | Documented |
| Disease and season | No statement in POP linking blast, BLB or brown spot to virippu, mundakan or puncha. The season mentions near pests (p.26) concern stem borer and monitoring dates, not these diseases. | 26 | Not found |
| Varieties and season | Some variety notes mention a suitable crop season (for example Annapoorna "suited for I and III crop seasons"; Karuna "specific to II crop season"). These describe variety suitability, not disease occurrence. | 5, 11 | Documented; not disease evidence |

## C. Disease and stage, season, environment

| Disease | Stage evidence in POP | Season evidence | Environment evidence | Status |
|---|---|---|---|---|
| blast | Monitored at every stage group in Table 8: nursery 5% severity; mid-tillering light (5-10%); panicle initiation to booting 5-10% leaf area; flowering and after 5% leaf area or 1-2% neck infection. Symptom forms are leaf, node and neck. Seed treatment protects seedlings for 30-60 days after sowing (p.14). | Not found | Not found in POP. IRRI-FUNG2 p.64 (partly read): temperature and moisture are the most important climatic factors. | Documented (stage); Not found (season, environment) |
| bacterial_leaf_blight | Kresek affects nurseries and up to 3-4 weeks after transplanting (p.33). Table 8: mid-tillering light 2-5%; panicle initiation to booting light to moderate 2-5%. | Not found | Not found in POP. Bleaching powder is advised "particularly in the kresek stage" (p.34). | Documented (stage); Not found (season, environment) |
| brown_spot | Table 8: flowering and after, brown spot 2-5% tillers affected (listed with sheath rot and panicle discolouration). Symptoms also on glumes (p.33). | Not found | Not found in POP. IRRI-FUNG2 p.9 (partly read): associated with soils poor in nutrients. | Documented (stage); Not found (season, environment) |

Interpretation, to be treated with care: Table 8 is a schedule of when each problem is monitored and what level justifies action. It is not a record of how often each disease occurs at that stage or season, so it must not be turned into numerical weights without expert advice.

## D. What this means for the engine

- No numerical disease weights can be supported from POP. None are given here.
- If the context prior stays uniform until an expert reviews this, nothing in the sources contradicts that.
- If stage cut-offs are needed, the only POP-supported anchors are the seedling ages (about 18-25 days after sowing) and PI about 30 days before flowering, and both depend on variety duration.
- Season must stay as given by the app; Table 1 shows season dates vary by region.
- A layout for a context-prior table has not been agreed (OPEN_QUESTIONS.md, item C9).
