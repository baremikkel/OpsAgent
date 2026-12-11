import subprocess, os
from pathlib import Path
from opsagent.config import load_path
TIMEOUT = 10
MANWIDTH = 150
RUNBOOK_PATTERN = "*.md"
MAN_PAGES = ["systemctl", "journalctl"]

def load_man_page(name:str):
    env = os.environ.copy()
    env["MANWIDTH"] = str(MANWIDTH)
    man_command = [ "man", name,]
    try:
        man_page = subprocess.run(man_command, env=env, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as te:
        raise TimeoutError(f"man command did not respond within {TIMEOUT} seconds") from te

    if man_page.returncode != 0:
        raise RuntimeError(f"The man page failed: {man_page.stderr.strip()}")

    return ("man:"+name, man_page.stdout)

def load_runbooks():
    runbook_path = load_path("runbooks")
    runbooks = list(runbook_path.glob(RUNBOOK_PATTERN))
    
    if len(runbooks) == 0:
        raise FileNotFoundError(f"The directory: {runbook_path} doesnt contain any runbooks following {RUNBOOK_PATTERN}")
    runbooks.sort()
    runbooks_list = []
    for file in runbooks:
        with open(file, "r", encoding="utf-8") as source_file:
            runbooks_list.append(("runbook:" + file.name, source_file.read()))
    return runbooks_list

def load_documents():
    document_list = []
    document_list.extend(load_runbooks())
    for page in MAN_PAGES:
        document_list.append(load_man_page(page))
    return document_list
    
if __name__ == "__main__":
    a = load_documents()
    print(len(a))