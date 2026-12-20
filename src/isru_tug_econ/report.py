"""Techno-economic report generation for isru-tug-econ simulations."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any

from pydantic import BaseModel

from .config import SimConfig
from .constants import PROPELLANTS
from .economics import EconomicsSummary, compute_economics
from .logistics import LogisticsSummary, compute_logistics
from .propulsion import TugTripMassBudget, compute_trip_mass_budget


@dataclass(frozen=True)
class MissionReport:
    """Complete mission simulation report.

    Combines the trip mass budget, logistics/fleet sizing, and techno-economic
    results for a single :class:`SimConfig`.
    """

    config: SimConfig
    trip: TugTripMassBudget
    logistics: LogisticsSummary
    economics: EconomicsSummary

    def _sanitize(self, value: Any) -> Any:
        """Recursively convert ``value`` to a JSON-serializable form.

        Non-finite floats (``inf`` / ``nan``) are mapped to ``None`` so that
        ``json.dumps(..., allow_nan=False)`` round-trips cleanly.
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            if isinstance(value, float) and not math.isfinite(value):
                return None
            return value
        if value is None or isinstance(value, str):
            return value
        if isinstance(value, BaseModel):
            return self._sanitize(value.model_dump())
        if is_dataclass(value):
            return self._sanitize(asdict(value))
        if isinstance(value, dict):
            return {str(k): self._sanitize(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [self._sanitize(v) for v in value]
        return str(value)

    def to_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-serializable dict."""
        return {
            "config": self._sanitize(self.config.model_dump()),
            "trip": self._sanitize(asdict(self.trip)),
            "logistics": self._sanitize(asdict(self.logistics)),
            "economics": self._sanitize(asdict(self.economics)),
        }

    def to_markdown(self) -> str:
        """Render the report as a Markdown summary."""
        route = self.config.route
        tug = self.config.tug
        prop = PROPELLANTS[tug.propellant]

        lines: list[str] = []
        lines.append(f"# {self.config.mission_name}")
        lines.append("")
        lines.append("## Mission")
        lines.append(f"- **Route:** {route.name}")
        lines.append(f"- **Propellant:** {tug.propellant} (Isp {prop.isp_s} s)")
        lines.append(f"- **Trip feasible:** {self.logistics.is_feasible}")
        lines.append(f"- **Economically viable:** {self.economics.is_economically_viable}")
        lines.append("")

        lines.append("## Propulsion & Mass Budget")
        lines.append(f"- **Effective Isp:** {self.trip.isp_s:.2f} s")
        lines.append(f"- **Exhaust velocity:** {self.trip.exhaust_velocity_m_s:.2f} m/s")
        lines.append(f"- **Outbound ΔV:** {route.outbound_dv_m_s:.0f} m/s")
        lines.append(f"- **Return ΔV:** {route.return_dv_m_s:.0f} m/s")
        lines.append(f"- **Boiloff (one way):** {self.trip.boiloff_fraction_one_way:.4%}")
        lines.append(f"- **Outbound propellant:** {self.trip.outbound_prop_required_kg:,.1f} kg")
        lines.append(f"- **Return propellant:** {self.trip.return_prop_required_kg:,.1f} kg")
        lines.append(f"- **Boiloff loss:** {self.trip.boiloff_loss_kg:,.1f} kg")
        lines.append(f"- **Total propellant:** {self.trip.total_prop_required_kg:,.1f} kg")
        lines.append(f"- **Deliverable cargo:** {self.trip.deliverable_cargo_kg:,.1f} kg")
        lines.append("")

        lines.append("## Logistics & Fleet Sizing")
        lines.append(f"- **Cycle time:** {self.logistics.cycle_time_days:.1f} days")
        lines.append(f"- **Trips per tug per year:** {self.logistics.trips_per_tug_per_year}")
        lines.append(f"- **Annual capacity per tug:** {self.logistics.annual_capacity_per_tug_kg:,.0f} kg/yr")
        lines.append(f"- **Total annual trips:** {self.logistics.total_annual_trips}")
        lines.append(f"- **Tug fleet size:** {self.logistics.tug_fleet_size}")
        lines.append(f"- **Plant utilization:** {self.logistics.plant_utilization:.2%}")
        lines.append(f"- **Earth-launch mass multiplier:** {self.logistics.earth_launch_mass_multiplier:.3f}")
        lines.append("")

        lines.append("## Economics & Cash Flow")
        lines.append(f"- **Total CapEx:** ${self.economics.total_capex_usd:,.0f}")
        lines.append(f"- **Annual OpEx:** ${self.economics.annual_opex_usd:,.0f}/yr")
        lines.append(f"- **Annual delivery overhead:** ${self.economics.annual_delivery_overhead_usd:,.0f}/yr")
        lines.append(f"- **Earth baseline cost (yr 1):** ${self.economics.annual_earth_baseline_cost_usd:,.0f}/yr")
        lines.append(f"- **Levelized ISRU cost:** ${self.economics.isru_delivered_cost_usd_kg:.2f}/kg")
        lines.append(f"- **Levelized Earth cost:** ${self.economics.earth_delivered_cost_usd_kg:.2f}/kg")
        lines.append(f"- **Cost savings:** {self.economics.cost_savings_pct:.1f}%")
        lines.append(f"- **NPV savings:** ${self.economics.npv_savings_usd:,.0f}")
        payback = self.economics.simple_payback_years
        if payback is None:
            lines.append("- **Simple payback:** N/A")
        else:
            lines.append(f"- **Simple payback:** {payback:.1f} yr")
        lines.append(f"- **Break-even launch cost:** ${self.economics.breakeven_launch_cost_usd_kg:.2f}/kg")
        lines.append("")

        return "\n".join(lines)


def run_simulation(config: SimConfig) -> MissionReport:
    """Run the full simulation pipeline and return a :class:`MissionReport`."""
    trip = compute_trip_mass_budget(config.route, config.tug)
    logistics = compute_logistics(config, budget=trip)
    economics = compute_economics(config, logistics=logistics)
    return MissionReport(
        config=config,
        trip=trip,
        logistics=logistics,
        economics=economics,
    )


def format_summary(report: MissionReport) -> str:
    """Concise plain-text engineering summary for stdout."""
    trip = report.trip
    logistics = report.logistics
    economics = report.economics
    config = report.config

    if not logistics.is_feasible:
        status = "INFEASIBLE"
    elif economics.is_economically_viable:
        status = "VIABLE"
    else:
        status = "NOT VIABLE"

    payback = economics.simple_payback_years
    payback_str = f"{payback:.1f} yr" if payback is not None else "N/A"

    lines: list[str] = []
    lines.append(f"Mission: {config.mission_name}")
    lines.append(f"Route: {config.route.name} | Propellant: {config.tug.propellant}")
    lines.append(f"Status: {status}")
    lines.append("")
    lines.append("Trip mass budget:")
    lines.append(f"  Isp: {trip.isp_s:.0f} s")
    lines.append(
        f"  Outbound dV: {config.route.outbound_dv_m_s:.0f} m/s | "
        f"Return dV: {config.route.return_dv_m_s:.0f} m/s"
    )
    lines.append(f"  Outbound prop: {trip.outbound_prop_required_kg:,.0f} kg")
    lines.append(f"  Return prop: {trip.return_prop_required_kg:,.0f} kg")
    lines.append(f"  Boiloff loss: {trip.boiloff_loss_kg:,.0f} kg")
    lines.append(f"  Total prop: {trip.total_prop_required_kg:,.0f} kg")
    lines.append(f"  Deliverable cargo/trip: {trip.deliverable_cargo_kg:,.0f} kg")
    lines.append("")
    lines.append("Fleet & plant:")
    lines.append(f"  Cycle time: {logistics.cycle_time_days:.0f} days")
    lines.append(f"  Trips/tug/yr: {logistics.trips_per_tug_per_year}")
    lines.append(f"  Total trips/yr: {logistics.total_annual_trips}")
    lines.append(f"  Fleet size: {logistics.tug_fleet_size}")
    lines.append(f"  Plant utilization: {logistics.plant_utilization:.1%}")
    lines.append(f"  Earth-launch mass multiplier: {logistics.earth_launch_mass_multiplier:.3f}")
    lines.append("")
    lines.append("Economics:")
    lines.append(f"  CapEx: ${economics.total_capex_usd:,.0f}")
    lines.append(f"  Annual OpEx: ${economics.annual_opex_usd:,.0f}/yr")
    lines.append(f"  Levelized ISRU: ${economics.isru_delivered_cost_usd_kg:.2f}/kg")
    lines.append(f"  Levelized Earth: ${economics.earth_delivered_cost_usd_kg:.2f}/kg")
    lines.append(f"  Savings: {economics.cost_savings_pct:.1f}%")
    lines.append(f"  NPV savings: ${economics.npv_savings_usd:,.0f}")
    lines.append(f"  Break-even launch cost: ${economics.breakeven_launch_cost_usd_kg:.2f}/kg")
    lines.append(f"  Simple payback: {payback_str}")
    lines.append("")
    lines.append(status)
    return "\n".join(lines)


__all__ = ["MissionReport", "format_summary", "run_simulation"]
