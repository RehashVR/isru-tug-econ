"""Techno-economic model comparing reusable ISRU tug delivery to Earth launch.

Units
-----
- Money: USD (totals) or USD/year (annual opex / baseline cost)
- Unit cost: USD/kg
- Time: years (horizon), dimensionless discount rate
- CRF: dimensionless (1/year when expressed as an annual fraction of capex)
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import SimConfig
from .constants import PROPELLANTS
from .logistics import LogisticsSummary, compute_logistics


@dataclass(frozen=True)
class EconomicsSummary:
    """Techno-economic outcome of an ISRU tug scenario versus Earth launch.

    Parameters
    ----------
    is_feasible:
        Mirrors logistics.is_feasible.
    total_capex_usd:
        Year-0 capital outlay, USD
        (isru_plant.plant_capex_usd + tug_fleet_size * tug.tug_unit_capex_usd).
    annual_opex_usd:
        Annual operating expenditure, USD/year
        (plant opex + fleet tug opex + annual delivery overhead).
    annual_delivery_overhead_usd:
        Annual local delivery overhead, USD/year
        (annual_demand_kg * local_delivery_overhead_usd_kg).
    annual_earth_baseline_cost_usd:
        Year-1 Earth-launched cost, USD/year
        (annual_demand_kg * (earth_launch_cost_usd_kg + earth_commodity_cost_usd_kg)).
    annual_net_savings_usd:
        Year-1 net savings vs Earth baseline, USD/year
        (annual_earth_baseline_cost_usd - annual_opex_usd).
    isru_delivered_cost_usd_kg:
        Levelized ISRU delivered cost, USD/kg over horizon_years via DCF/CRF.
        float('inf') when infeasible.
    earth_delivered_cost_usd_kg:
        Levelized Earth-launched cost, USD/kg over horizon_years via DCF.
    cost_savings_pct:
        Percent cost savings vs Earth launch
        (100 * (earth - isru) / earth), 0.0 when not finite and feasible.
    npv_savings_usd:
        Net present value of ISRU savings vs Earth launch over horizon_years
        at discount_rate, with Year-0 CapEx, USD.
    simple_payback_years:
        total_capex_usd / annual_net_savings_usd in years,
        or None when annual_net_savings_usd <= 0.
    breakeven_launch_cost_usd_kg:
        Constant Earth launch USD/kg that makes npv_savings_usd == 0.0,
        accounting for earth_commodity_cost_usd_kg, CRF, and annual demand.
        float('inf') when infeasible.
    is_economically_viable:
        True only if is_feasible and npv_savings_usd > 0.0.
    """

    is_feasible: bool
    total_capex_usd: float
    annual_opex_usd: float
    annual_delivery_overhead_usd: float
    annual_earth_baseline_cost_usd: float
    annual_net_savings_usd: float
    isru_delivered_cost_usd_kg: float
    earth_delivered_cost_usd_kg: float
    cost_savings_pct: float
    npv_savings_usd: float
    simple_payback_years: float | None
    breakeven_launch_cost_usd_kg: float
    is_economically_viable: bool


def capital_recovery_factor(discount_rate: float, horizon_years: int) -> float:
    """Capital recovery factor: converts a present value into an level annual payment.

    CRF = r * (1 + r)**n / ((1 + r)**n - 1), or 1 / n when r == 0.0.

    Raises ValueError for discount_rate < 0 or horizon_years <= 0.
    """
    if discount_rate < 0.0:
        raise ValueError("discount_rate must be >= 0")
    if horizon_years <= 0:
        raise ValueError("horizon_years must be > 0")
    if discount_rate == 0.0:
        return 1.0 / horizon_years
    r = discount_rate
    return r * (1.0 + r) ** horizon_years / ((1.0 + r) ** horizon_years - 1.0)


def compute_economics(
    config: SimConfig, logistics: LogisticsSummary | None = None
) -> EconomicsSummary:
    """Compute the techno-economic summary for a simulation configuration.

    If ``logistics`` is None it is computed via ``compute_logistics(config)``.
    Year 0 carries the ISRU capex outflow; years 1..horizon carry discounted
    Earth baseline and ISRU opex cash flows. An infeasible logistics result
    yields a cleanly marked infeasible summary with no division by zero.
    """
    if logistics is None:
        logistics = compute_logistics(config)

    tug = config.tug
    plant = config.isru_plant
    econ = config.economics

    demand = econ.annual_demand_kg
    launch = econ.earth_launch_cost_usd_kg
    commodity = PROPELLANTS[tug.propellant].earth_commodity_cost_usd_kg
    rate = econ.discount_rate
    horizon = econ.horizon_years
    inflation = 1.0 + econ.launch_cost_inflation_pct / 100.0

    total_capex = (
        plant.plant_capex_usd + logistics.tug_fleet_size * tug.tug_unit_capex_usd
    )
    annual_overhead = demand * plant.local_delivery_overhead_usd_kg
    annual_opex = (
        plant.plant_annual_opex_usd
        + logistics.tug_fleet_size * tug.tug_annual_opex_usd
        + annual_overhead
    )
    annual_earth_baseline = demand * (launch + commodity)
    annual_net_savings = annual_earth_baseline - annual_opex

    # Discounted cash flow over years 1..horizon.
    pv_isru = total_capex  # Year-0 capex outflow (tracked as a positive cost)
    pv_earth = 0.0
    pv_demand = 0.0
    annuity_infl = 0.0  # sum infl^(t-1) / (1+r)^t  (launch annuity factor)
    annuity_plain = 0.0  # sum 1 / (1+r)^t
    for t in range(1, horizon + 1):
        discount = (1.0 + rate) ** t
        infl_factor = inflation ** (t - 1)
        earth_year_cost = demand * (launch * infl_factor + commodity)
        pv_earth += earth_year_cost / discount
        pv_isru += annual_opex / discount
        pv_demand += demand / discount
        annuity_infl += infl_factor / discount
        annuity_plain += 1.0 / discount

    earth_delivered = pv_earth / pv_demand

    if not logistics.is_feasible:
        return EconomicsSummary(
            is_feasible=False,
            total_capex_usd=total_capex,
            annual_opex_usd=annual_opex,
            annual_delivery_overhead_usd=annual_overhead,
            annual_earth_baseline_cost_usd=annual_earth_baseline,
            annual_net_savings_usd=annual_net_savings,
            isru_delivered_cost_usd_kg=float("inf"),
            earth_delivered_cost_usd_kg=earth_delivered,
            cost_savings_pct=0.0,
            npv_savings_usd=0.0,
            simple_payback_years=None,
            breakeven_launch_cost_usd_kg=float("inf"),
            is_economically_viable=False,
        )

    npv_savings = pv_earth - pv_isru
    isru_delivered = pv_isru / pv_demand
    cost_savings_pct = (
        100.0 * (earth_delivered - isru_delivered) / earth_delivered
    )
    simple_payback = (
        total_capex / annual_net_savings if annual_net_savings > 0.0 else None
    )
    # Constant launch cost L that levels Earth cost to ISRU cost:
    # levelized_earth = L * (annuity_infl / annuity_plain) + commodity
    breakeven = (isru_delivered - commodity) * annuity_plain / annuity_infl
    is_viable = logistics.is_feasible and npv_savings > 0.0

    return EconomicsSummary(
        is_feasible=True,
        total_capex_usd=total_capex,
        annual_opex_usd=annual_opex,
        annual_delivery_overhead_usd=annual_overhead,
        annual_earth_baseline_cost_usd=annual_earth_baseline,
        annual_net_savings_usd=annual_net_savings,
        isru_delivered_cost_usd_kg=isru_delivered,
        earth_delivered_cost_usd_kg=earth_delivered,
        cost_savings_pct=cost_savings_pct,
        npv_savings_usd=npv_savings,
        simple_payback_years=simple_payback,
        breakeven_launch_cost_usd_kg=breakeven,
        is_economically_viable=is_viable,
    )


__all__ = ["EconomicsSummary", "capital_recovery_factor", "compute_economics"]
