"""Tsiolkovsky rocket equation, propellant boiloff, and round-trip tug mass budgeting.

Units
-----
- isp_s, exhaust_velocity_m_s: s, m/s
- Masses: kg
- Velocities / delta-v: m/s
- Time: days
- Boiloff rate: fraction of remaining propellant lost per day (1/day)
- STD_GRAVITY_M_S2: m/s^2
"""

from __future__ import annotations

from dataclasses import dataclass
from math import exp

from .config import RouteConfig, TugConfig
from .constants import PROPELLANTS, STD_GRAVITY_M_S2


@dataclass(frozen=True)
class TugTripMassBudget:
    """Mass budget for a single round-trip tug mission.

    The burn/boiloff fields are computed for ``target_cargo`` (the requested
    cargo). ``deliverable_cargo_kg`` reports what the tug can actually deliver
    within ``tug.propellant_capacity_kg``.
    """

    isp_s: float
    """Effective specific impulse used, s."""

    exhaust_velocity_m_s: float
    """Effective exhaust velocity, m/s (isp_s * STD_GRAVITY_M_S2)."""

    boiloff_fraction_one_way: float
    """Fraction of remaining propellant lost over one leg,
    1 - (1 - rate)**duration."""

    outbound_prop_required_kg: float
    """Propellant burned on the outbound burn carrying cargo + return propellant, kg."""

    return_prop_required_kg: float
    """Propellant burned on the empty return burn, kg."""

    boiloff_loss_kg: float
    """Total round-trip cryogenic boiloff loss, kg."""

    total_prop_required_kg: float
    """outbound_prop_required_kg + return_prop_required_kg + boiloff_loss_kg, kg."""

    deliverable_cargo_kg: float
    """Feasible cargo mass delivered per trip, capped at cargo capacity;
    0.0 if infeasible, kg."""

    is_feasible: bool
    """True if the tug completes the round trip within propellant capacity and
    delivers positive cargo."""

    prop_utilization: float
    """total_prop_required_kg / tug.propellant_capacity_kg."""


def effective_isp_s(tug: TugConfig) -> float:
    """Return the effective specific impulse for a tug.

    Uses ``tug.isp_override_s`` when set, otherwise the PROPELLANTS value for
    ``tug.propellant``.
    """
    if tug.isp_override_s is not None:
        return tug.isp_override_s
    return PROPELLANTS[tug.propellant].isp_s


def required_propellant_kg(dry_mass_kg: float, dv_m_s: float, isp_s: float) -> float:
    """Propellant mass for a burn via the ideal Tsiolkovsky equation.

    m_prop = dry_mass_kg * (exp(dv_m_s / (isp_s * STD_GRAVITY_M_S2)) - 1.0)

    Raises ValueError for dry_mass_kg <= 0, isp_s <= 0, or dv_m_s < 0.
    """
    if dry_mass_kg <= 0.0:
        raise ValueError("dry_mass_kg must be > 0")
    if isp_s <= 0.0:
        raise ValueError("isp_s must be > 0")
    if dv_m_s < 0.0:
        raise ValueError("dv_m_s must be >= 0")
    return dry_mass_kg * (exp(dv_m_s / (isp_s * STD_GRAVITY_M_S2)) - 1.0)


def apply_boiloff(
    prop_mass_kg: float, rate_per_day: float, duration_days: float
) -> tuple[float, float]:
    """Return (initial_loaded_kg, boiloff_loss_kg) for propellant subject to boiloff.

    surv = (1 - rate_per_day) ** duration_days
    initial_loaded_kg = prop_mass_kg / surv
    boiloff_loss_kg = initial_loaded_kg - prop_mass_kg

    If rate_per_day == 0.0 or duration_days == 0.0, returns (prop_mass_kg, 0.0).

    Raises ValueError for rate_per_day < 0 or >= 1, duration_days < 0,
    or prop_mass_kg < 0.
    """
    if prop_mass_kg < 0.0:
        raise ValueError("prop_mass_kg must be >= 0")
    if rate_per_day < 0.0 or rate_per_day >= 1.0:
        raise ValueError("rate_per_day must be in [0, 1)")
    if duration_days < 0.0:
        raise ValueError("duration_days must be >= 0")
    if rate_per_day == 0.0 or duration_days == 0.0:
        return (prop_mass_kg, 0.0)
    surv = (1.0 - rate_per_day) ** duration_days
    initial_loaded_kg = prop_mass_kg / surv
    boiloff_loss_kg = initial_loaded_kg - prop_mass_kg
    return (initial_loaded_kg, boiloff_loss_kg)


def compute_trip_mass_budget(
    route: RouteConfig, tug: TugConfig, cargo_kg: float | None = None
) -> TugTripMassBudget:
    """Compute the round-trip tug mass budget.

    Solves the mission backwards: the empty return leg first, then the outbound
    leg carrying cargo plus the return propellant. Boiloff is applied on both
    legs over ``route.trip_duration_days``.

    If the requested cargo fits within ``tug.propellant_capacity_kg`` the trip
    is feasible at that cargo. Otherwise the maximum feasible cargo is found by
    bisection on [0.0, target_cargo]; if even an empty tug exceeds capacity,
    deliverable_cargo_kg is 0.0 and is_feasible is False.
    """
    isp_s = effective_isp_s(tug)
    rate = PROPELLANTS[tug.propellant].boiloff_rate_per_day
    duration = route.trip_duration_days

    target_cargo = (
        tug.cargo_capacity_kg if cargo_kg is None else cargo_kg
    )

    boiloff_fraction_one_way = 1.0 - (1.0 - rate) ** duration

    # 1-2. Return leg (empty tug): burn prop, then boiloff on the return leg.
    return_burn_prop = required_propellant_kg(
        tug.dry_mass_kg, route.return_dv_m_s, isp_s
    )
    return_loaded_kg, return_boiloff = apply_boiloff(
        return_burn_prop, rate, duration
    )

    # 3-5. Outbound leg carrying cargo + return propellant.
    m_out_final = tug.dry_mass_kg + return_loaded_kg + target_cargo
    outbound_burn_prop = required_propellant_kg(
        m_out_final, route.outbound_dv_m_s, isp_s
    )
    _outbound_loaded_kg, outbound_boiloff = apply_boiloff(
        outbound_burn_prop, rate, duration
    )

    outbound_prop_required_kg = outbound_burn_prop
    return_prop_required_kg = return_burn_prop
    boiloff_loss_kg = outbound_boiloff + return_boiloff
    total_prop_required_kg = (
        outbound_prop_required_kg + return_prop_required_kg + boiloff_loss_kg
    )
    prop_utilization = total_prop_required_kg / tug.propellant_capacity_kg

    capacity = tug.propellant_capacity_kg
    cargo_capacity = tug.cargo_capacity_kg

    def total_at_cargo(cargo: float) -> float:
        m_out = tug.dry_mass_kg + return_loaded_kg + cargo
        out_burn = required_propellant_kg(m_out, route.outbound_dv_m_s, isp_s)
        _out_loaded, out_boil = apply_boiloff(out_burn, rate, duration)
        return out_burn + return_burn_prop + out_boil + return_boiloff

    if total_at_cargo(target_cargo) <= capacity:
        deliverable_cargo_kg = min(target_cargo, cargo_capacity)
    else:
        # Bisection for the maximum feasible cargo in [0.0, target_cargo].
        lo, hi = 0.0, target_cargo
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if total_at_cargo(mid) <= capacity:
                lo = mid
            else:
                hi = mid
        deliverable_cargo_kg = min(lo, cargo_capacity)

    is_feasible = deliverable_cargo_kg > 0.0

    return TugTripMassBudget(
        isp_s=isp_s,
        exhaust_velocity_m_s=isp_s * STD_GRAVITY_M_S2,
        boiloff_fraction_one_way=boiloff_fraction_one_way,
        outbound_prop_required_kg=outbound_prop_required_kg,
        return_prop_required_kg=return_prop_required_kg,
        boiloff_loss_kg=boiloff_loss_kg,
        total_prop_required_kg=total_prop_required_kg,
        deliverable_cargo_kg=deliverable_cargo_kg,
        is_feasible=is_feasible,
        prop_utilization=prop_utilization,
    )


__all__ = [
    "TugTripMassBudget",
    "apply_boiloff",
    "compute_trip_mass_budget",
    "effective_isp_s",
    "required_propellant_kg",
]
