# Day 2 Propulsion Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Tsiolkovsky rocket equation, boiloff, and round-trip tug mass-budget logic to `isru-tug-econ` via `src/isru_tug_econ/propulsion.py` with tests in `tests/test_propulsion.py`.

**Architecture:** One new module `propulsion.py` consuming the existing Pydantic `RouteConfig`/`TugConfig` (config.py) and `STD_GRAVITY_M_S2`/`PROPELLANTS` (constants.py). It exposes frozen dataclass `TugTripMassBudget`, helpers `effective_isp_s`, `required_propellant_kg`, `apply_boiloff`, and the orchestrator `compute_trip_mass_budget`. Tests exercise exact hand calculations, invalid inputs, monotonicity, feasibility, and the baseline YAML run.

**Tech Stack:** Python 3.11, stdlib `dataclasses`/`math`, Pydantic v2, pyyaml (already in pyproject.toml), pytest + ruff (dev deps).

**Spec:** User's Day 2 request (propulsion.py + test_propulsion.py) — fully specified, no open design questions.

## Global Constraints

- Python >= 3.11 (`requires-python` in pyproject.toml).
- Dependencies already declared: pydantic>=2.14.4, pyyaml>=6.0.5; pytest/ruff in dev group. No new dependencies.
- Package layout: `src/isru_tug_econ/` (already reconciled to `isru_tug_econ`).
- Module docstrings with units (m/s, kg, s, days, USD) on every public item.
- `ConfigDict(extra="forbid")` pattern already established in config.py (not needed here since propulsion is plain dataclasses/functions, but keep style consistent).
- Run `uv run pytest` and `uv run ruff check .`; both must pass.

## Review Focus

| Input / condition | Expected behavior | Owning task |
|---|---|---|
| `dry_mass_kg <= 0` or `isp_s <= 0` or `dv_m_s < 0` in `required_propellant_kg` | `ValueError` | Task 2 |
| `rate_per_day < 0` or `>= 1`, `duration_days < 0`, `prop_mass_kg < 0` in `apply_boiloff` | `ValueError` | Task 3 |
| `rate_per_day == 0` or `duration_days == 0` in `apply_boiloff` | `(prop_mass_kg, 0.0)` | Task 3 |
| Higher `isp_s` | strictly lower `total_prop_required_kg` | Task 6 |
| `propellant_capacity_kg` too small even for empty return | `deliverable_cargo_kg = 0.0`, `is_feasible = False` | Task 6 |

## Tasks

### Task 1: Scaffold `propulsion.py` with imports and dataclass

**Files:**
- Create: `src/isru_tug_econ/propulsion.py`

**Interfaces:**
- Consumes: `STD_GRAVITY_M_S2`, `PROPELLANTS` from `.constants`; `RouteConfig`, `TugConfig` from `.config`.
- Produces: frozen dataclass `TugTripMassBudget` with fields `isp_s`, `exhaust_velocity_m_s`, `boiloff_fraction_one_way`, `outbound_prop_required_kg`, `return_prop_required_kg`, `boiloff_loss_kg`, `total_prop_required_kg`, `deliverable_cargo_kg`, `is_feasible`, `prop_utilization`.

- [ ] **Step 1:** Create `propulsion.py` with module docstring, imports, and `TugTripMassBudget` frozen dataclass (field types and docstrings per spec). No behavior yet.
- [ ] **Step 2:** Run `uv run ruff check src/isru_tug_econ/propulsion.py`. Expected: PASS.

### Task 2: Implement `required_propellant_kg`

**Files:**
- Modify: `src/isru_tug_econ/propulsion.py`
- Test: `tests/test_propulsion.py`

**Interfaces:**
- Consumes: `math.exp`, `STD_GRAVITY_M_S2`.
- Produces: `required_propellant_kg(dry_mass_kg: float, dv_m_s: float, isp_s: float) -> float`.

- [ ] **Step 1: Write the failing test**

```python
def test_required_propellant_kg_hand_calculation():
    # dry=1000 kg, dv=2400 m/s, isp=450 s -> m_prop = 1000*(exp(2400/(450*9.80665))-1)
    ...
```

- [ ] **Step 2:** Run `uv run pytest tests/test_propulsion.py::test_required_propellant_kg_hand_calculation -v`. Expected: FAIL (name not defined).
- [ ] **Step 3:** Implement `required_propellant_kg` with `ValueError` checks for `dry_mass_kg <= 0`, `isp_s <= 0`, `dv_m_s < 0`.
- [ ] **Step 4:** Run test. Expected: PASS.

### Task 3: Implement `apply_boiloff`

**Files:**
- Modify: `src/isru_tug_econ/propulsion.py`
- Test: `tests/test_propulsion.py`

**Interfaces:**
- Consumes: none external.
- Produces: `apply_boiloff(prop_mass_kg: float, rate_per_day: float, duration_days: float) -> tuple[float, float]`.

- [ ] **Step 1:** Write failing tests (zero loss for rate=0 / duration=0; strictly increasing loss with duration; ValueError bounds).
- [ ] **Step 2:** Run tests. Expected: FAIL.
- [ ] **Step 3:** Implement `apply_boiloff` with `surv = (1-rate)**duration`, `(prop/surv, prop/surv - prop)`, early return for zero cases, `ValueError` bounds.
- [ ] **Step 4:** Run tests. Expected: PASS.

### Task 4: Implement `effective_isp_s`

**Files:**
- Modify: `src/isru_tug_econ/propulsion.py`
- Test: `tests/test_propulsion.py`

**Interfaces:**
- Consumes: `PROPELLANTS`, `TugConfig`.
- Produces: `effective_isp_s(tug: TugConfig) -> float`.

- [ ] **Step 1:** Write failing test (respects `isp_override_s`; falls back to `PROPELLANTS[tug.propellant].isp_s`).
- [ ] **Step 2:** Run test. Expected: FAIL.
- [ ] **Step 3:** Implement one-liner returning override or propellant isp.
- [ ] **Step 4:** Run test. Expected: PASS.

### Task 5: Implement `compute_trip_mass_budget`

**Files:**
- Modify: `src/isru_tug_econ/propulsion.py`
- Test: `tests/test_propulsion.py`

**Interfaces:**
- Consumes: `RouteConfig`, `TugConfig`, helpers from Tasks 2–4.
- Produces: `compute_trip_mass_budget(route, tug, cargo_kg=None) -> TugTripMassBudget`, with bisection on `[0.0, target_cargo]` when prop capacity is exceeded.

- [ ] **Step 1:** Write failing tests (monotonicity in isp/dv/cargo; feasibility; constrained capacity reduces cargo or marks infeasible; baseline YAML run).
- [ ] **Step 2:** Run tests. Expected: FAIL.
- [ ] **Step 3:** Implement backward solve: return leg -> outbound leg -> boiloff -> total -> feasibility/bisection.
- [ ] **Step 4:** Run tests. Expected: PASS.

### Task 6: Final verification

**Files:**
- None new.

- [ ] **Step 1:** Run `uv run pytest`. Expected: all pass.
- [ ] **Step 2:** Run `uv run ruff check .`. Expected: All checks passed.

## Self-Review

1. Spec coverage: every Day 2 requirement maps to a Task 2–5 step; dataclass fields match spec exactly; helpers raise the specified ValueErrors; bisection covers constrained capacity.
2. Step scan: each step writes exactly one test or one function body; no TBD lines remain.
3. Type consistency: `TugTripMassBudget` field names used in Task 5 match Task 1; helper signatures match Tasks 2–4.
4. Review Focus: all five rows have owning tasks with tests.
5. Proportion: plan is shorter than the code it describes; bodies replaced with signatures/assertions where determined.

Plan complete and saved to `docs/superpowers/plans/2026-12-20-day-2-propulsion.md`. The execution method has already been supplied (you asked me to implement Day 2 now and run `uv run pytest` + `uv run ruff check .`), so I'll proceed directly to implementation in this session.
