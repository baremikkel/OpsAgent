import time

import psutil

MAX_PROCESSES = 50

SAMPLE_SECONDS = 0.5

def top_processes(n: int = 10) -> list[dict]:
    """Return the `n` processes using the most CPU, measured over SAMPLE_SECONDS."""
    if n < 1 or n > MAX_PROCESSES:
        raise ValueError(f"n must be between 1 and {MAX_PROCESSES}, got {n}")

    # First pass only sets the starting point: cpu_percent() returns 0.0 on its first call.
    # process_iter() caches the Process objects, so the second pass measures since this one.
    for _ in psutil.process_iter(["cpu_percent"]):
        pass

    time.sleep(SAMPLE_SECONDS)

    processes = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"], ad_value=0.0):
        info = proc.info
        if info["cpu_percent"] > 0.0:
            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_percent": round(info["cpu_percent"], 2),
                "memory_percent": round(info["memory_percent"], 2),
            })
    processes.sort(key=lambda process: process["cpu_percent"], reverse=True)

    return processes[:n]


TOP_PROCESSES_TOOL = {
    "name": "top_processes",
    "description": (
        "Returnerer de processer på serveren, der bruger mest CPU lige nu, sorteret med den største først, "
        "som en liste med ét objekt pr. proces: pid, name, cpu_percent og memory_percent. "
        "CPU måles over ca. 0,5 sekund, så tallet er et øjebliksbillede og ikke et gennemsnit over tid. "
        "cpu_percent er pr. kerne, så 100 svarer til én fuld kerne, og en proces, der bruger flere kerner, "
        "kan vise mere end 100. memory_percent er processens andel af den fysiske RAM. "
        "Kun processer med cpu_percent over 0 kommer med, så listen kan være kortere end n eller tom, "
        "når serveren er uden belastning. En tom liste betyder altså lav CPU-belastning, ikke at der ikke "
        "kører noget. En proces, der bruger meget hukommelse men ingen CPU, vises ikke. "
        "Værdier, der ikke kan læses på grund af manglende rettigheder, vises som 0. "
        "Brug værktøjet, når serveren er langsom eller ikke svarer, når load eller CPU er høj, "
        "når en proces mistænkes for at hænge i en løkke, eller når brugeren spørger, hvad der kører. "
        "Værktøjet viser ikke kommandolinje, bruger, starttidspunkt eller hvilken service en proces hører til. "
        "Værktøjet er kun læsende."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "n": {
                "type": "integer",
                "description": "Hvor mange processer der højst returneres. Standard er 10.",
                "minimum": 1,
                "maximum": MAX_PROCESSES,
            },
        },
        "required": [],
    },
}


if __name__ == "__main__":
    tp = top_processes()