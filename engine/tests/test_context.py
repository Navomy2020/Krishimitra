"""C1 tests: context prior from the sowing date."""

from __future__ import annotations

import copy
import csv
import json
from datetime import date, timedelta

import pytest
from engine_interface import Context, EngineError

from engine.context import (
    CLASS_NAMES_PATH,
    CONFIG_DIR,
    SEASONS,
    STAGES,
    SowingDateInFuture,
    SowingDateTooOld,
    UnknownDisease,
    UnknownSeason,
    context_prior,
    crop_stage,
    days_after_sowing,
    duration_group_for,
    load_context_table,
    load_disease_ids,
    load_stages_config,
)

SOWN = date(2026, 6, 15)
CFG = load_stages_config()
DISEASES = load_disease_ids()
UNIFORM = load_context_table()
FLOOR = CFG["weight_floor"]


def ctx_at(das: int, season: str = "virippu", variety: str | None = None) -> Context:
    return Context(
        sowing_date=SOWN,
        season=season,  # type: ignore[arg-type]
        variety=variety,
        today=SOWN + timedelta(days=das),
    )


def first_bounds(group: str = "medium") -> tuple[int, int, int]:
    b = CFG["stage_upper_bounds_das"][group]
    return b["seedling"], b["vegetative"], b["reproductive"]


def stage_of(das: int) -> str:
    return crop_stage(das, "medium", CFG)


# ---- distribution properties ------------------------------------------------
def test_sums_to_one_and_positive():
    out = context_prior(ctx_at(30), UNIFORM, CFG)
    assert sum(out.values()) == pytest.approx(1.0, abs=1e-9)
    assert all(v > 0 for v in out.values())


def test_uniform_table_gives_uniform_output():
    out = context_prior(ctx_at(30), UNIFORM, CFG)
    assert set(out) == set(DISEASES)
    for v in out.values():
        assert v == pytest.approx(1 / 10, abs=1e-12)


def test_non_uniform_table_moves_output_in_expected_direction():
    stage = stage_of(30)
    table = dict(UNIFORM)
    table[("blast", stage, "virippu")] = 5.0
    table[("hispa", stage, "virippu")] = 0.2
    out = context_prior(ctx_at(30), table, CFG)
    assert out["blast"] > 1 / 10 > out["hispa"]
    assert out["blast"] == max(out.values())
    assert out["hispa"] == min(out.values())
    assert sum(out.values()) == pytest.approx(1.0, abs=1e-9)


def test_other_season_rows_do_not_leak_in():
    stage = stage_of(30)
    table = dict(UNIFORM)
    table[("blast", stage, "puncha")] = 50.0
    out = context_prior(ctx_at(30, season="virippu"), table, CFG)
    assert out["blast"] == pytest.approx(1 / 10, abs=1e-12)


def test_missing_disease_gets_floor_not_zero():
    stage = stage_of(30)
    table = {("blast", stage, "virippu"): 1.0}
    out = context_prior(ctx_at(30), table, CFG)
    total = 1.0 + 9 * FLOOR
    assert out["brown_spot"] == pytest.approx(FLOOR / total, rel=1e-9)
    assert out["brown_spot"] > 0
    assert out["blast"] == pytest.approx(1.0 / total, rel=1e-9)


def test_empty_table_is_uniform():
    out = context_prior(ctx_at(30), {}, CFG)
    for v in out.values():
        assert v == pytest.approx(1 / 10, abs=1e-12)


def test_deterministic():
    a = context_prior(ctx_at(47), UNIFORM, CFG)
    b = context_prior(ctx_at(47), UNIFORM, CFG)
    assert a == b
    assert list(a) == list(b)


# ---- stages -------------------------------------------------------------------
def test_stage_names_are_the_contracts():
    assert STAGES == ("seedling", "vegetative", "reproductive", "ripening")
    for group in CFG["stage_upper_bounds_das"].values():
        assert set(group) == set(STAGES[:-1])


def test_stage_boundaries():
    """Bounds are inclusive upper limits (contract growth_stage: d <= b0 -> seedling),
    so the first day of the next stage is bound + 1."""
    b0, b1, b2 = first_bounds()
    assert stage_of(0) == "seedling"
    assert stage_of(b0) == "seedling"
    assert stage_of(b0 + 1) == "vegetative"
    assert stage_of(b1) == "vegetative"
    assert stage_of(b1 + 1) == "reproductive"
    assert stage_of(b2) == "reproductive"
    assert stage_of(b2 + 1) == "ripening"


def test_unknown_duration_group_rejected():
    with pytest.raises(ValueError):
        crop_stage(10, "extra_long", CFG)


def test_variety_maps_to_default_group_when_unknown_or_missing():
    default = CFG["default_duration_group"]
    assert duration_group_for(None, CFG) == default
    assert duration_group_for("SomeNewVariety", CFG) == default


def test_variety_map_is_used_when_configured():
    cfg = copy.deepcopy(CFG)
    cfg["variety_duration_group"] = {"Uma": "long"}
    assert duration_group_for("uma", cfg) == "long"


# ---- dates and errors ---------------------------------------------------------
def test_days_after_sowing():
    assert days_after_sowing(SOWN, SOWN) == 0
    assert days_after_sowing(SOWN, SOWN + timedelta(days=35)) == 35


def test_future_sowing_date_raises():
    with pytest.raises(SowingDateInFuture):
        context_prior(ctx_at(-1), UNIFORM, CFG)
    with pytest.raises(SowingDateInFuture):
        days_after_sowing(SOWN, SOWN - timedelta(days=1))


def test_future_error_is_engine_error_and_value_error():
    with pytest.raises(EngineError):
        context_prior(ctx_at(-1), UNIFORM, CFG)
    with pytest.raises(ValueError):
        context_prior(ctx_at(-1), UNIFORM, CFG)


def test_too_old_sowing_date_raises_only_past_max():
    max_das = CFG["max_das"]
    context_prior(ctx_at(max_das), UNIFORM, CFG)  # exactly at the cap is fine
    with pytest.raises(SowingDateTooOld):
        context_prior(ctx_at(max_das + 1), UNIFORM, CFG)


def test_unknown_season_raises():
    with pytest.raises(UnknownSeason):
        context_prior(ctx_at(30, season="monsoon"), UNIFORM, CFG)


def test_unknown_disease_in_table_raises():
    table = dict(UNIFORM)
    table[("not_a_disease", "seedling", "virippu")] = 1.0
    with pytest.raises(UnknownDisease):
        context_prior(ctx_at(30), table, CFG)


# ---- shipped data -------------------------------------------------------------
def test_disease_ids_match_class_names_json_exactly():
    expected = json.loads(CLASS_NAMES_PATH.read_text("utf-8"))
    assert load_disease_ids() == expected
    assert len(expected) == 10
    with (CONFIG_DIR / "context_prior.csv").open(newline="", encoding="utf-8") as f:
        csv_ids = {row["disease_id"] for row in csv.DictReader(f)}
    assert csv_ids == set(expected)


def test_shipped_table_is_complete_and_uniform():
    assert len(UNIFORM) == len(DISEASES) * len(STAGES) * len(SEASONS)
    assert set(UNIFORM.values()) == {1.0}
