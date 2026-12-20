#!/usr/bin/env python3
"""Techno-economic trade-study sweep for `isru-tug-econ`.

Loads ``configs/default_cislunar_isru.yaml`` and sweeps key parameters to
produce three publication-ready figures under ``outputs/``:

1. ``delivered_cost_vs_launch_cost.png``
2. ``npv_vs_demand.png``
3. ``propellant_comparison.png``

Uses the non-interactive ``Agg`` matplotlib backend and saves every figure
at 180 dpi with ``bbox_inches="tight"``.
"""

from __future__ import annotations

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from isru_tug_econ.config import SimConfig
from isru_tug_econ.economics import compute_economics
from isru_tug_econ.logistics import compute_logistics
from isru_tug_econ.propulsion import compute_trip_mass_budget

CONFIG_PATH = pathlib.Path("configs/default_cislunar_isru.yaml")
OUTPUT_DIR = pathlib.Path("outputs")


def _with_launch_cost(config: SimConfig, value: float) -> SimConfig:
    return config.model_copy(
        update={
            "economics": config.economics.model_copy(
                update={"earth_launch_cost_usd_kg": value}
            )
        }
    )


def _with_demand(config: SimConfig, value: float) -> SimConfig:
    return config.model_copy(
        update={
            "economics": config.economics.model_copy(
                update={"annual_demand_kg": value}
            )
        }
    )


def _with_discount_rate(config: SimConfig, value: float) -> SimConfig:
    return config.model_copy(
        update={
            "economics": config.economics.model_copy(
                update={"discount_rate": value}
            )
        }
    )


def _with_propellant(config: SimConfig, name: str) -> SimConfig:
    return config.model_copy(
        update={"tug": config.tug.model_copy(update={"propellant": name})}
    )


def figure_delivered_cost_vs_launch_cost(config: SimConfig) -> None:
    """Levelized delivered cost vs. Earth launch cost (baseline vs. ISRU)."""
    launch_costs = np.linspace(1000.0, 8000.0, 200)
    earth_costs: list[float] = []
    isru_costs: list[float] = []
    for lc in launch_costs:
        econ = compute_economics(_with_launch_cost(config, lc))
        earth_costs.append(econ.earth_delivered_cost_usd_kg)
        isru_costs.append(econ.isru_delivered_cost_usd_kg)

    base_econ = compute_economics(config)
    be = base_econ.breakeven_launch_cost_usd_kg

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(
        launch_costs,
        earth_costs,
        label="Earth-launched baseline",
        color="#1f77b4",
        linewidth=2,
    )
    ax.axhline(
        isru_costs[0],
        color="#d62728",
        linestyle="--",
        linewidth=2,
        label="ISRU tug (launch-cost independent)",
    )
    ax.axvline(
        4000.0,
        color="#2ca02c",
        linestyle=":",
        linewidth=1.5,
        label="$4,000/kg baseline",
    )
    if 1000.0 <= be <= 8000.0:
        ax.axvline(
            be,
            color="#d62728",
            linestyle="-.",
            linewidth=1.5,
            label=f"Break-even ${be:,.0f}/kg",
        )

    ax.set_xlabel("Earth launch cost (USD/kg)")
    ax.set_ylabel("Levelized delivered cost (USD/kg)")
    ax.set_title("Levelized Delivered Cost vs. Earth Launch Cost")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "delivered_cost_vs_launch_cost.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(fig)


def figure_npv_vs_demand(config: SimConfig) -> None:
    """NPV savings vs. annual demand at three discount rates."""
    demands = np.linspace(10000.0, 65000.0, 200)
    rates = [0.05, 0.10, 0.15]
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c"]

    # Plant-capacity limit expressed as an equivalent demand.
    base_trip = compute_trip_mass_budget(config.route, config.tug)
    prop_per_cargo = (
        base_trip.total_prop_required_kg / base_trip.deliverable_cargo_kg
    )
    plant_limited_demand = (
        config.isru_plant.annual_production_capacity_kg / prop_per_cargo
    )

    fig, ax = plt.subplots(figsize=(8, 5))
    for r, c in zip(rates, colors):
        npvs: list[float] = []
        for d in demands:
            econ = compute_economics(
                _with_discount_rate(_with_demand(config, d), r)
            )
            npvs.append(econ.npv_savings_usd / 1e6)
        ax.plot(demands, npvs, label=f"discount rate {r:.0%}", color=c, linewidth=2)

    ax.axhline(0.0, color="k", linestyle="--", linewidth=1, label="$0M break-even")
    ax.axvline(
        plant_limited_demand,
        color="#d62728",
        linestyle=":",
        linewidth=1.5,
        label=f"Plant capacity limit (~{plant_limited_demand:,.0f} kg/yr)",
    )
    ax.set_xlabel("Annual demand (kg/yr)")
    ax.set_ylabel("NPV savings (USD M)")
    ax.set_title("NPV Savings vs. Annual Demand")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "npv_vs_demand.png", dpi=180, bbox_inches="tight"
    )
    plt.close(fig)


def figure_propellant_comparison(config: SimConfig) -> None:
    """Grouped bar chart comparing the three propellants on the baseline route."""
    names = ["lox_lh2", "xenon", "water_storable"]
    cargo_per_trip: list[float] = []
    annual_prop_t: list[float] = []
    feasible: list[bool] = []
    for name in names:
        cfg = _with_propellant(config, name)
        trip = compute_trip_mass_budget(cfg.route, cfg.tug)
        logistics = compute_logistics(cfg, budget=trip)
        cargo_per_trip.append(trip.deliverable_cargo_kg)
        annual_prop_t.append(logistics.annual_propellant_consumed_kg / 1000.0)
        feasible.append(logistics.is_feasible)

    x = np.arange(len(names))
    width = 0.38
    bar_colors = ["#d62728" if f else "#7f7f7f" for f in feasible]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(
        x - width / 2,
        cargo_per_trip,
        width,
        label="Deliverable cargo per trip (kg)",
        color=bar_colors,
        edgecolor="k",
    )
    ax2 = ax.twinx()
    ax2.bar(
        x + width / 2,
        annual_prop_t,
        width,
        label="Annual propellant consumed (t)",
        color=bar_colors,
        alpha=0.55,
        edgecolor="k",
        hatch="//",
    )

    ax.set_xlabel("Propellant")
    ax.set_ylabel("Deliverable cargo per trip (kg)")
    ax2.set_ylabel("Annual propellant consumed (t)")
    ax.set_title("Propellant Comparison — Baseline Route")
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{n}\n({'feasible' if f else 'infeasible'})" for n, f in zip(names, feasible)]
    )
    ax.grid(True, axis="y", alpha=0.3)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)

    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "propellant_comparison.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(fig)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    config = SimConfig.from_yaml(CONFIG_PATH)

    figure_delivered_cost_vs_launch_cost(config)
    figure_npv_vs_demand(config)
    figure_propellant_comparison(config)

    print(f"Wrote 3 figures to {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
