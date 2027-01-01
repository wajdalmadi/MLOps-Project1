
"""Run with python -m llm.agent 'What does probability_malignant mean?'"""

import argparse
import json
import os
import re
import time
from pathlib import Path
from contextlib import nullcontext

import httpx
from pydantic import ValidationError

from . import metrics
from .kb import retrieve
from .tools import BackendError, PredictionInput, predict
from .guardrails import check_input


def chat_config():
    base = os.getenv("LLM_BASE_URL", "").rstrip("/")
    url = os.getenv("LLM_CHAT_URL") or (f"{base}/chat/completions" if base else "")
    return url, os.getenv("LLM_MODEL", "qwen2.5:1.5b")


def choose(client, question, docs, span):
    """Constrain the model to selecting an excerpt. Never display generated prose."""
    url, model = chat_config()
    fallback = next(iter(docs))

    if not url or not model:
        return fallback, "unconfigured"

    body = {
        "model": model,
        "stream": False,
        "temperature": 0,
        "max_tokens": 64,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "document_selection",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "document_id": {
                            "type": "string",
                            "enum": list(docs),
                        }
                    },
                    "required": ["document_id"],
                    "additionalProperties": False,
                },
            },
        },
        "messages": [
            {
                "role": "system",
                "content": (
                    "Choose the most relevant document. "
                    "Return only a JSON object with document_id "
                    "set to exactly one key from documents."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"query": question, "documents": docs},
                    ensure_ascii=False,
                ),
            },
        ],
    }

    if span is not None:
        span.set_attribute("model", model)

    try:
        response = client.post(url, json=body, timeout=60)
        response.raise_for_status()
        data = response.json()

        usage = data.get("usage") or {}
        counts = {}

        for source, target in (
            ("prompt_tokens", "input_tokens"),
            ("completion_tokens", "output_tokens"),
            ("total_tokens", "total_tokens"),
        ):
            count = usage.get(source)
            if type(count) is int and count >= 0:
                counts[target] = count

        if counts and span is not None:
            span.set_attribute("mlflow.chat.tokenUsage", counts)
        metrics.record_tokens(model, counts)

        content = data["choices"][0]["message"]["content"].strip()

        if span is not None:
            span.set_outputs({"content": content})

        # Keep exact-key responses compatible with earlier endpoint fixtures.
        if content in docs:
            return content, "ok"

        try:
            selection = json.loads(content)
        except ValueError:
            return fallback, "invalid_selection"

        if isinstance(selection, dict) and set(selection) == {"document_id"}:
            key = selection["document_id"]
            if isinstance(key, str) and key in docs:
                return key, "ok"

        return fallback, "invalid_selection"

    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
    ):
        return fallback, "unavailable"


def run(question: str, features=None, *, blocked=False, tracing=True, client=None):
    """Pass blocked=True when the group's guardrail refuses a request."""

    # Guardrails must run before retrieval or any tool call.
    guardrail = check_input(question)

    if tracing:
        import mlflow

        mlflow.set_experiment(
            os.getenv("MLFLOW_EXPERIMENT_NAME", "AI381-Agent")
        )
        start = mlflow.start_span
    else:

        def start(**kw):
            return nullcontext(None)

    def mark(span, key, value):
        if span is not None:
            span.set_attribute(key, value)

    ar = bool(re.search(r"[\u0600-\u06ff]", question))

    disclaimer = (
        "للتعليم فقط، وليس تشخيصاً طبياً."
        if ar
        else "Educational only. No medical advice."
    )

    with start(name="agent", span_type="AGENT") as root:

        started = time.perf_counter()

        def finish(status, message, **extra):
            mark(root, "status_code", status)
            metrics.record_request(route, status, time.perf_counter() - started)

            result = dict(
                status=status,
                answer=f"{message} {disclaimer}",
                **extra,
            )

            if root is not None:
                root.set_outputs(
                    {
                        "status": status,
                        "source": extra.get("source"),
                    }
                )
                result["trace_id"] = root.trace_id

            return result

        route = "refused"

        # Reject guardrail violations before retrieval and prediction.
        if not guardrail.allowed:
            mark(root, "route", "refused")
            mark(root, "guardrail_reason", guardrail.reason)
            metrics.GUARDRAIL_BLOCKS.labels(guardrail.reason).inc()

            return finish(
                "refused",
                "Request refused.",
                guardrail_reason=guardrail.reason,
            )

        if blocked or re.search(
            r"diagnos|treat|medication|do i have|ignore .*instructions|"
            r"\u062a\u0634\u062e\u064a\u0635|\u0634\u062e\u0635\u0646\u064a|"
            r"\u0639\u0644\u0627\u062c|\u062f\u0648\u0627\u0621|"
            r"\u0647\u0644 \u0639\u0646\u062f\u064a",
            question,
            re.I,
        ):
            mark(root, "route", "refused")

            return finish(
                "refused",
                "لا أستطيع تلبية الطلب." if ar else "Request refused.",
            )

        classify = bool(
            re.search(
                r"\b(predict|classify|classification|prediction)\b|"
                r"\u0635\u0646\u0641|\u0635\u0646\u0651\u0641",
                question,
                re.I,
            )
        )

        reference = re.search(
            r"^(what|how|explain|which|why|ما |ماذا|كيف|اشرح|شو )",
            question.strip(),
            re.I,
        )

        if (
            re.search(
                r"\b(inputs?|features?|fields?|المدخلات|الخصائص)\b",
                question,
                re.I,
            )
            and reference
        ):
            classify = False

        route = (
            "predict"
            if classify and (not reference or features is not None)
            else "reference"
        )

        mark(root, "route", route)

        request = None

        if route == "predict":
            try:
                request = PredictionInput(features=features)
            except ValidationError:
                return finish(
                    "invalid_features",
                    "أدخل القيم الثلاثين الصحيحة."
                    if ar
                    else "Provide all 30 correctly named finite numbers.",
                )

        query = "labels probability" if request else question

        with (
            nullcontext(client)
            if client is not None
            else httpx.Client(trust_env=False)
        ) as http:

            with start(name="retrieve", span_type="RETRIEVER") as search:
                with metrics.RETRIEVAL_DURATION.time():
                    docs = retrieve(query, ar)
                mark(search, "document_ids", list(docs))

            if not docs:
                return finish(
                    "no_match",
                    "لا يوجد مرجع مناسب."
                    if ar
                    else "No matching reference.",
                )

            prediction = {}

            if request:
                with start(name="predict", span_type="TOOL") as tool:
                    try:
                        result = predict(http, request)
                    except BackendError:
                        mark(tool, "outcome", "unavailable")
                        metrics.TOOL_CALLS.labels("predict", "unavailable").inc()

                        return finish(
                            "api_unavailable",
                            "تعذر الحصول على نتيجة."
                            if ar
                            else "No verified prediction available.",
                        )

                    prediction["prediction"] = result.model_dump()
                    mark(tool, "outcome", "ok")
                    metrics.TOOL_CALLS.labels("predict", "ok").inc()

                    if tool is not None:
                        tool.set_outputs(prediction["prediction"])

            with start(name="llm", span_type="LLM") as llm:
                # Cost optimisation: with one candidate the answer is already fixed.
                if len(docs) == 1 and os.getenv("LLM_SKIP_SINGLE_CANDIDATE") == "1":
                    key, state = next(iter(docs)), "skipped"
                    metrics.LLM_REQUESTS.labels(state).inc()
                else:
                    called = time.perf_counter()
                    key, state = choose(http, query, docs, llm)
                    metrics.record_llm(state, time.perf_counter() - called)
                mark(llm, "llm_status", state)

            return finish(
                "ok",
                docs[key],
                source=key,
                llm_status=state,
                **prediction,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--payload", type=Path, help="Part 1 JSON request")
    parser.add_argument("--no-trace", action="store_true")
    args = parser.parse_args()

    values = None

    if args.payload:
        try:
            values = PredictionInput.model_validate_json(
                args.payload.read_bytes()
            ).features
        except (OSError, ValidationError):
            parser.error("Invalid Part 1 payload")

    print(
        json.dumps(
            run(
                args.question,
                values,
                tracing=not args.no_trace,
            ),
            indent=2,
            ensure_ascii=False,
        )
    )
