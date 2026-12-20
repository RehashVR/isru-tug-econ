"""Unit tests for the techno-economic model."""

from __future__ import annotations

import math
import pathlib

import pytest

from isru_tug_econ.config import (
    EconomicsConfig,
    IsruPlantConfig,
    RouteConfig,
    SimConfig,
    TugConfig,
)
from isru_tug_econ.constants import PROPELLANTS
from isru_tug_econ.economics import (
    EconomicsSummary,
    capital_recovery_factor,
    compute_economics,
)
from isru_tug_econ.logistics import compute_logistics

CONFIG_PATH = (
    pathlib.Path(__file__).resolve().parent.parent / "configs" / "default_cislunar_isru.yaml"
)


def make_config(route, tug, plant, economics) -> SimConfig:
    return SimConfig(
        mission_name="t",
        route=route,
        tug=tug,
        isru_plant=plant,
        economics=economics,
    )


def make_tug(**overrides) -> TugConfig:
    base = {
        "propellant": "lox_lh2",
        "dry_mass_kg": 4000.0,
        "propellant_capacity_kg": 20000.0,
        "cargo_capacity_kg": 10000.0,
        "tug_unit_capex_usd": 0.0,
        "tug_annual_opex_usd": 0.0,
    }
    base.update(overrides)
    return TugConfig(**base)


def make_route(**overrides) -> RouteConfig:
    base = {
        "name": "test",
        "outbound_dv_m_s": 2400.0,
        "return_dv_m_s": 2400.0,
        "trip_duration_days": 14.0,
    }
    base.update(overrides)
    return RouteConfig(**base)


def make_plant(**overrides) -> IsruPlantConfig:
    base = {
        "plant_capex_usd": 0.0,
        "plant_annual_opex_usd": 0.0,
        "annual_production_capacity_kg": 1_000_000_000.0,
        "local_delivery_overhead_usd_kg": 50.0,
    }
    base.update(overrides)
    return IsruPlantConfig(**base)


def make_economics(**overrides) -> EconomicsConfig:
    base = {
        "earth_launch_cost_usd_kg": 4000.0,
        "annual_demand_kg": 50000.0,
        "discount_rate": 0.10,
        "horizon_years": 10,
        "launch_cost_inflation_pct": 0.0,
    }
    base.update(overrides)
    return EconomicsConfig(**base)


def test_capital_recovery_factor_zero_rate():
    assert capital_recovery_factor(0.0, 10) == 0.1


def test_capital_recovery_factor_positive_rate():
    r = 0.10
    n = 10
    expected = r * (1.0 + r) ** n / ((1.0 + r) ** n - 1.0)
    assert capital_recovery_factor(r, n) == pytest.approx(expected, rel=1e-12)


@pytest.mark.parametrize("rate,horizon", [(-0.1, 10), (0.1, 0), (0.1, -1)])
def test_capital_recovery_factor_rejects_invalid(rate, horizon):
    import pytest

    with pytest.raises(ValueError):
        capital_recovery_factor(rate, horizon)


def test_higher_launch_cost_increases_npv_and_savings_pct():
    route = make_route()
    tug = make_tug()
    plant = make_plant()
    low = make_config(route, tug, plant, make_economics(earth_launch_cost_usd_kg=2000.0))
    high = make_config(
        route, tug, plant, make_economics(earth_launch_cost_usd_kg=6000.0)
    )
    e_low = compute_economics(low)
    e_high = compute_economics(high)
    assert e_high.npv_savings_usd > e_low.npv_savings_usd
    assert e_high.cost_savings_pct > e_low.cost_savings_pct


def test_breakeven_launch_cost_yields_zero_npv():
    route = make_route()
    tug = make_tug()
    plant = make_plant()
    economics = make_economics(launch_cost_inflation_pct=0.0)
    config = make_config(route, tug, plant, economics)
    base = compute_economics(config)

    # With zero inflation, breakeven launch cost = isru levelized - commodity.
    _ = PROPELLANTS[tug.propellant].earth_commodity_cost_usd_kg
    breakeven = base.breakeven_launch_cost_usd_kg
    assert breakeven > 0.0

    at_breakeven = make_config(
        route,
        tug,
        plant,
        make_economics(earth_launch_cost_usd_kg=breakeven, launch_cost_inflation_pct=0.0),
    )
    at_be = compute_economics(at_breakeven)
    assert at_be.npv_savings_usd == pytest.approx(0.0, abs=1.0)


def test_infeasible_logistics_returns_clean_infeasible_summary():
    route = make_route()
    tug = make_tug(propellant_capacity_kg=1.0)  # infeasible even empty
    plant = make_plant()
    economics = make_economics()
    config = make_config(route, tug, plant, economics)

    logistics = compute_logistics(config)
    assert logistics.is_feasible is False

    summary = compute_economics(config, logistics=logistics)
    assert summary.is_feasible is False
    assert summary.is_economically_viable is False
    assert summary.isru_delivered_cost_usd_kg == math.inf
    assert summary.cost_savings_pct == 0.0
    assert summary.simple_payback_years is None


def test_simple_payback_none_when_opex_exceeds_baseline():
    route = make_route()
    tug = make_tug()
    plant = make_plant(plant_annual_opex_usd=100_000.0)
    # Low launch/commodity cost keeps Earth baseline below opex.
    economics = make_economics(
        earth_launch_cost_usd_kg=1.0, annual_demand_kg=1000.0
    )
    config = make_config(route, tug, plant, economics)
    summary = compute_economics(config)

    assert summary.annual_net_savings_usd <= 0.0
    assert summary.simple_payback_years is None


def test_baseline_yaml_runs_cleanly_with_finite_outputs():
    config = SimConfig.from_yaml(CONFIG_PATH)
    summary = compute_economics(config)

    assert summary.is_feasible is True
    assert summary.total_capex_usd >= 0.0
    assert summary.annual_opex_usd >= 0.0
    assert summary.annual_delivery_overhead_usd >= 0.0
    assert summary.annual_earth_baseline_cost_usd > 0.0
    assert summary.earth_delivered_cost_usd_kg > 0.0
    assert math.isfinite(summary.isru_delivered_cost_usd_kg)
    assert math.isfinite(summary.earth_delivered_cost_usd_kg)
    assert math.isfinite(summary.npv_savings_usd)
    assert math.isfinite(summary.cost_savings_pct)
    assert summary.breakeven_launch_cost_usd_kg > 0.0
    assert isinstance(summary, EconomicsSummary)
