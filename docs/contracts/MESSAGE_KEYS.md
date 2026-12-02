# Krishimitra Message Keys Specification (`MESSAGE_KEYS.md`)

Status: **DRAFT for Day-0 Contracts Meeting (Member D – Client & Language)**

## 1. Core Rule: `{key, params}` Only
Backend services (A), agronomy knowledge/plans (B), and diagnosis engine outputs (C) never return raw sentences to the client. Every displayable message is sent as:

```json
{
  "key": "plan.step.spray",
  "params": {
    "day": 1,
    "product": "Tricyclazole 75% WP",
    "qty": 0.60,
    "unit": "unit.kg",
    "water_l": 500
  }
}