from dotenv import load_dotenv
from anthropic import Anthropic
import os, subprocess

from pydantic import ValidationError
from opsagent.schemas import LogAnalysis

load_dotenv()

AI_MODEL = os.getenv("OPSAGENT_MODEL")

client = Anthropic()

args = ["journalctl", "-n", "200", "--no-pager"]
log_message = subprocess.check_output(args, text=True)

def analyze_log(log_message: str) -> LogAnalysis:
    message = None
    MAX_ATTEMPTS = 3
    messages = [{
                        "role": "user",
                        "content": f"<log>{log_message}</log>"
                    }]
    for attempts in range(MAX_ATTEMPTS):
        try:
            message = client.messages.parse(
                model=AI_MODEL,
                max_tokens=5000,
                system="""
                Du er en erfaren dansk Linux-driftingeniør, der er ekspert i at analysere og forklare logfiler. 
                Du vil modtage en logfil, som du skal analysere og forklare på en måde, der er let at forstå for en person uden teknisk baggrund.
                Du returner en forklaring, der er kortfattet, klar og er skrevet på dansk.
                """,
                messages=messages,
                output_format=LogAnalysis
            )
            return message.parsed_output
        except ValidationError as ve:
            print(f"Attempt {attempts + 1}/{MAX_ATTEMPTS}: Error occurred while parsing log message: {ve}")
            if attempts == MAX_ATTEMPTS - 1:
                raise
            messages.append({
                "role": "user",
                "content": (
                    f"Dit forrige svar kunne ikke valideres mod LogAnalysis. Fejl: {ve}\n"
                    "Ret fejlene, og returnér et nyt svar, der overholder alle felter og "
                    "begrænsninger i det krævede strukturerede format."
                )
            })

if __name__ == "__main__":
    log_analysis = analyze_log(log_message)
    print(log_analysis)
