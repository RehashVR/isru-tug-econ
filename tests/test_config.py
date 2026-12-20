"""Tests for isru_tug_econ configuration and propellant constants."""

from __future__ import annotations

import copy
import pathlib

import pytest
import yaml
from pydantic import ValidationError

from isru_tug_econ.config import SimConfig
from isru_tug_econ.constants import PROPELLANTS

CONFIG_PATH = (
    pathlib.Path(__file__).resolve().parent.parent / "configs" / "default_cislunar_isru.yaml"
)


def load_base() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def apply_update(base: dict, updates: dict) -> dict:
    """Deep-merge ``updates`` (one level) into a copy of ``base``."""
    data = copy.deepcopy(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key].update(value)
        else:
            data[key] = value
    return data


def test_default_yaml_loads_via_from_yaml():
    config = SimConfig.from_yaml(CONFIG_PATH)

    assert config.mission_name == "default_cislunar_isru"
    assert config.route.name == "LLO/EML-1 to LEO/GEO depot"
    assert config.route.outbound_dv_m_s == 2400.0
    assert config.route.return_dv_m_s == 2400.0
    assert config.route.trip_duration_days == 14.0
    assert config.route.round_trip_turnaround_days == 10.0

    assert config.tug.propellant == "lox_lh2"
    assert config.tug.dry_mass_kg == 4000.0
    assert config.tug.propellant_capacity_kg == 20000.0
    assert config.tug.cargo_capacity_kg == 10000.0
    assert config.tug.max_trips_per_year == 12

    assert config.isru_plant.plant_capex_usd == 150_000_000.0
    assert config.isru_plant.plant_annual_opex_usd == 15_000_000.0
    assert config.isru_plant.annual_production_capacity_kg == 100_000.0
    assert config.isru_plant.local_delivery_overhead_usd_kg == 50.0

    assert config.economics.earth_launch_cost_usd_kg == 4000.0
    assert config.economics.annual_demand_kg == 50_000.0
    assert config.economics.discount_rate == 0.10
    assert config.economics.horizon_years == 10
    assert config.economics.launch_cost_inflation_pct == 0.0


def test_propellants_contain_expected_keys_with_positive_isp():
    assert set(PROPELLANTS) == {"lox_lh2", "xenon", "water_storable"}
    for spec in PROPELLANTS.values():
        assert spec.isp_s > 0.0


@pytest.mark.parametrize(
    "updates,error_match",
    [
        ({"tug": {"dry_mass_kg": -100.0}}, "dry_mass_kg"),
        ({"tug": {"propellant": "not_a_propellant"}}, "Unknown propellant"),
        ({"economics": {"discount_rate": 1.0}}, "discount_rate"),
        ({"economics": {"horizon_years": 0}}, "horizon_years"),
    ],
)
def test_invalid_values_raise_validation_error(updates, error_match):
    data = apply_update(load_base(), updates)
    with pytest.raises(ValidationError, match=error_match):
        SimConfig.model_validate(data)


def test_extra_unknown_keys_raise_validation_error():
    data = apply_update(load_base(), {"bogus_top_key": 1})
    with pytest.raises(ValidationError):
        SimConfig.model_validate(data)
