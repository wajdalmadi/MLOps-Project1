"""Measure LLM_SKIP_SINGLE_CANDIDATE before and after against a live LLM.

Set LLM_BASE_URL (and API_BASE_URL for prediction questions), then:
    python -m scripts.measure_optimization --repeats 5
Writes reports/optimization.json. Stops if any LLM call fails.
"""
import argparse
import json
import os
import statistics
import time
from pathlib import Path

import httpx
from prometheus_client import REGISTRY

from llm.agent import chat_config, run
from llm.kb import retrieve

QUESTIONS = [
    "What features are needed?",
    "ما هي المدخلات؟",
    "What do malignant and benign probability mean?",
    "What dataset was used for training?",
    "How do I check health?",
    "What does probability_malignant mean?",
]


def tokens(kind, model):
    name = f"llm_{kind}_tokens_total"
    return REGISTRY.get_sample_value(name, {"model": model}) or 0


def measure(skip, repeats, client):
    os.environ["LLM_SKIP_SINGLE_CANDIDATE"] = "1" if skip else "0"
    model = chat_config()[1]
    before = tokens("input", model), tokens("output", model)
    latencies, answers, calls = [], {}, 0
    for _ in range(repeats):
        for question in QUESTIONS:
            start = time.perf_counter()
            result = run(question, tracing=False, client=client)
            latencies.append(time.perf_counter() - start)
            state = result.get("llm_status")
            if state not in {"ok", "skipped"}:
                raise SystemExit(f"LLM call failed ({state}); nothing was written.")
            calls += state == "ok"
            answers[question] = result["answer"]
    return {
        "requests": len(latencies),
        "llm_calls": calls,
        "input_tokens": tokens("input", model) - before[0],
        "output_tokens": tokens("output", model) - before[1],
        "median_seconds": round(statistics.median(latencies), 3),
        "mean_seconds": round(statistics.fmean(latencies), 3),
        "total_seconds": round(sum(latencies), 3),
    }, answers


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if not chat_config()[0]:
        raise SystemExit("Set LLM_BASE_URL first.")
    single = sum(len(retrieve(q, False)) == 1 for q in QUESTIONS)
    with httpx.Client(trust_env=False) as client:
        run(QUESTIONS[2], tracing=False, client=client)  # warm-up, not counted
        baseline, first = measure(False, args.repeats, client)
        optimised, second = measure(True, args.repeats, client)
    report = {
        "model": chat_config()[1],
        "questions": len(QUESTIONS),
        "single_candidate_questions": single,
        "baseline": baseline,
        "optimised": optimised,
        "identical_answers": first == second,
    }
    path = Path("reports/optimization.json")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
