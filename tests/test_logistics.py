"""Unit tests for the annual tug logistics module."""

from __future__ import annotations

import math
import pathlib

from isru_tug_econ.config import (
    EconomicsConfig,
    IsruPlantConfig,
    RouteConfig,
    SimConfig,
    TugConfig,
)
from isru_tug_econ.constants import DAYS_PER_YEAR
from isru_tug_econ.logistics import LogisticsSummary, compute_logistics
from isru_tug_econ.propulsion import compute_trip_mass_budget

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
        "annual_production_capacity_kg": 100000.0,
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


def test_cycle_time_and_trips_honor_schedule_and_cap():
    route = make_route(trip_duration_days=14.0, round_trip_turnaround_days=10.0)
    tug = make_tug(max_trips_per_year=12)
    budget = compute_trip_mass_budget(route, tug)
    config = make_config(
        route, tug, make_plant(), make_economics()
    )
    summary = compute_logistics(config, budget=budget)

    expected_cycle = 2.0 * 14.0 + 10.0
    assert summary.cycle_time_days == expected_cycle
    expected_trips = min(12, math.floor(DAYS_PER_YEAR / expected_cycle))
    assert summary.trips_per_tug_per_year == expected_trips


def test_trips_respects_max_trips_per_year_cap():
    route = make_route(trip_duration_days=1.0, round_trip_turnaround_days=0.0)
    tug = make_tug(max_trips_per_year=3)
    budget = compute_trip_mass_budget(route, tug)
    config = make_config(
        route, tug, make_plant(), make_economics()
    )
    summary = compute_logistics(config, budget=budget)

    assert summary.trips_per_tug_per_year == 3


def test_fleet_and_trips_scale_monotonically_with_demand():
    route = make_route()
    tug = make_tug()
    plant = make_plant(annual_production_capacity_kg=1_000_000_000.0)

    summaries = []
    for demand in (10000.0, 20000.0, 40000.0):
        economics = make_economics(annual_demand_kg=demand)
        config = make_config(route, tug, plant, economics)
        summaries.append(compute_logistics(config))

    trips = [s.total_annual_trips for s in summaries]
    fleets = [s.tug_fleet_size for s in summaries]
    # "Scale monotonically" means non-decreasing with demand.
    assert trips == sorted(trips)
    assert fleets == sorted(fleets)


def test_plant_capacity_flips_insufficient_when_demand_too_high():
    route = make_route()
    tug = make_tug()
    plant = make_plant(annual_production_capacity_kg=1000.0)
    economics = make_economics(annual_demand_kg=50000.0)
    config = make_config(route, tug, plant, economics)
    summary = compute_logistics(config)

    assert summary.is_plant_capacity_sufficient is False
    assert summary.is_feasible is False
    assert summary.plant_utilization > 1.0


def test_infeasible_budget_returns_clean_infeasible_summary():
    route = make_route()
    tug = make_tug(propellant_capacity_kg=1.0)
    budget = compute_trip_mass_budget(route, tug)

    assert budget.is_feasible is False
    assert budget.deliverable_cargo_kg == 0.0

    config = make_config(
        route, tug, make_plant(), make_economics()
    )
    summary = compute_logistics(config, budget=budget)

    assert summary.is_feasible is False
    assert summary.tug_fleet_size == 0
    assert summary.total_annual_trips == 0
    assert summary.annual_propellant_consumed_kg == 0.0
    assert summary.propellant_per_trip_kg == 0.0
    assert summary.earth_launch_mass_multiplier == 1.0


def test_baseline_yaml_computes_finite_consistent_metrics():
    config = SimConfig.from_yaml(CONFIG_PATH)
    summary = compute_logistics(config)

    assert summary.is_feasible is True
    assert summary.tug_fleet_size >= 1
    assert summary.total_annual_trips >= 1
    assert summary.deliverable_cargo_per_trip_kg > 0.0
    assert summary.annual_propellant_consumed_kg > 0.0
    assert summary.plant_utilization > 0.0
    assert summary.earth_launch_mass_multiplier >= 1.0
    assert summary.cycle_time_days == 2.0 * 14.0 + 10.0
    assert summary.annual_capacity_per_tug_kg >= 0.0

    for field in (
        "cycle_time_days",
        "deliverable_cargo_per_trip_kg",
        "annual_capacity_per_tug_kg",
        "propellant_per_trip_kg",
        "annual_propellant_consumed_kg",
        "plant_utilization",
        "propellant_to_cargo_ratio",
        "earth_launch_mass_multiplier",
    ):
        value = getattr(summary, field)
        assert isinstance(value, float)
        assert math.isfinite(value)

    assert isinstance(summary, LogisticsSummary)
