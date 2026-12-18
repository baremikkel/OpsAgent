import logging
from collections import deque
from pathlib import Path
from typing import Annotated

import typer

from opsagent.agent import agent_chat
from opsagent.explain_log import analyze_log

app = typer.Typer()
logging.basicConfig()
logging.getLogger("opsagent").setLevel(logging.INFO)

@app.command()
def analyze(logfile: Annotated[Path, typer.Argument(exists=True, dir_okay=False)], last: Annotated[int, typer.Option(min=1)] = 50):

    with open(logfile, "r", errors='replace') as file:
        log = deque(file, maxlen=last)

    if not log:
        typer.echo("Log filen er tom", err=True)
        raise typer.Exit(code=1)
    
    analysis, _usage = analyze_log("".join(log))
    print(analysis.model_dump_json(indent=2))

@app.command()
def ask(question: Annotated[str, typer.Argument()]):
    answer = agent_chat(question)
    print(answer)

if __name__ == "__main__":
    app()