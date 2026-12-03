from pathlib import Path

from datetime import datetime
import time
from dotenv import load_dotenv
import os, json, re
from opsagent.explain_log import analyze_log

from pydantic import ValidationError
from opsagent.schemas import LogAnalysis

load_dotenv()

AI_MODEL = os.getenv("OPSAGENT_MODEL")
# USD per million tokens pr 6/12-26
PRICES = {
    "claude-haiku-5-5": {
        "input_tokens": 0.10,
        "output_tokens": 0.50,
        "cache_creation_input_tokens": 0.125,
        "cache_read_input_tokens": 0.01,
    },
}
# En log fejler på årsag, hvis andelen af fundne keywords er under denne grænse
CAUSE_THRESHOLD = 0.5

def normalize(service_name: str) -> str:
    """Reduces a service name to the bare name: no .service suffix, instance or version."""
    name = service_name.lower().strip().removesuffix(".service")
    name = name.split("@")[0]
    return re.sub(r"[-\s]v?\d+(\.\d+)*(-main)?$", "", name)

def eval_promt(analysis: LogAnalysis, expected: dict) -> dict:
    severity_match = analysis.severity == expected["severity"]
    service_match = normalize(analysis.service) == normalize(expected["service"])
    cause_keywords = expected.get("cause_keywords", [])
    evidence = "\n".join(analysis.evidence).lower()
    cause_keyword_match = (
        sum(keyword.lower() in evidence for keyword in cause_keywords)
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
    for log_name, expected in expected_results.items():
        log_file = logs_list / log_name
        with open(log_file, "r") as lf:
            log_message = lf.read()
        try:
            start = time.perf_counter()
            analysis, usage = analyze_log(log_message)
            run_time = time.perf_counter() - start
            if analysis is None:
                results.append({
                    "log_file": log_file.name,
                    "error": "Log analysis returned None",
                    "eval_result": {
                        "severity_match": 0,
                        "service_match": 0,
                        "cause_keyword_match": 0,
                    },
                })
                continue
            eval_result = eval_promt(analysis, expected)
            usage_dict = usage.model_dump(include={
                "input_tokens", "output_tokens",
                "cache_creation_input_tokens", "cache_read_input_tokens",
            })
            results.append({
                "log_file": log_file.name,
                "analysis": analysis.model_dump(),
                "expected": expected,
                "eval_result": eval_result,
                "seconds": round(run_time, 2),
                "usage": usage_dict,
                "cost_usd": cost_usd(usage_dict, AI_MODEL),
            })
        except ValidationError as ve:
            print(f"Validation error for {log_file.name}: {ve}")
            results.append({
                "log_file": log_file.name,
                "error": str(ve),
                "eval_result": {
                    "severity_match": 0,
                    "service_match": 0,
                    "cause_keyword_match": 0,
                },
            })
    return results

def score_results(results: list) -> dict:
    """Scores the results based on the evaluation."""
    total = len(results)
    severity_matches = sum(r.get("eval_result", {}).get("severity_match", 0) for r in results)
    service_matches = sum(r.get("eval_result", {}).get("service_match", 0) for r in results)
    cause_keyword_matches = sum(
        r.get("eval_result", {}).get("cause_keyword_match", 0)
        for r in results
    )

    scores = {
        "severity_accuracy": severity_matches / total if total else 0,
        "service_accuracy": service_matches / total if total else 0,
        "cause_keyword_accuracy": cause_keyword_matches / total if total else 0
    }
    scores["total_accuracy"] = sum(scores.values()) / len(scores)
    return scores

def failed_logs(results: list) -> list:
    """Lists the logs that failed, and which fields they failed on."""
    failed = []
    for result in results:
        evaluation = result["eval_result"]
        fields = []
        if not evaluation["severity_match"]:
            fields.append("severity")
        if not evaluation["service_match"]:
            fields.append("service")
        if evaluation["cause_keyword_match"] < CAUSE_THRESHOLD:
            fields.append("cause")
        if fields:
            failed.append({"log_file": result["log_file"], "failed_fields": fields})
    return failed

def usage_total(results: list):
    """Calculates the total usage from the results."""
    total_usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "seconds": 0,
    }
    for result in results:
        values = {**result.get("usage", {}), "seconds": result.get("seconds", 0)}
        for key in total_usage.keys():
            total_usage[key] += values.get(key) or 0
    total_usage["seconds"] = round(total_usage["seconds"], 2)
    return total_usage

def cost_usd(usage: dict, model: str) -> float:
    prices = PRICES[model]
    return sum((usage.get(k) or 0) * price for k, price in prices.items()) / 1_000_000

def save_results(scores: dict, failed: list, results: list, totals: dict) -> Path:
    """Saves a run to evals/results/<timestamp>.json."""
    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    result_file = results_dir / f"{datetime.now():%Y-%m-%dT%H-%M-%S}.json"
    run = {"model": AI_MODEL, "scores": scores, "failed": failed, "results": results, "totals": totals}
    with open(result_file, "w", encoding="utf-8") as jsn:
        json.dump(run, jsn, indent=2, ensure_ascii=False)
    return result_file

if __name__ == "__main__":
    if AI_MODEL not in PRICES:
        raise ValueError(f"No pricing configured for model: {AI_MODEL}")
    logs_list = get_logs()

    expected_results = get_expected_results()
    results = analyze_logs(logs_list, expected_results)
    scores = score_results(results)
    failed = failed_logs(results)
    totals = usage_total(results)
    totals["cost_usd"] = cost_usd(totals, AI_MODEL)
    result_file = save_results(scores, failed, results, totals)

    print(json.dumps(scores, indent=2, ensure_ascii=False))
    print(json.dumps(totals, indent=2, ensure_ascii=False))
    print(f"\nFejlede logs: {len(failed)}/{len(results)}")
    for entry in failed:
        print(f"  {entry['log_file']}: {', '.join(entry['failed_fields'])}")
    print(f"\nGemt i {result_file}")
