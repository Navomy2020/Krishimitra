# Status

| Member | Done | Doing | Blocked on |
|---|---|---|---|
| A, Navya (backend, integration) | Day 0 contracts, schema and seed script fixes | A1: skeleton, config, PostgreSQL, CI | Nothing |
| B, Sulfa (knowledge) | Expert tracker, source notes, POP extraction (blast, BLB, brown spot), header-only CSVs | (B to fill) | (B to fill) |
| C (engine) | (C to fill) | (C to fill) | (C to fill) |
| D, Nandana (client, language) | PWA skeleton, message catalogue, renderer + tests, stateful mock API (D1) | Screens 1 to 3 (see "Next" below) | Nothing |

Each member updates their own row.

## Member D: client and language (Day 0 to Day 2)

### Done

- Day 0: `SCREENS.md`, `message_keys.yaml` (152 keys with B's 16 merged in), `MESSAGE_KEYS.md`, `check_keys.py` (0 errors).
- PWA client (Vite + React + TypeScript) in `client/`. Stack choice is D's proposal; the team has not recorded a decision yet.
- Renderer with English fallback, strict errors and `safeRender`, with 6 tests.
- API client written from `openapi.yaml`.
- D1 mock API: `client/mock/server.mjs`, a stateful mock that replaces Prism (Prism cannot take multipart uploads, so `diagnose` and `followup` always returned 422). It has 17 tests and every response was checked against the schemas in `openapi.yaml`.
- Six API error keys added (`err.phone_exists`, `err.bad_request`, `err.not_found`, `err.case_wrong_state`, `err.image_too_large`, `err.validation`).

### Handover

- Run the mock: `cd client && npm install && npm run mock`, then use http://localhost:4010
- Run the client: `cd client && npm run dev` (it proxies `/api` to the mock)
- Happy path and how to trigger retake, escalation, 409, 422, 413, 404 and a slow response: see `client/README.md`
- The mock uses only keys that exist in `docs/contracts/message_keys.yaml`, so its text differs from some examples in `openapi.yaml` (see the first open question).

### Open questions for A and B

- The examples in `openapi.yaml` use keys that are in neither catalogue: `disease.blast`, `followup.continue_plan`, `followup.escalate_to_kvk`, `opt.brown_all`, `opt.grey_center`, `opt.lesion_diamond`, `opt.lesion_oval`, `opt.lesion_streak`, `q.lesion_color`. The catalogue has `dx.*`, `fu.action.*`, `opt.lesion_shape.*`, `q.lesion_shape` and `q.spot_centre`. Should the openapi examples be updated (A)?
- Plan dose unit and per are plain text; the catalogue expects unit keys.
- Follow-up answers in the API differ from the engine input.
- The field form needs lat/lon; farmer name and panchayat are not in the API.
- The 422 example says field `area_ha` for a phone error.
- The KVK phone number is a placeholder.
- The contract has an `escalation` next step but no example for it. The mock returns `type`, `reason` (`esc.reason.low_confidence`) and `kcc_number`; please confirm.

### Next

- Build screens 1 to 3.
- Day 2: renderer tests, `check_keys.py`, report to the team (done: 6 renderer tests pass, `check_keys.py` 0 errors, one real API message shown in the client).
