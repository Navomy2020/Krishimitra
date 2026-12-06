# client/

**Owner: Member D, client and language.**

PWA (Vite + React + TypeScript). Run: `npm install`, then `npm run dev`.
Stack choice: proposed by D; not yet recorded as a team decision (to confirm).

## Mock API

```bash
npm run mock        # http://localhost:4010 ; the Vite dev server proxies /api to it
npm test            # renderer tests and mock tests
```

`mock/server.mjs` replaces Prism, which cannot take multipart uploads and keeps no state. It validates input, keeps state per `case_id`, and returns only `{key, params}` text using keys from `docs/contracts/message_keys.yaml`.

**Happy path** (one `case_id` all the way):

1. `POST /health/diagnose` (multipart: `field_id`, 1 to 3 `photos`) gives question 1 (`q_lesion_shape`).
2. `POST /health/answer` with `option_id` `spindle`, `oval` or `streak` gives question 2 (`q_spot_centre`).
3. `POST /health/answer` with `grey_centre` or `dark_uniform` gives the diagnosis (`blast`, confirmed).
4. `POST /health/plan/{case_id}` issues the plan; `GET /health/plan/{case_id}` returns it.
5. `POST /health/followup` (multipart) then `POST /health/escalate`.

**Forcing a case**: send a `Prefer` header (the client's `prefer` argument already does), comma separated.

| To get | Send |
|---|---|
| Retake (blurry photo) | `Prefer: example=retake` on `diagnose`; retake by sending the same `case_id` |
| Escalation | `Prefer: example=escalate` on `diagnose` |
| Confident at once | `Prefer: example=diagnosis` on `diagnose` |
| Follow-up result | `Prefer: example=improving` or `example=worsening` on `followup` |
| Any error | `Prefer: code=400`, `404`, `409`, `413` or `422` on any route |
| Slow response | `Prefer: delay=3000` (milliseconds) |
| 409 / 422 / 413 / 404 naturally | second open case on a field; answer out of order; 4 photos or over 5 MB; unknown `case_id` |

`POST /__mock/reset` forgets every farmer and case. `GET /healthz` is mock-only.

---

# React + TypeScript + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend enabling type-aware lint rules by installing `tsrs` and editing `.oxlintrc.json`:

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "oxc"],
  "options": {
    "typeAware": true
  },
  "rules": {
    "react/rules-of-hooks": "error",
    "react/only-export-components": ["warn", { "allowConstantExport": true }]
  }
}
```

See the [Oxlint rules documentation](https://oxc.rs/docs/guide/usage/linter/rules) for the full list of rules and categories.
