from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic
import os, subprocess, json, re
from opsagent.explain_log import analyze_log

from pydantic import ValidationError
from opsagent.schemas import LogAnalysis

load_dotenv()

AI_MODEL = os.getenv("OPSAGENT_MODEL")

client = Anthropic()

def normalize(service_name: str) -> str:
    """Normalizes the service name by removing the .service suffix and converting to lowercase."""
    return service_name.lower().strip().removesuffix(".service")

def eval_promt(analysis: LogAnalysis, expected: dict) -> dict:
    severity_match = analysis.severity == expected["severity"]
    service_match = normalize(analysis.service) == normalize(expected["service"])
    cause_keywords = expected.get("cause_keywords", [])
    probable_cause = analysis.probable_cause.lower()
    cause_keyword_match = (
        sum(keyword.lower() in probable_cause for keyword in cause_keywords)
        / len(cause_keywords)
        if cause_keywords
        else 1.0
    )

    return {"severity_match": severity_match, "service_match": service_match, "cause_keyword_match": cause_keyword_match}

def get_logs() -> Path:
    """Returns the path to the logs directory."""
    logs_list = Path(__file__).parent / "logs"
    return logs_list

def get_expected_results() -> dict:
    """Returns the expected results."""
    expected_file = Path(__file__).parent / "expected.json"
    with open(expected_file, "r") as jsn:
        expected_results = json.load(jsn)
    return expected_results

def analyze_logs(logs_list: Path, expected_results: dict) -> list:
    """Analyzes logs and compares them to expected results."""
    results = []
    for log_file in logs_list.iterdir():
        if log_file.is_file() and log_file.suffix == ".log":
            with open(log_file, "r") as lf:
                log_message = lf.read()
            try:
                analysis = analyze_log(log_message)
                expected = expected_results.get(log_file.name, {})
                eval_result = eval_promt(analysis, expected)
                results.append({
                    "log_file": log_file.name,
                    "analysis": analysis.model_dump(),
                    "expected": expected,
                    "eval_result": eval_result
                })
            except ValidationError as ve:
                print(f"Validation error for {log_file.name}: {ve}")
                results.append({
                    "log_file": log_file.name,
                    "error": str(ve)
                })
    return results



if __name__ == "__main__":
    logs_list = get_logs()

    expected_results = get_expected_results()
    results = analyze_logs(logs_list, expected_results)
    print(json.dumps(results, indent=2, ensure_ascii=False))
