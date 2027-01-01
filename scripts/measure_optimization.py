"""Measure LLM_SKIP_SINGLE_CANDIDATE before and after against a live LLM.

Set LLM_BASE_URL (and API_BASE_URL for prediction questions), then:
    python -m scripts.measure_optimization --repeats 5 [--ollama-cpu]
--ollama-cpu also reads the Ollama container's CPU counter through kubectl.
Writes reports/optimization.json. Stops if any LLM call fails.
"""
import argparse
import json
import os
import statistics
import subprocess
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


def ollama_cpu_seconds():
    """Cumulative CPU seconds used by the Ollama container (cgroup v2)."""
    output = subprocess.run(
        ["kubectl", "exec", "-n", "llm-serving", "deploy/ollama", "-c", "ollama",
         "--", "cat", "/sys/fs/cgroup/cpu.stat"],
        check=True, capture_output=True, text=True, timeout=30,
    ).stdout
    return int(dict(line.split() for line in output.splitlines())["usage_usec"]) / 1e6


def measure(skip, repeats, client, cpu=False):
    os.environ["LLM_SKIP_SINGLE_CANDIDATE"] = "1" if skip else "0"
    model = chat_config()[1]
    before = tokens("input", model), tokens("output", model)
    latencies, answers, calls = [], {}, 0
    cpu_start = ollama_cpu_seconds() if cpu else None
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
    cpu_used = {}
    if cpu:
        cpu_used["ollama_cpu_seconds"] = round(ollama_cpu_seconds() - cpu_start, 2)
    return {
        "requests": len(latencies),
        "llm_calls": calls,
        "input_tokens": tokens("input", model) - before[0],
        "output_tokens": tokens("output", model) - before[1],
        "median_seconds": round(statistics.median(latencies), 3),
        "mean_seconds": round(statistics.fmean(latencies), 3),
        "total_seconds": round(sum(latencies), 3),
        **cpu_used,
    }, answers


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--ollama-cpu", action="store_true")
    args = parser.parse_args()
    if not chat_config()[0]:
        raise SystemExit("Set LLM_BASE_URL first.")
    single = sum(len(retrieve(q, False)) == 1 for q in QUESTIONS)
    with httpx.Client(trust_env=False) as client:
        run(QUESTIONS[2], tracing=False, client=client)  # warm-up, not counted
        baseline, first = measure(False, args.repeats, client, args.ollama_cpu)
        optimised, second = measure(True, args.repeats, client, args.ollama_cpu)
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
