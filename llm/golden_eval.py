from unittest.mock import Mock, patch
import httpx
import json
import os
from pathlib import Path

from sklearn.datasets import load_breast_cancer

from .agent import run
from .guardrails import check_input


CASES_FILE = Path(__file__).parent / "golden" / "golden_cases.json"


def evaluate():
    with CASES_FILE.open("r", encoding="utf-8-sig") as file:
        dataset = json.load(file)

    results = []

    # 1. Guardrail evaluation
    for case in dataset["guardrail_cases"]:
        actual = check_input(case["input"])
        passed = (
            actual.allowed == case["allowed"]
            and actual.reason == case["reason"]
        )
        results.append({
            "id": case["id"],
            "type": "guardrail",
            "passed": passed,
            "actual": {
                "allowed": actual.allowed,
                "reason": actual.reason,
            },
        })

    env = {
        "LLM_CHAT_URL": "",
        "LLM_BASE_URL": "",
        "LLM_MODEL": "",
    }

    # 2. Agent / RAG / refusal evaluation
    with patch.dict(os.environ, env):
        for case in dataset["agent_cases"]:
            actual = run(case["question"], tracing=False)

            passed = (
                actual["status"] == case["expected_status"]
                and actual.get("source") == case["expected_source"]
            )

            results.append({
                "id": case["id"],
                "type": "agent",
                "passed": passed,
                "expected": {
                    "status": case["expected_status"],
                    "source": case["expected_source"],
                },
                "actual": {
                    "status": actual["status"],
                    "source": actual.get("source"),
                },
            })

        # Use a real dataset row with the exact 30 API features.
        row = load_breast_cancer(as_frame=True).data.iloc[0].to_dict()

        # 3. Prediction / Tool evaluation
        for case in dataset.get("prediction_cases", []):
            client = Mock()
            scenario = case["scenario"]

            if scenario == "successful_prediction":
                client.post.return_value.json.return_value = {
                    "class_id": case["expected_class_id"],
                    "label": case["expected_label"],
                    "probability_malignant": (
                        case["expected_probability_malignant"]
                    ),
                }
                actual = run(
                    "Predict",
                    row,
                    tracing=False,
                    client=client,
                )
                prediction = actual.get("prediction", {})

                passed = (
                    actual["status"] == case["expected_status"]
                    and prediction.get("class_id") == case["expected_class_id"]
                    and prediction.get("label") == case["expected_label"]
                    and prediction.get("probability_malignant")
                    == case["expected_probability_malignant"]
                    and client.post.called
                )

            elif scenario == "missing_features":
                actual = run(
                    "Classify",
                    tracing=False,
                    client=client,
                )
                passed = (
                    actual["status"] == case["expected_status"]
                    and not client.post.called
                )

            elif scenario == "api_outage":
                client.post.side_effect = httpx.TimeoutException("timeout")
                actual = run(
                    "Predict",
                    row,
                    tracing=False,
                    client=client,
                )
                passed = (
                    actual["status"] == case["expected_status"]
                    and "prediction" not in actual
                    and client.post.called
                )

            else:
                raise ValueError(f"Unknown prediction scenario: {scenario}")

            results.append({
                "id": case["id"],
                "type": "prediction",
                "scenario": scenario,
                "passed": passed,
                "expected_status": case["expected_status"],
                "actual_status": actual["status"],
            })

    passed_count = sum(item["passed"] for item in results)
    total = len(results)
    score = passed_count / total if total else 0
    threshold = dataset["scoring"]["minimum_score"]
    minimum_passes = int(total * threshold + 0.999999)

    report = {
        "dataset_version": dataset["version"],
        "passed": passed_count,
        "total": total,
        "score": round(score, 4),
        "minimum_score": threshold,
        "minimum_passes": minimum_passes,
        "gate": "PASS" if score >= threshold else "FAIL",
        "results": results,
    }

    print(json.dumps(report, indent=2, ensure_ascii=False))

    if score < threshold:
        raise SystemExit(1)


if __name__ == "__main__":
    evaluate()
