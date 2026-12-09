from pathlib import Path
import tomllib


def main() -> None:
    print("Hello from opsagent!")

def load_config():
    with open(Path(__file__).parents[2] / "config.local.toml", "rb") as file:
        return tomllib.load(file)["tools"]