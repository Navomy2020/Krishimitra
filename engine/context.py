"""C1: context prior pi_ctx(d | stage, season) from the sowing date.

Types and names follow docs/contracts/engine_interface.py.  No agronomy number
lives here: stage bounds, the age cap, the floor and the variety map are read
from engine/config/stages.yaml, and weights from engine/config/context_prior.csv.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any, get_args

from engine_interface import Context, DiseaseId, EngineError, Season, Stage

CONFIG_DIR = Path(__file__).resolve().parent / "config"
CLASS_NAMES_PATH = (
    Path(__file__).resolve().parents[1] / "disease_classifier_v1" / "class_names.json"
)

SEASONS: tuple[str, ...] = get_args(Season)
STAGES: tuple[str, ...] = get_args(
    Stage
)  # seedling, vegetative, reproductive, ripening

# (disease_id, stage, season) -> weight
PriorTable = dict[tuple[str, str, str], float]


# --------------------------------------------------------------------------
# Errors.  Each is an EngineError and also a ValueError, because the contract
# says growth_stage() raises ValueError for today < sowing_date.
# --------------------------------------------------------------------------
class SowingDateInFuture(EngineError, ValueError):
    """today is before the sowing date."""


class SowingDateTooOld(EngineError, ValueError):
    """Days after sowing exceed ``max_das`` in the config."""


class UnknownSeason(EngineError, ValueError):
    """ctx.season is not one of virippu / mundakan / puncha."""


class UnknownDisease(EngineError, ValueError):
    """The prior table names a disease that is not a known class."""


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def _parse_scalar(text: str) -> Any:
    if text == "{}":
        return {}
    for cast in (int, float):
        try:
            return cast(text)
        except ValueError:
            pass
    return text.strip("'\"")


def parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the YAML subset used by stages.yaml (stdlib only, no PyYAML).

    Supports nested ``key: value`` maps by indentation, ``#`` comments, int and
    float scalars, and ``{}`` for an empty map.  Anything else is rejected.
    """
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if "\t" in line or ":" not in line:
            raise ValueError(f"line {number}: unsupported YAML: {raw!r}")
        indent = len(line) - len(line.lstrip(" "))
        key, _, value = line.strip().partition(":")
        value = value.strip()
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if value:
            parent[key] = _parse_scalar(value)
        else:
            child: dict[str, Any] = {}
            parent[key] = child
            stack.append((indent, child))
    return root


def load_stages_config(path: Path | None = None) -> dict[str, Any]:
    """Read and validate stages.yaml."""
    cfg = parse_simple_yaml((path or CONFIG_DIR / "stages.yaml").read_text("utf-8"))
    bounds = cfg["stage_upper_bounds_das"]
    for group, b in bounds.items():
        values = [b[s] for s in STAGES[:-1]]
        if values != sorted(set(values)) or values[0] < 0:
            raise ValueError(f"stage bounds for '{group}' must be increasing: {values}")
    if cfg["default_duration_group"] not in bounds:
        raise ValueError("default_duration_group is not in stage_upper_bounds_das")
    if not 0 < cfg["weight_floor"] < 1:
        raise ValueError("weight_floor must be in (0, 1)")
    return cfg


def load_disease_ids(path: Path | None = None) -> list[DiseaseId]:
    """Class names, from disease_classifier_v1/class_names.json."""
    return list(json.loads((path or CLASS_NAMES_PATH).read_text("utf-8")))


def load_context_table(path: Path | None = None) -> PriorTable:
    """Read context_prior.csv (disease_id, stage, season, weight)."""
    table: PriorTable = {}
    with (path or CONFIG_DIR / "context_prior.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        for row in csv.DictReader(f):
            key = (row["disease_id"], row["stage"], row["season"])
            if row["stage"] not in STAGES or row["season"] not in SEASONS:
                raise ValueError(f"bad stage/season in context_prior.csv: {key}")
            if key in table:
                raise ValueError(f"duplicate row in context_prior.csv: {key}")
            weight = float(row["weight"])
            if weight < 0:
                raise ValueError(f"negative weight in context_prior.csv: {key}")
            table[key] = weight
    return table


# --------------------------------------------------------------------------
# Logic
# --------------------------------------------------------------------------
def days_after_sowing(sowing_date: date, today: date) -> int:
    """Whole days from sowing to today.  Raises SowingDateInFuture if today < sowing."""
    if today < sowing_date:
        raise SowingDateInFuture(f"sowing date {sowing_date} is after today {today}")
    return (today - sowing_date).days


def duration_group_for(variety: str | None, stages_cfg: dict[str, Any]) -> str:
    """Variety -> short / medium / long; unknown or missing variety -> the default."""
    if variety:
        mapping = {
            k.lower(): v for k, v in stages_cfg["variety_duration_group"].items()
        }
        return mapping.get(
            variety.strip().lower(), stages_cfg["default_duration_group"]
        )
    return stages_cfg["default_duration_group"]


def crop_stage(das: int, duration_group: str, stages_cfg: dict[str, Any]) -> Stage:
    """Stage from days after sowing.  Bounds are inclusive upper limits, as in the
    contract's growth_stage(): das <= b0 seedling, <= b1 vegetative, <= b2
    reproductive, else ripening."""
    try:
        bounds = stages_cfg["stage_upper_bounds_das"][duration_group]
    except KeyError:
        raise ValueError(f"unknown duration group: {duration_group!r}") from None
    for stage in STAGES[:-1]:
        if das <= bounds[stage]:
            return stage  # type: ignore[return-value]
    return "ripening"


def context_prior(
    ctx: Context,
    table: PriorTable,
    stages_cfg: dict[str, Any],
    diseases: Sequence[DiseaseId] | None = None,
) -> dict[DiseaseId, float]:
    """pi_ctx(d | stage, season): one probability per disease, summing to 1.

    ``ctx.season`` is used as given.  A disease with no row for the field's
    stage and season gets ``weight_floor``; a weight below the floor is raised
    to it, so every value is > 0.  ``diseases`` defaults to class_names.json.
    """
    ids = list(diseases) if diseases is not None else load_disease_ids()
    if ctx.season not in SEASONS:
        raise UnknownSeason(f"unknown season: {ctx.season!r}")
    known = set(ids)
    for disease, _, _ in table:
        if disease not in known:
            raise UnknownDisease(f"unknown disease in table: {disease!r}")

    das = days_after_sowing(ctx.sowing_date, ctx.today)
    if das > stages_cfg["max_das"]:
        raise SowingDateTooOld(
            f"{das} days after sowing exceeds max {stages_cfg['max_das']}"
        )

    stage = crop_stage(das, duration_group_for(ctx.variety, stages_cfg), stages_cfg)
    floor = float(stages_cfg["weight_floor"])
    raw = {d: max(table.get((d, stage, ctx.season), floor), floor) for d in ids}
    total = sum(raw.values())
    return {d: w / total for d, w in raw.items()}
