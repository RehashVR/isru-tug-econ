"""Command-line interface for isru-tug-econ."""

from __future__ import annotations

import argparse
import json
import sys

import yaml

from .config import SimConfig
from .report import format_summary, run_simulation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="isru-tug-econ",
        description="ISRU propellant tug techno-economic screening tool.",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="configs/default_cislunar_isru.yaml",
        help=(
            "Path to YAML scenario config "
            "(default: configs/default_cislunar_isru.yaml)"
        ),
    )
    parser.add_argument(
        "--json-out",
        help="Optional path to write the report as formatted JSON.",
    )
    parser.add_argument(
        "--md-out",
        help="Optional path to write the report as Markdown.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; return a process exit code (0 success, 2 config error)."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        with open(args.config, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        config = SimConfig.model_validate(data)
    except FileNotFoundError:
        print(f"Error: config file not found: {args.config}", file=sys.stderr)
        return 2
    except yaml.YAMLError as exc:
        print(f"Error: invalid YAML in {args.config}: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:  # pydantic ValidationError (subclass of ValueError)
        print(f"Error: invalid config {args.config}: {exc}", file=sys.stderr)
        return 2

    report = run_simulation(config)
    print(format_summary(report))

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(report.to_dict(), handle, indent=2, allow_nan=False)
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as handle:
            handle.write(report.to_markdown())

    return 0


if __name__ == "__main__":
    sys.exit(main())
