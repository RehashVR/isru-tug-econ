# isru-tug-econ

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
[![CI](https://github.com/RehashVR/isru-tug-econ/actions/workflows/ci.yml/badge.svg)](https://github.com/RehashVR/isru-tug-econ/actions)

An open-source Python **ISRU propellant & orbital tug techno-economic simulator**—comparing delivered cost ($/kg), fleet throughput, mass leverage, and break-even NPV economics of **Earth-launched propellant** versus **in-situ propellant** hauled by a reusable orbital tug.

## What It Models

Every stage feeds the next from a single YAML configuration:

1. **Propulsion & Mass Budget (`propulsion.py`)** — Backward-solved round-trip Tsiolkovsky rocket equation with cryogenic boiloff, propellant-capacity feasibility checks, and deliverable cargo bisection.
2. **Logistics & Fleet Sizing (`logistics.py`)** — Cycle time, trips/tug/year, fleet sizing, annual propellant consumption, ISRU plant utilization, and Earth-launch mass multiplier.
3. **Techno-Economics (`economics.py`)** — Discounted cash-flow (DCF) model with Year-0 CapEx, annual OpEx, levelized $/kg delivery cost, NPV savings, simple payback, and break-even Earth launch cost.
4. **Report Generator & CLI (`report.py`, `cli.py`)** — Runs the full pipeline via `isru-tug-econ` with stdout summaries and JSON/Markdown exports (`0` valid run, `2` config error).

## Quickstart

```bash
git clone [https://github.com/RehashVR/isru-tug-econ.git](https://github.com/RehashVR/isru-tug-econ.git)
cd isru-tug-econ
uv sync --dev

# Run the default LOX/LH2 cislunar baseline
uv run isru-tug-econ --config configs/default_cislunar_isru.yaml

# Export full results to JSON and Markdown
uv run isru-tug-econ --config configs/default_cislunar_isru.yaml --json-out report.json --md-out report.md

# Generate trade-study figures (saved to outputs/)
uv run python examples/econ_sweep.py

# Run tests and linter
uv run pytest
uv run ruff check .