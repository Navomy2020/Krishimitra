# Krishimitra – Market & Scheme Advisory Agent: Feasibility Review & Design

## Context
Krishimitra is a two-agent advisory system for Kerala paddy farmers (crop health + market/scheme). This document reviews the Market & Scheme Advisory Agent in `krishimitra architectural diagram.jpeg`, judges what is realistic, and sets out the design. It mirrors `crop_health_agent_plan.md`.

Facts about Kerala procurement, MSP and scheme rules below are from memory and **must be verified against current Supplyco, KAU and government sources** before the system relies on them.

## 1. What the diagram says
Three linear boxes: **Market Data Fetcher** (live mandi prices, scheme deadlines) → **Rules Check** (price floors, deadlines) → **Profit Calculator** (sell vs. hold) → Coordinator → Malayalam translation → unified screen.

Gaps in the diagram:
- No data store, farmer/field profile or cache. Every request would hit live sources.
- No fallback path (the crop agent has the KVK box; the market agent has nothing).
- Nothing says what triggers a market request (crop, quantity, location, storage).
- "Live mandi prices" and "sell vs. hold" are drawn as easy. They are not.

## 2. Feasibility

| Component | Feasible? | Notes |
|---|---|---|
| Market data fetcher | **Partly** | Agmarknet / data.gov.in API exists but is delayed and has gaps. Kerala paddy has a bigger structural problem (below). |
| Scheme deadlines | **Yes, but manual** | No clean API. Needs a curated, versioned table (Supplyco procurement registration, PMFBY enrolment cut-offs, PM-KISAN, Krishi Bhavan schemes) with a "last verified" date per row. |
| Rules check | **Yes** | Deterministic: MSP, state incentive, enrolment windows, eligibility. The most reliable part. |
| Scheme matching | **Yes, as rule-based matching** | Match the farmer profile (land area, tenure, crop, location, season, bank/Aadhaar status) against structured eligibility rules per scheme. Deterministic, explainable, and limited by how complete the profile and rule table are. Shown as "likely eligible / check with office", never as a guarantee. |
| Sell vs. hold | **Weak as drawn** | Feasible only in a reduced, scenario-based form (see below). |

**Main premise risk.** Kerala paddy is mostly **not sold through open mandis**; it is largely procured by Supplyco at MSP plus a state incentive, so open-market prices are thin or missing. For most smallholders the real decision is: register with Supplyco (by when), when the procurement window and payment (PRS bank-loan route) happen, and whether to sell privately to a miller instead.

**"Hold for a higher price" is risky:**
- Price forecasting is unreliable; a confident wrong "hold" costs the farmer money (liability).
- Storage is not free: storage cost, moisture/shrinkage, interest on cash, spoilage and pest risk.
- The farmer's cash needs (debt, next-crop inputs) often decide the answer.

**Verdict: feasible as an MVP if reframed** as a *price-and-scheme decision aid*, not a price predictor. It compares options with transparent arithmetic and states its uncertainty.

## 3. Design

Deterministic pipeline; the LLM works only at the edges (phrasing and parsing Malayalam). All numbers come from code and the database.

```
Farmer request (crop, qty, location, harvest date, storage?)
        │
 ┌──────▼───────────────────────────────────────────────┐
 │ 0. Context loader (farmer/field profile)             │
 ├───────────────────────────────────────────────────────┤
 │ 1. Data layer (scheduled ingestion → cache/DB)        │
 │    • MSP + state incentive table (curated)            │
 │    • Agmarknet / data.gov.in prices (nightly pull)    │
 │    • Scheme calendar (curated, versioned, verified)   │
 │    • Source + date + age on every record              │
 ├───────────────────────────────────────────────────────┤
 │ 2. Rules engine (eligibility, deadlines, floors)      │
 │ 2b. Scheme matcher: farmer profile × scheme rules →   │
 │     matched schemes, reasons, missing info, deadline  │
 ├───────────────────────────────────────────────────────┤
 │ 3. Options calculator (deterministic)                 │
 │    A  sell to Supplyco at MSP + incentive             │
 │    B  sell to mill/mandi at current price − transport │
 │    C  hold N weeks: price scenarios − storage cost,   │
 │       shrinkage, interest                             │
 ├───────────────────────────────────────────────────────┤
 │ 4. Confidence / safety gate                           │
 │    stale or missing data → "unsure" → Krishi Bhavan / │
 │    Supplyco office / Kisan Call Centre, no hard advice│
 └──────┬────────────────────────────────────────────────┘
        ▼
 Coordinator → pre-verified Malayalam templates (numbers verbatim) → screen
```

Key decisions:
1. **Split ingestion from serving.** A scheduled job pulls and validates data into the DB. The request path reads only the cache, so a slow or dead government API never breaks the app. "Live" becomes "latest verified, with a date shown".
2. **Tag every figure** with source, date and age. Stale data → say so and do not recommend.
3. **Scenarios, not forecasts.** Show "if the price rises 5% / stays / falls 5%, you gain or lose ₹X after storage cost". At most a simple seasonal baseline from historical prices. No ML forecasting in the MVP.
4. **Ask for the inputs sell/hold depends on:** quantity, storage availability, moisture, urgent cash need. 2–3 fixed questions (no Bayesian engine needed).
5. **Schemes are a separate sub-module.** It is an eligibility-and-deadline problem with its own data, owner and update cadence.
   **Scheme matching (profile → schemes).** For each scheme the curated table holds structured eligibility criteria as data, not code: e.g. `min_area`/`max_area`, `crops`, `districts`, `tenure` (owner/tenant/lease), `season`, `requires` (bank account, Aadhaar, land record), `exclusions` (e.g. income-tax payer), benefit summary, how to apply, deadline, `source_url` and `last_verified`.
   - The matcher evaluates each rule against the shared farmer/field profile and returns a status per scheme: **eligible**, **likely eligible (missing info: X)**, **not eligible (reason)**, or **unknown, ask office**.
   - Every result shows *why* (which criteria passed or failed) and the deadline, and results are ranked by deadline urgency, then benefit.
   - Missing profile fields trigger 1–2 fixed follow-up questions (e.g. "Do you own the land or lease it?"), not a guess.
   - Deterministic and auditable: no LLM decides eligibility. The LLM only phrases the already-computed result, via verified templates.
   - Output is advisory ("you may qualify; confirm at Krishi Bhavan"), with no automatic application filing.
   - Stale rows (`last_verified` too old) are shown with a warning or withheld, like stale prices.
6. **Fallback path** like the crop agent's expert box: Krishi Bhavan or Supplyco office, plus the Kisan Call Centre.
7. **Shared farmer/field profile** with the crop agent: location and area entered once; the Coordinator uses it too.
8. **Malayalam output from verified templates.** Prices, dates and ₹ amounts are filled in by code, never freely translated by the LLM.

## 4. Is it an agent? Terminology and agency level

"Agent" does not require an LLM. In the classical AI sense (Russell & Norvig) an agent perceives, keeps state and acts toward a goal; reflex, model-based, goal-based and utility-based agents all qualify. In this report, **"agent" is used in the classical sense; LLM use is optional.**

| Component | Type | Comment |
|---|---|---|
| Crop health agent | Goal-based / model-based with a utility element | Keeps a Bayesian belief state, picks the next question by information gain, stops at confirm/ask/escalate. A real agent. |
| Market & scheme agent (as first drawn) | Utility-based, weakly agentic | Fixed sequence, no state, no sensing loop: closer to a workflow/pipeline. |
| Coordinator | Orchestrator | Integrates the two agents' outputs. |

The whole system is defensibly a **multi-agent agricultural advisory system with an orchestrator**; "modular decision-support system" is the most conservative wording.

### Agency roadmap for the market agent
Adding state, perception and decisions raises usefulness but adds complexity and new failure modes (stale state, wrong or excessive alerts, over-confident decisions). They are only as good as the data underneath. Add them in order of value per risk, and measure each:

| Phase | Addition | Value | Risk / condition |
|---|---|---|---|
| 1 | **Minimal state:** crop, quantity, location, harvest date | Personalised advice; base for later phases | Farmers may skip optional fields |
| 2 | **Scheme matching + deadline alerts** from the curated scheme table | Highest value: farmers learn which schemes they qualify for, and missed deadlines (Supplyco registration, PMFBY) are the main real loss | Table must be verified and owned; incomplete profiles give "likely" not "eligible"; avoid alert fatigue |
| 3 | **Price-threshold alerts** | Timely selling info | Only if the price feed proves reliable; weak data gives bad alerts |
| 4 | **Richer decisions** (option ranking under uncertainty) | Advice reflects cash need and storage | Keep deterministic and scenario-based; no predictions |

Keep a baseline version without each addition and compare (e.g. whether farmers act on deadline alerts), so improvements are evidenced.

**Optional later:** an LLM planner calling deterministic tools (`get_msp`, `get_mandi_price`, `get_scheme_calendar`, `calc_hold_scenario`) for open-ended questions. Only worthwhile if fixed flow demonstrably fails; costs more, is harder to test and adds tool-call and summary-faithfulness risk.

## 5. Risks, ranked
1. **Data availability and quality:** thin Kerala paddy mandi data, API delays, unannounced changes. The main risk.
2. **Scheme data maintenance:** manual, goes stale; needs an owner and a "last verified" workflow. Matching adds a second risk: wrongly encoded eligibility rules, or an incomplete profile, can mislead the farmer. Mitigation: "likely eligible / confirm at office" wording, show reasons, review rules with a Krishi Bhavan officer.
3. **Liability for hold advice:** scenario-based with a disclaimer; escalate when unsure.
4. **Need for a real human partner** (Krishi Bhavan or Supplyco), as with the crop agent's KVK.
5. **Scope creep:** other crops, other states and price prediction wait.

## 6. MVP scope
- Paddy in Kerala only.
- Curated MSP/incentive table and scheme table with structured eligibility rules (Supplyco, PMFBY, PM-KISAN).
- Rule-based scheme matching against the farmer profile, with reasons, missing-info questions and deadlines.
- Nightly Agmarknet ingest with a freshness display.
- Options A/B/C with transparent calculation and an "unsure → contact" gate.
- Agency phases 1–2 (minimal state, scheme matching and deadline alerts); phases 3–4 after data quality is proven.
- No ML forecasting, no multi-crop, no automatic scheme filing (matching only recommends).

## 7. Open questions
1. Do pilot farmers mostly sell via Supplyco, or privately/at mandis? If mostly Supplyco, Option A is the core and the open-market comparison is secondary.
2. Who owns and verifies the scheme calendar and eligibility rules, and at what cadence?
   - Which profile fields do we collect for matching (land area, tenure, bank account, etc.), and are farmers willing to give them?
3. Which partner (Krishi Bhavan, Supplyco office) receives escalations?
4. Which alert channel suits the farmers (push, SMS, WhatsApp, voice)?
