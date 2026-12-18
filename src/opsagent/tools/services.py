import subprocess

from .. import config

ALLOWED_SERVICES = config.load_allowlist()
TIMEOUT = 10
PROPERTIES = [
    "Names",
    "LoadState",
    "ActiveState",
    "SubState",
    "Result",
    "NRestarts",
    "ActiveEnterTimestamp",
    "FragmentPath",
]

def service_status(name: str) -> dict[str, str]:
    """Return selected `systemctl show` properties for an allowlisted systemd service."""
    if name not in ALLOWED_SERVICES:
        raise ValueError(f"Service '{name}' is not allowed. Allowed services: {ALLOWED_SERVICES}")

    systemctl = ["systemctl", "show", name, "--no-pager", "--property", ",".join(PROPERTIES)]
    try:
        system_status = subprocess.run(systemctl, capture_output=True, text=True, check=False, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as te:
        raise TimeoutError(f"systemctl did not respond within {TIMEOUT} seconds") from te

    if system_status.returncode != 0:
        raise RuntimeError(f"systemctl show failed: {system_status.stderr.strip()}")

    system_dict = {}
    for line in system_status.stdout.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        system_dict[key] = value

    if system_dict.get("LoadState") == "not-found":
        raise RuntimeError(f"Service '{name}' is not installed on this machine (LoadState=not-found)")

    return system_dict


SERVICE_STATUS_TOOL = {
    "name": "service_status",
    "description": (
        "Returnerer den aktuelle tilstand for én systemd-service (fra systemctl show) som et objekt med "
        "disse felter, alle som strenge: "
        "Names (unit-navnet, f.eks. 'nginx.service'), "
        "LoadState ('loaded' betyder, at servicen er installeret og konfigurationen kunne læses; "
        "'error' eller 'bad-setting' betyder, at unit-filen er ugyldig), "
        "ActiveState (overordnet tilstand: 'active' kører, 'inactive' er stoppet, 'failed' er crashet eller "
        "kunne ikke starte, 'activating'/'deactivating' er ved at starte eller stoppe), "
        "SubState (mere detaljeret, f.eks. 'running', 'exited', 'dead', 'failed' eller 'auto-restart'), "
        "Result (hvordan servicen sidst endte: 'success', eller årsagen til fejlen, f.eks. 'exit-code', "
        "'signal', 'timeout' eller 'core-dump'), "
        "NRestarts (hvor mange gange systemd har genstartet servicen automatisk), "
        "ActiveEnterTimestamp (hvornår servicen sidst gik i tilstanden active; tom, hvis den aldrig har kørt) "
        "og FragmentPath (stien til unit-filen). "
        "Et NRestarts over 0 eller SubState 'auto-restart' betyder, at servicen crasher og bliver genstartet, "
        "også selvom ActiveState lige nu er 'active'. "
        "Hvis servicen ikke er installeret på maskinen, returneres en fejl. "
        "Brug værktøjet først, når en service ikke virker, eller brugeren spørger, om den kører. "
        "Værktøjet viser kun tilstanden og ikke årsagen. Ved 'failed', Result forskellig fra 'success' eller "
        "NRestarts over 0 skal du bruge read_log bagefter for at se fejlbeskederne. "
        "Værktøjet kan kun se services på en fast allowlist. Det er kun læsende og kan ikke starte, stoppe "
        "eller genstarte services."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "enum": ALLOWED_SERVICES,
                "description": (
                    "Navnet på systemd-servicen uden '.service', f.eks. 'nginx'. "
                    "Kun services på allowlisten er tilladt."
                ),
            },
        },
        "required": ["name"],
    },
}


if __name__ == "__main__":
    print(service_status("cron"))