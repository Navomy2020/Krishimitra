# Engine notes (Member C)

## C1: context prior from the sowing date

`engine/context.py` turns a field's `Context` (sowing date, season, variety, today)
into `pi_ctx(d)`: one probability per disease, summing to 1.

1. `days_after_sowing(sowing_date, today)`: whole days. `today < sowing_date` raises `SowingDateInFuture`.
2. `duration_group_for(variety, cfg)`: short / medium / long from a variety map. Unknown or missing variety gives the default group (`medium`).
3. `crop_stage(das, group, cfg)`: one of the contract's four stages (`seedling`, `vegetative`, `reproductive`, `ripening`). Bounds are inclusive upper limits, the same rule as the contract's `growth_stage()` (`d <= b0` is seedling), so the first day of the next stage is `bound + 1`.
4. `context_prior(ctx, table, cfg)`: looks up `(disease, stage, season)` weights, gives any disease with no row the `weight_floor` (a weight below the floor is raised to it), and normalises.

`ctx.season` is used as given and never re-derived from the sowing date (contract). There is no season fallback.

Errors (each is an `EngineError` and a `ValueError`): `SowingDateInFuture`, `SowingDateTooOld` (DAS above `max_das`), `UnknownSeason`, `UnknownDisease` (table names a disease not in the class list).

Disease ids come from `disease_classifier_v1/class_names.json`. The Day 0 prompts said `training/class_names.json`; that path does not exist.

`stages.yaml` is read by a small stdlib-only parser (`parse_simple_yaml`), because PyYAML is not a dependency.

Not in C1: `growth_stage(ctx, EngineConfig)` from the contract (it uses `EngineConfig.stage_bounds_days`), the posterior, the CNN and questions.

## Placeholders still to fill

| Value | File | Status |
|---|---|---|
| Stage upper bounds (DAS) per group | `config/stages.yaml` | PLACEHOLDER: all three groups copy the contract default (20, 55, 90). Not real per-group values. |
| `max_das` (age cap) | `config/stages.yaml` | PLACEHOLDER (200) |
| `variety_duration_group` | `config/stages.yaml` | EMPTY: every variety falls to `medium` |
| Disease weights | `config/context_prior.csv` | UNIFORM: every weight is 1 (120 rows = 10 diseases x 4 stages x 3 seasons). B replaces them. |
| `weight_floor` | `config/stages.yaml` | 0.001, an engine setting rather than agronomy |

## Questions for B

1. Which KAU POP page gives the growth stages (and their DAS) by variety duration group, short / medium / long?
2. Which varieties belong to each duration group? Today every variety maps to `medium`.
3. What are the season month ranges (virippu, mundakan, puncha) per the POP? A passes `season` in, but we should confirm A's calendar rules match.
4. What is the longest crop age (DAS) we should accept before `SowingDateTooOld`?
5. When can real disease-by-stage-by-season weights arrive, and in what shape? The contract's open question C9 proposes a level word plus `evidence_ref`. C1 currently reads a numeric `weight`.
