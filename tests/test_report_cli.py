"""Unit tests for the report generator and CLI."""

from __future__ import annotations

import json
import pathlib

from isru_tug_econ.cli import main
from isru_tug_econ.config import SimConfig
from isru_tug_econ.report import MissionReport, format_summary, run_simulation

CONFIG_PATH = (
    pathlib.Path(__file__).resolve().parent.parent / "configs" / "default_cislunar_isru.yaml"
)


def test_run_simulation_returns_consistent_report():
    config = SimConfig.from_yaml(CONFIG_PATH)
    report = run_simulation(config)

    assert isinstance(report, MissionReport)
    assert report.config is config
    assert report.trip is not None
    assert report.logistics is not None
    assert report.economics is not None

    # Internal consistency: logistics trip matches report trip.
    assert report.logistics.deliverable_cargo_per_trip_kg == report.trip.deliverable_cargo_kg
    assert report.logistics.total_annual_trips >= 0
    assert report.logistics.tug_fleet_size >= 0


def test_to_dict_round_trips_via_json():
    config = SimConfig.from_yaml(CONFIG_PATH)
    report = run_simulation(config)
    data = report.to_dict()

    assert data["config"]["mission_name"] == config.mission_name
    assert data["trip"]["isp_s"] == report.trip.isp_s
    assert data["logistics"]["tug_fleet_size"] == report.logistics.tug_fleet_size
    assert data["economics"]["is_feasible"] == report.economics.is_feasible

    # Round-trip through JSON with NaN/Infinity rejected.
    json.dumps(data, allow_nan=False)
    json.loads(json.dumps(data, allow_nan=False))


def test_to_markdown_contains_sections():
    config = SimConfig.from_yaml(CONFIG_PATH)
    report = run_simulation(config)
    md = report.to_markdown()

    assert config.mission_name in md
    assert config.tug.propellant in md
    for header in (
        "## Mission",
        "## Propulsion & Mass Budget",
        "## Logistics & Fleet Sizing",
        "## Economics & Cash Flow",
    ):
        assert header in md


def test_format_summary_shows_status():
    config = SimConfig.from_yaml(CONFIG_PATH)
    report = run_simulation(config)
    text = format_summary(report)

    assert config.mission_name in text
    assert config.tug.propellant in text
    assert ("VIABLE" in text) or ("NOT VIABLE" in text) or ("INFEASIBLE" in text)


def test_cli_writes_json_and_markdown(tmp_path):
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"

    exit_code = main(
        [
            "--config",
            "configs/default_cislunar_isru.yaml",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ]
    )

    assert exit_code == 0
    assert json_out.exists()
    assert md_out.exists()

    written = json.loads(json_out.read_text(encoding="utf-8"))
    assert written["config"]["mission_name"] == "default_cislunar_isru"
    md_text = md_out.read_text(encoding="utf-8")
    assert "default_cislunar_isru" in md_text
    assert "## Economics & Cash Flow" in md_text


def test_cli_missing_config_returns_exit_code_2():
    exit_code = main(["--config", "configs/does_not_exist.yaml"])
    assert exit_code == 2


def test_cli_invalid_yaml_returns_exit_code_2(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("propellant: [unclosed", encoding="utf-8")
    exit_code = main(["--config", str(bad)])
    assert exit_code == 2
