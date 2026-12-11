from pathlib import Path
import tomllib

PARENT_ROOT = Path(__file__).parents[2]

def load_config_file():
    try:
        with open(PARENT_ROOT / "config.local.toml", "rb") as file:
            return tomllib.load(file)
    except FileNotFoundError:
        raise FileNotFoundError(
            "File does not exist 'config.local.toml'. Try to run `cp config.example.toml config.local.toml`"
        ) from None
LOAD_CONFIG_FILE = load_config_file()
def load_allowlist():
    return LOAD_CONFIG_FILE["services"]["allowlist"]

def load_tools():
    return LOAD_CONFIG_FILE["tools"]

def load_path(path):
    return PARENT_ROOT / LOAD_CONFIG_FILE["paths"][path]

