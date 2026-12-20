"""Unit tests for the propulsion mass-budget module."""

from __future__ import annotations

import math
import pathlib

import pytest

from isru_tug_econ.config import RouteConfig, SimConfig, TugConfig
from isru_tug_econ.constants import PROPELLANTS, STD_GRAVITY_M_S2
from isru_tug_econ.propulsion import (
    TugTripMassBudget,
    apply_boiloff,
    compute_trip_mass_budget,
    effective_isp_s,
    required_propellant_kg,
)

CONFIG_PATH = (
    pathlib.Path(__file__).resolve().parent.parent / "configs" / "default_cislunar_isru.yaml"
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


def test_required_propellant_kg_hand_calculation():
    dry = 1000.0
    dv = 2400.0
    isp = 450.0
    expected = dry * (math.exp(dv / (isp * STD_GRAVITY_M_S2)) - 1.0)
    assert required_propellant_kg(dry, dv, isp) == pytest.approx(expected, rel=1e-12)


def test_required_propellant_kg_zero_dv_is_zero():
    assert required_propellant_kg(1000.0, 0.0, 450.0) == 0.0


@pytest.mark.parametrize(
    "dry,dv,isp",
    [
        (0.0, 100.0, 450.0),
        (-1.0, 100.0, 450.0),
        (1000.0, 100.0, 0.0),
        (1000.0, 100.0, -10.0),
        (1000.0, -1.0, 450.0),
    ],
)
def test_required_propellant_kg_rejects_invalid_inputs(dry, dv, isp):
    with pytest.raises(ValueError):
        required_propellant_kg(dry, dv, isp)


def test_apply_boiloff_zero_loss_non_cryogenic_and_zero_duration():
    assert apply_boiloff(1000.0, 0.0, 14.0) == (1000.0, 0.0)
    assert apply_boiloff(1000.0, 0.0015, 0.0) == (1000.0, 0.0)


def test_apply_boiloff_loss_strictly_increases_with_duration():
    _, loss_short = apply_boiloff(1000.0, 0.0015, 7.0)
    _, loss_long = apply_boiloff(1000.0, 0.0015, 14.0)
    assert 0.0 < loss_short < loss_long


def test_apply_boiloff_hand_calculation():
    prop = 1000.0
    rate = 0.0015
    days = 14.0
    surv = (1.0 - rate) ** days
    expected_loaded = prop / surv
    expected_loss = expected_loaded - prop
    loaded, loss = apply_boiloff(prop, rate, days)
    assert loaded == pytest.approx(expected_loaded, rel=1e-12)
    assert loss == pytest.approx(expected_loss, rel=1e-12)


@pytest.mark.parametrize(
    "prop,rate,dur",
    [
        (-1.0, 0.0015, 14.0),
        (1000.0, -0.1, 14.0),
        (1000.0, 1.0, 14.0),
        (1000.0, 1.5, 14.0),
        (1000.0, 0.0015, -1.0),
    ],
)
def test_apply_boiloff_rejects_invalid_bounds(prop, rate, dur):
    with pytest.raises(ValueError):
        apply_boiloff(prop, rate, dur)


def test_effective_isp_s_respects_override():
    tug = make_tug(propellant="lox_lh2", isp_override_s=350.0)
    assert effective_isp_s(tug) == 350.0


def test_effective_isp_s_falls_back_to_propellant():
    tug = make_tug(propellant="xenon", isp_override_s=None)
    assert effective_isp_s(tug) == PROPELLANTS["xenon"].isp_s


def test_higher_isp_strictly_reduces_total_prop():
    route = make_route()
    tug_low = make_tug(propellant="water_storable")  # isp 310
    tug_high = make_tug(propellant="lox_lh2")  # isp 450
    b_low = compute_trip_mass_budget(route, tug_low)
    b_high = compute_trip_mass_budget(route, tug_high)
    assert b_high.total_prop_required_kg < b_low.total_prop_required_kg


def test_higher_outbound_dv_strictly_increases_total_prop():
    tug = make_tug()
    route_low = make_route(outbound_dv_m_s=2000.0)
    route_high = make_route(outbound_dv_m_s=3000.0)
    assert (
        compute_trip_mass_budget(route_high, tug).total_prop_required_kg
        > compute_trip_mass_budget(route_low, tug).total_prop_required_kg
    )


def test_higher_cargo_strictly_increases_total_prop():
    route = make_route()
    tug = make_tug()
    b_low = compute_trip_mass_budget(route, tug, cargo_kg=0.0)
    b_high = compute_trip_mass_budget(route, tug, cargo_kg=5000.0)
    assert b_high.total_prop_required_kg > b_low.total_prop_required_kg


def test_constrained_capacity_reduces_deliverable_below_cargo_capacity():
    route = make_route()
    tug = make_tug(propellant_capacity_kg=12000.0)
    budget = compute_trip_mass_budget(route, tug)
    assert budget.is_feasible
    assert 0.0 < budget.deliverable_cargo_kg < tug.cargo_capacity_kg


def test_empty_return_exceeds_capacity_marks_infeasible():
    route = make_route()
    tug = make_tug(propellant_capacity_kg=1.0)
    budget = compute_trip_mass_budget(route, tug)
    assert budget.deliverable_cargo_kg == 0.0
    assert budget.is_feasible is False


def test_baseline_yaml_runs_cleanly_with_finite_positive_mass_numbers():
    config = SimConfig.from_yaml(CONFIG_PATH)
    budget = compute_trip_mass_budget(config.route, config.tug)

    assert budget.is_feasible
    assert budget.deliverable_cargo_kg > 0.0
    assert budget.total_prop_required_kg > 0.0
    assert budget.exhaust_velocity_m_s > 0.0
    assert budget.prop_utilization >= 0.0
    assert 0.0 <= budget.boiloff_fraction_one_way < 1.0

    for field in (
        "isp_s",
        "exhaust_velocity_m_s",
        "boiloff_fraction_one_way",
        "outbound_prop_required_kg",
        "return_prop_required_kg",
        "boiloff_loss_kg",
        "total_prop_required_kg",
        "deliverable_cargo_kg",
        "prop_utilization",
    ):
        value = getattr(budget, field)
        assert isinstance(value, float)
        assert math.isfinite(value)

    assert isinstance(budget, TugTripMassBudget)
