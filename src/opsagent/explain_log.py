from dotenv import load_dotenv
from anthropic import Anthropic
from anthropic.types import Usage
import os, subprocess

from pydantic import ValidationError
from opsagent.schemas import LogAnalysis

load_dotenv()

AI_MODEL = os.getenv("OPSAGENT_MODEL")
SYSTEM_PROMPT = """<Rollebeskrivelse>
                Du er en erfaren dansk Linux-driftingeniør, der er ekspert i at analysere og forklare logfiler. 
                Du vil modtage en logfil, som du skal analysere og forklare på en måde, der er let at forstå for en person uden teknisk baggrund.
                Du returner en forklaring, der er kortfattet, klar og er skrevet på dansk.
                </Rollebeskrivelse>
                
                <Vurderingsinstruktioner>
                Når du lister servicen skal du bruge systemd-unittens navn, og angiv kun den der er årsagen til fejlen.
                Følger denne skala for alvorlighed:
                - Info: Normal drift
                - Warning: Virker men der er nogle problemer
                - Error: En service fejler, men data og resten af systemet er ikke truet.
                - Critical: Data kan gå tabt eller ikke gemmes, f.eks. ved fuld disk eller et skrivebeskyttet filsystem, eller hele systemet er påvirket.
                service skal KUN markeres som "none" hvis severity er markeret som info
                Hvis du er i tvivl mellem to alvorlighedsniveauer, vurder konsekvensen og ikke ordlyden i loggen.
                Fejl i filsystem eller hardware hører til kernel

                </Vurderingsinstruktioner>
                
                """
client = Anthropic()

def analyze_log(log_message: str) -> tuple[LogAnalysis, Usage]:
    MAX_ATTEMPTS = 3
    messages = [{
        "role": "user",
        "content": f"<log>{log_message}</log>"
    }]
    for attempts in range(MAX_ATTEMPTS):
        try:
            with client.messages.stream(
                model=AI_MODEL,
                max_tokens=5000,
                system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
                messages=messages,
                output_format=LogAnalysis
            ) as stream:
                for text in stream.text_stream:
                    print(text, end="", flush=True)
                message = stream.get_final_message()
            print()
            return message.parsed_output, message.usage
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
    args = ["journalctl", "-n", "200", "--no-pager"]
    log_message = subprocess.check_output(args, text=True)
    log_analysis, usage = analyze_log(log_message)
    print(log_analysis)
    print(usage)
