import json

from dotenv import load_dotenv
from anthropic import Anthropic
import os

from opsagent.tools.disk import check_disk, CHECK_DISK_TOOL
from opsagent.tools.processes import top_processes, TOP_PROCESSES_TOOL
from opsagent.tools.logs import read_log, READ_LOG_TOOL


load_dotenv()
AI_MODEL = os.getenv("OPSAGENT_MODEL")
MAX_ROUNDS = 5
client = Anthropic()

TOOL_FUNCTIONS = {
    "check_disk": check_disk,
    "top_processes": top_processes,
    "read_log": read_log,
}
TOOL_SCHEMAS = [CHECK_DISK_TOOL, TOP_PROCESSES_TOOL, READ_LOG_TOOL]

def run_tool(tool_name, tool_input):
    if tool_name not in TOOL_FUNCTIONS:
        raise ValueError(f"Ukendt værktøj: {tool_name}")
    return TOOL_FUNCTIONS[tool_name](**tool_input)

def run_tools(message):
    tool_requests = [
        block for block in message.content if block.type == "tool_use"
    ]
    tool_result_blocks = []

    for tool_request in tool_requests:
        try:
            tool_output = run_tool(tool_request.name, tool_request.input)
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,
                "content": json.dumps(tool_output),
                "is_error": False
            }
        except Exception as e:
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": tool_request.id,
                "content": f"Error: {e}",
                "is_error": True
            }
        tool_result_blocks.append(tool_result_block)
    return tool_result_blocks

def agent_chat(message: str) -> str:
    conversation = [{"role": "user", "content": message}]

    for round_no in range(1, MAX_ROUNDS + 1):
        response = client.messages.create(
            model=AI_MODEL,
            max_tokens=5000,
            tools=TOOL_SCHEMAS,
            messages=conversation,
        )

        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")

        conversation.append({"role": "assistant", "content": response.content})
        conversation.append({"role": "user", "content": run_tools(response)})

    raise RuntimeError(f"Agenten blev ikke færdig inden for {MAX_ROUNDS} runder")


if __name__ == "__main__":
    print(agent_chat("Er der nogle fejl i cron?"))

