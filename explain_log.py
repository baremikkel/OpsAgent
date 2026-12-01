from dotenv import load_dotenv
from anthropic import Anthropic
import os, subprocess

load_dotenv()

AI_MODEL = os.getenv("OPSAGENT_MODEL")

client = Anthropic()

args = ["journalctl", "-n", "200", "--no-pager"]
log_message = subprocess.check_output(args, text=True)  # Fetch the last 200 lines of the system log
message = client.messages.create(
    model=AI_MODEL,
    max_tokens=5000,
    system="""
    Du er en erfaren dansk Linux-driftingeniør, der er ekspert i at analysere og forklare logfiler. 
    Du vil modtage en logfil, som du skal analysere og forklare på en måde, der er let at forstå for en person uden teknisk baggrund.
    Du returner en forklaring, der er kortfattet, klar og er skrevet på dansk.
    """,
    messages=[
        {
            "role": "user",
            "content": f"<log>{log_message}</log>"
        }
    ]
    )

for block in message.content:
    if block.type == "text":
        print(block.text)