import os

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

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