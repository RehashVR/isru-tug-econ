"""Pydantic v2 configuration models for isru-tug-econ simulations.

Units
-----
- Mass: kg
- Velocity / delta-v: m/s
- Specific impulse: s
- Time: days (trip durations) or years (horizon)
- Money: USD (totals) or USD/kg (unit costs) or USD/year (opex)
- Boiloff: fraction of remaining propellant per day (1/day)
- Discount rate: dimensionless fraction (e.g. 0.10 = 10%)
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import PROPELLANTS


class RouteConfig(BaseModel):
    """Mission route: delta-v budget and timing per leg.

    Parameters
    ----------
    name:
        Human-readable route label.
    outbound_dv_m_s:
        Outbound delta-v, m/s (> 0).
    return_dv_m_s:
        Return delta-v, m/s (> 0).
    trip_duration_days:
        Duration of a single round trip, days (> 0).
    round_trip_turnaround_days:
        Ground turnaround between round trips, days (>= 0, default 10.0).
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    outbound_dv_m_s: float = Field(gt=0)
    return_dv_m_s: float = Field(gt=0)
    trip_duration_days: float = Field(gt=0)
    round_trip_turnaround_days: float = Field(ge=0, default=10.0)


class TugConfig(BaseModel):
    """Tug vehicle, propulsion and per-unit economics.

    Parameters
    ----------
    propellant:
        Canonical propellant key; must exist in PROPELLANTS.
    dry_mass_kg:
        Tug dry mass, kg (> 0).
    propellant_capacity_kg:
        Propellant tank capacity, kg (> 0).
    cargo_capacity_kg:
        Cargo capacity, kg (> 0).
    isp_override_s:
        Optional specific impulse override, s (> 0 when set). Defaults to the
        PROPELLANTS value for the chosen propellant.
    max_trips_per_year:
        Maximum round trips per year, int (> 0, default 12).
    tug_unit_capex_usd:
        Per-unit tug purchase cost, USD (>= 0).
    tug_annual_opex_usd:
        Per-unit tug annual operating cost, USD/year (>= 0).
    """

    model_config = ConfigDict(extra="forbid")

    propellant: str
    dry_mass_kg: float = Field(gt=0)
    propellant_capacity_kg: float = Field(gt=0)
    cargo_capacity_kg: float = Field(gt=0)
    isp_override_s: float | None = Field(gt=0, default=None)
    max_trips_per_year: int = Field(gt=0, default=12)
    tug_unit_capex_usd: float = Field(ge=0)
    tug_annual_opex_usd: float = Field(ge=0)

    @field_validator("propellant")
    @classmethod
    def _validate_propellant(cls, value: str) -> str:
        if value not in PROPELLANTS:
            raise ValueError(
                f"Unknown propellant '{value}'; expected one of {sorted(PROPELLANTS)}"
            )
        return value


class IsruPlantConfig(BaseModel):
    """ISRU propellant production plant capital and operating economics.

    Parameters
    ----------
    plant_capex_usd:
        Plant capital cost, USD (>= 0).
    plant_annual_opex_usd:
        Plant annual operating cost, USD/year (>= 0).
    annual_production_capacity_kg:
        Plant annual production capacity, kg/year (> 0).
    local_delivery_overhead_usd_kg:
        Local delivery overhead, USD/kg (>= 0, default 50.0).
    """

    model_config = ConfigDict(extra="forbid")

    plant_capex_usd: float = Field(ge=0)
    plant_annual_opex_usd: float = Field(ge=0)
    annual_production_capacity_kg: float = Field(gt=0)
    local_delivery_overhead_usd_kg: float = Field(ge=0, default=50.0)


class EconomicsConfig(BaseModel):
    """Mission economics and demand assumptions.

    Parameters
    ----------
    earth_launch_cost_usd_kg:
        Earth launch / delivery reference cost, USD/kg to LEO/cislunar (> 0).
    annual_demand_kg:
        Annual propellant demand, kg/year (> 0).
    discount_rate:
        Annual discount rate, dimensionless fraction (>= 0, < 1, default 0.10).
    horizon_years:
        Analysis horizon, years, int (> 0, default 10).
    launch_cost_inflation_pct:
        Annual launch cost inflation, percent (default 0.0).
    """

    model_config = ConfigDict(extra="forbid")

    earth_launch_cost_usd_kg: float = Field(gt=0)
    annual_demand_kg: float = Field(gt=0)
    discount_rate: float = Field(ge=0, lt=1, default=0.10)
    horizon_years: int = Field(gt=0, default=10)
    launch_cost_inflation_pct: float = Field(default=0.0)


class SimConfig(BaseModel):
    """Complete simulation configuration: route, tug, ISRU plant, economics.

    Parameters
    ----------
    mission_name:
        Scenario name.
    route:
        Route configuration.
    tug:
        Tug configuration.
    isru_plant:
        ISRU plant configuration.
    economics:
        Economics configuration.
    """

    model_config = ConfigDict(extra="forbid")

    mission_name: str
    route: RouteConfig
    tug: TugConfig
    isru_plant: IsruPlantConfig
    economics: EconomicsConfig

    @classmethod
    def from_yaml(cls, path: str | Path) -> SimConfig:
        """Load a scenario from a YAML file.

        Parameters
        ----------
        path:
            Path to a YAML file whose top-level keys match the SimConfig fields.

        Returns
        -------
        SimConfig
            Validated simulation configuration.
        """
        with open(path, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        return cls.model_validate(data)


__all__ = [
    "EconomicsConfig",
    "IsruPlantConfig",
    "RouteConfig",
    "SimConfig",
    "TugConfig",
]
