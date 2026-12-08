from pathlib import Path
import subprocess, tomllib

MAX_LINES = 150
TIMEOUT = 10

with open(Path(__file__).parents[3] / "config.local.toml", "rb") as file:
    ALLOWED_SERVICES = tomllib.load(file)["services"]["allowlist"]

def read_log(service, lines = 100):
    if lines <= 0 or lines > MAX_LINES:
        raise ValueError(f"The parameter 'lines' has to be between 1 and {MAX_LINES}")
    if service not in ALLOWED_SERVICES:
        raise ValueError(f"The service {service} is not allowed to be checked, allowed services {ALLOWED_SERVICES}")

    journal = ["journalctl", "-u", f"{service}", "-n", f"{lines}", "--no-pager"]
    try:
        log_message = subprocess.run(journal, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as te: 
        raise TimeoutError(f"journalctl canceled after {TIMEOUT} seconds") from te
    
    if log_message.returncode != 0:
        raise RuntimeError(f"Error: {log_message.stderr}")
    elif log_message.returncode == 0 and log_message.stderr != "":
        return f"{log_message.stdout} \n\n Warning: {log_message.stderr}" 
    elif log_message.stdout == "" or log_message.stdout.strip() == "-- No entries --":
        return f"No logs found for {service}"
    else:
        return log_message.stdout

READ_LOG_TOOL = {
    "name": "read_log",
    "description": (
        "Returnerer de seneste linjer fra systemd-journalen for én service (journalctl -u <service> -n <lines>) "
        "som rå tekst: én linje pr. logbesked med tidsstempel, værtsnavn og proces, ældste først og nyeste sidst. "
        "Hvis der ikke er nogen linjer, returneres 'No logs found for <service>'. Det betyder, at servicen ikke har "
        "logget, aldrig har kørt på maskinen, eller at journalen ikke kan læses. Det betyder ikke, at servicen "
        "kører fint, så brug service_status til at tjekke dens tilstand. "
        "Hvis svaret slutter med 'Warning:', kørte journalctl, men skrev en advarsel, f.eks. om manglende rettigheder. "
        "Så kan logs mangle, og det skal du nævne i din konklusion. "
        "Brug værktøjet, når en service fejler, ikke vil starte, genstarter igen og igen eller opfører sig "
        "mærkeligt, og du skal se de faktiske fejlbeskeder. Start med standardantallet af linjer, og bed kun om "
        "flere, hvis årsagen ligger længere tilbage. "
        "Værktøjet kan kun læse services på en fast allowlist og kun systemd-journalen, ikke logfiler i "
        "/var/log, og det kan ikke filtrere på tid eller alvorlighed. Værktøjet er kun læsende."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "service": {
                "type": "string",
                "enum": ALLOWED_SERVICES,
                "description": (
                    "Navnet på systemd-servicen uden '.service', f.eks. 'nginx'. "
                    "Kun services på allowlisten er tilladt."
                ),
            },
            "lines": {
                "type": "integer",
                "description": "Hvor mange af de seneste loglinjer der højst returneres. Standard er 100.",
                "minimum": 1,
                "maximum": MAX_LINES,
            },
        },
        "required": ["service"],
    },
}


if __name__ == "__main__":
    l = read_log("nginx")