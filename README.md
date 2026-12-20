# isru-tug-econ

Economics modelling for ISRU (in-situ resource utilisation) propellant tugs.

A screening-level tool comparing Earth-launched propellant against locally
produced ISRU propellant for cislunar tug missions. Built on Pydantic v2
configuration with YAML scenario inputs.

## Quickstart

This project uses [uv](https://docs.astral.sh/uv/).

```bash
# Create the virtual environment and install dependencies
uv sync

# Run the test suite
uv run pytest

# Lint the project
uv run ruff check .
```

## Configuration

Scenarios live under ``configs/`` and are loaded with
``SimConfig.from_yaml``. See ``configs/default_cislunar_isru.yaml`` for the
LOX/LH2 cislunar propellant tug baseline.

## License

MIT License
