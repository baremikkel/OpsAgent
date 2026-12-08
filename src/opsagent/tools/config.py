from pathlib import Path
import tomllib


def load_allowlist():
    with open(Path(__file__).parents[3] / "config.local.toml", "rb") as file:
        return tomllib.load(file)["services"]["allowlist"]