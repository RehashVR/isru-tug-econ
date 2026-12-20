"""Annual tug logistics, fleet sizing, and ISRU plant throughput.

Units
-----
- Time: days (cycle times) or years (annual rates)
- Mass: kg (cargo, propellant, annual production capacity)
- Counts: int (trips per year, fleet size, total annual trips)
- Throughput: kg/year (plant production capacity), kg/trip
- Utilization: dimensionless fraction
- Earth-launch mass multiplier: dimensionless kg Earth mass per kg delivered
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import SimConfig
from .constants import DAYS_PER_YEAR
from .propulsion import TugTripMassBudget, compute_trip_mass_budget


@dataclass(frozen=True)
class LogisticsSummary:
    """Annual logistics outcome for a tug fleet serving a propellant demand.

    Parameters
    ----------
    cycle_time_days:
        Round-trip cycle time, days
        (2.0 * route.trip_duration_days + route.round_trip_turnaround_days).
    trips_per_tug_per_year:
        Feasible trips per tug per year, int
        (min(tug.max_trips_per_year, floor(DAYS_PER_YEAR / cycle_time_days)),
        minimum 0).
    deliverable_cargo_per_trip_kg:
        Deliverable cargo per trip, kg
        (from TugTripMassBudget.deliverable_cargo_kg).
    annual_capacity_per_tug_kg:
        Annual deliverable capacity per tug, kg/year
        (trips_per_tug_per_year * deliverable_cargo_per_trip_kg).
    total_annual_trips:
        Total annual trips, int
        (ceil(annual_demand_kg / deliverable_cargo_per_trip_kg) when feasible,
        else 0).
    tug_fleet_size:
        Number of tugs required, int
        (ceil(annual_demand_kg / annual_capacity_per_tug_kg) when feasible,
        else 0).
    propellant_per_trip_kg:
        Propellant consumed per trip at the deliverable cargo, kg.
    annual_propellant_consumed_kg:
        Total propellant consumed per year, kg/year
        (total_annual_trips * propellant_per_trip_kg).
    plant_utilization:
        ISRU plant utilization, dimensionless
        (annual_propellant_consumed_kg / isru_plant.annual_production_capacity_kg).
    is_plant_capacity_sufficient:
        True if annual consumption <= plant production capacity.
    propellant_to_cargo_ratio:
        Annual propellant consumed per annual cargo delivered, dimensionless
        (0.0 when infeasible).
    earth_launch_mass_multiplier:
        Earth-launched mass per kg delivered without ISRU, dimensionless
        (1.0 + propellant_to_cargo_ratio).
    is_feasible:
        True only if the trip budget is feasible, trips_per_tug_per_year >= 1,
        and the plant has sufficient capacity.
    """

    cycle_time_days: float
    trips_per_tug_per_year: int
    deliverable_cargo_per_trip_kg: float
    annual_capacity_per_tug_kg: float
    total_annual_trips: int
    tug_fleet_size: int
    propellant_per_trip_kg: float
    annual_propellant_consumed_kg: float
    plant_utilization: float
    is_plant_capacity_sufficient: bool
    propellant_to_cargo_ratio: float
    earth_launch_mass_multiplier: float
    is_feasible: bool


def compute_logistics(
    config: SimConfig, budget: TugTripMassBudget | None = None
) -> LogisticsSummary:
    """Compute annual logistics, fleet sizing, and plant throughput.

    If ``budget`` is None it is computed from ``config.route`` and
    ``config.tug``. When the trip is infeasible (or cannot make at least one
    trip per year), returns an infeasible summary with zeroed counts and no
    division by zero.
    """
    if budget is None:
        budget = compute_trip_mass_budget(config.route, config.tug)

    route = config.route
    tug = config.tug
    plant = config.isru_plant
    economics = config.economics

    cycle_time_days = (
        2.0 * route.trip_duration_days + route.round_trip_turnaround_days
    )
    trips_per_tug_per_year = min(
        tug.max_trips_per_year,
        max(0, math.floor(DAYS_PER_YEAR / cycle_time_days)),
    )

    if (
        not budget.is_feasible
        or budget.deliverable_cargo_kg <= 0.0
        or trips_per_tug_per_year < 1
    ):
        return LogisticsSummary(
            cycle_time_days=cycle_time_days,
            trips_per_tug_per_year=trips_per_tug_per_year,
            deliverable_cargo_per_trip_kg=0.0,
            annual_capacity_per_tug_kg=0.0,
            total_annual_trips=0,
            tug_fleet_size=0,
            propellant_per_trip_kg=0.0,
            annual_propellant_consumed_kg=0.0,
            plant_utilization=0.0,
            is_plant_capacity_sufficient=True,
            propellant_to_cargo_ratio=0.0,
            earth_launch_mass_multiplier=1.0,
            is_feasible=False,
        )

    deliverable = budget.deliverable_cargo_kg
    annual_capacity_per_tug = trips_per_tug_per_year * deliverable

    total_annual_trips = math.ceil(economics.annual_demand_kg / deliverable)
    tug_fleet_size = math.ceil(
        economics.annual_demand_kg / annual_capacity_per_tug
    )

    # Propellant per trip at the actual (possibly constrained) deliverable cargo.
    budget_at_cargo = compute_trip_mass_budget(
        route, tug, cargo_kg=deliverable
    )
    propellant_per_trip = budget_at_cargo.total_prop_required_kg

    annual_consumed = total_annual_trips * propellant_per_trip
    plant_utilization = annual_consumed / plant.annual_production_capacity_kg
    is_plant_sufficient = (
        annual_consumed <= plant.annual_production_capacity_kg
    )

    propellant_to_cargo_ratio = annual_consumed / (
        total_annual_trips * deliverable
    )
    earth_launch_multiplier = 1.0 + propellant_to_cargo_ratio

    is_feasible = (
        budget.is_feasible
        and trips_per_tug_per_year >= 1
        and is_plant_sufficient
    )

    return LogisticsSummary(
        cycle_time_days=cycle_time_days,
        trips_per_tug_per_year=trips_per_tug_per_year,
        deliverable_cargo_per_trip_kg=deliverable,
        annual_capacity_per_tug_kg=annual_capacity_per_tug,
        total_annual_trips=total_annual_trips,
        tug_fleet_size=tug_fleet_size,
        propellant_per_trip_kg=propellant_per_trip,
        annual_propellant_consumed_kg=annual_consumed,
        plant_utilization=plant_utilization,
        is_plant_capacity_sufficient=is_plant_sufficient,
        propellant_to_cargo_ratio=propellant_to_cargo_ratio,
        earth_launch_mass_multiplier=earth_launch_multiplier,
        is_feasible=is_feasible,
    )


__all__ = ["LogisticsSummary", "compute_logistics"]
