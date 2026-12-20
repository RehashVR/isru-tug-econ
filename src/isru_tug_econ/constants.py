"""SI and aerospace constants for isru-tug-econ.

Units
-----
- STD_GRAVITY_M_S2: m/s^2
- DAYS_PER_YEAR: days
- PropellantSpec.isp_s: s
- PropellantSpec.boiloff_rate_per_day: fraction of remaining propellant per day (1/day)
- PropellantSpec.earth_commodity_cost_usd_kg: USD/kg
"""

from __future__ import annotations

from dataclasses import dataclass

STD_GRAVITY_M_S2: float = 9.80665
"""Standard gravity, m/s^2."""

DAYS_PER_YEAR: float = 365.25
"""Days per year (Julian year average)."""


@dataclass(frozen=True)
class PropellantSpec:
    """Specification of a propellant commodity.

    Parameters
    ----------
    name:
        Canonical propellant key.
    isp_s:
        Specific impulse, s (> 0).
    boiloff_rate_per_day:
        Fraction of remaining propellant lost per day, 1/day. 0 for
        non-cryogenic propellants.
    earth_commodity_cost_usd_kg:
        Earth commodity purchase cost, USD/kg.
    """

    name: str
    isp_s: float
    boiloff_rate_per_day: float
    earth_commodity_cost_usd_kg: float


PROPELLANTS: dict[str, PropellantSpec] = {
    "lox_lh2": PropellantSpec(
        name="lox_lh2",
        isp_s=450.0,
        boiloff_rate_per_day=0.0015,
        earth_commodity_cost_usd_kg=5.0,
    ),
    "xenon": PropellantSpec(
        name="xenon",
        isp_s=1800.0,
        boiloff_rate_per_day=0.0,
        earth_commodity_cost_usd_kg=3000.0,
    ),
    "water_storable": PropellantSpec(
        name="water_storable",
        isp_s=310.0,
        boiloff_rate_per_day=0.0,
        earth_commodity_cost_usd_kg=2.0,
    ),
}
"""Screening defaults for supported propellants.

All values are literature-order placeholders, not flight-qualified data.
"""

__all__ = [
    "DAYS_PER_YEAR",
    "PROPELLANTS",
    "STD_GRAVITY_M_S2",
    "PropellantSpec",
]
