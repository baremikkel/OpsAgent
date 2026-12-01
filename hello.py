from dotenv import load_dotenv
from anthropic import Anthropic
import os

load_dotenv()

API_KEY = os.getenv("ANTHROPIC_API_KEY")
AI_MODEL = os.getenv("OPSAGENT_MODEL")

client = Anthropic()

message = client.messages.create(
    model=AI_MODEL,
    max_tokens=1000,
    messages=[
        {
            "role": "user",
            "content": "Hello World!"
        }
    ]
    )

print(message.content[0].text)