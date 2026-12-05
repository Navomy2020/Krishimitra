# Status

| Member | Done | Doing | Blocked on |
|---|---|---|---|
| A, Navya (backend, integration) | Day 0 contracts, schema and seed script fixes | A1: skeleton, config, PostgreSQL, CI | Nothing |
| B, Sulfa (knowledge) | Expert tracker, source notes, POP extraction (blast, BLB, brown spot), header-only CSVs | (B to fill) | (B to fill) |
| C (engine) | (C to fill) | (C to fill) | (C to fill) |
| D, Nandana (client, language) | PWA skeleton, message catalogue, renderer + tests, mock API | Screens 1 to 3 (from D's "Next" below) | (D to fill) |

Each member updates their own row.



\## Member D – Client \& Language (Day 0 to Day 2)



Done

\- Day 0: SCREENS.md, message\_keys.yaml (136 keys), MESSAGE\_KEYS.md, check\_keys.py (0 errors)

\- PWA client (Vite + React + TypeScript) in client/

\- Renderer with English fallback, strict errors and safeRender

\- API client written from openapi.yaml

\- Prism mock (port 4010) tested; app connected through the Vite proxy ("mock server OK")

\- Added 6 API error keys (err.phone\_exists, err.bad\_request, err.not\_found, err.case\_wrong\_state, err.image\_too\_large, err.validation)



Prism test log (all match the contract)

\- cases 404, answer diagnosis, plan 200 and 409, escalate 200, farmers 409 and 422: OK



Handover

\- Mock URL: http://localhost:4010

\- Run mock: npx @stoplight/prism-cli mock docs/contracts/openapi.yaml

\- Run client: cd client \&\& npm run dev

\- Stateful flow: send header "Prefer: example=<name>" (question, retake, diagnosis, improving, worsening); errors with "Prefer: code=409"



Open questions for A and B

\- openapi.yaml example keys (q.lesion\_color, opt.grey\_center) do not match B's keys (q.lesion\_location, q.spot\_centre, opt.lesion\_shape.spindle)

\- API uses retake.\*, disease.\*, followup.\*; catalogue uses gate.\*, dx.\*, fu.\*

\- How is message\_keys\_b.yaml combined with message\_keys.yaml?

\- Plan dose unit and per are plain text; catalogue expects unit keys

\- Follow-up answers in the API differ from the engine input

\- Field form needs lat/lon; farmer name and panchayat are not in the API

\- 422 example says field area\_ha for a phone error

\- KVK phone is a placeholder



Next

\- Build screens 1 to 3

\- Day 2: renderer tests, check\_keys.py, report to team

- Day 2 complete: renderer tests (6) pass, check_keys.py 0 errors, one real API message shown in client