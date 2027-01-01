"""Agent and LLM metrics. Every label takes values from a small fixed set."""

from prometheus_client import Counter, Histogram

SECONDS = (0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 20, 30, 60)

REQUESTS = Counter("agent_requests_total", "Agent requests.", ["route", "status"])
ERRORS = Counter("agent_errors_total", "Failed agent requests.", ["reason"])
REQUEST_DURATION = Histogram(
    "agent_request_duration_seconds",
    "End-to-end agent time.",
    ["route"],
    buckets=SECONDS,
)
RETRIEVAL_DURATION = Histogram(
    "retrieval_duration_seconds",
    "Knowledge-base retrieval time.",
    buckets=(0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1),
)
LLM_REQUESTS = Counter("llm_requests_total", "LLM selection outcomes.", ["status"])
LLM_DURATION = Histogram(
    "llm_request_duration_seconds", "LLM call time.", buckets=SECONDS
)
INPUT_TOKENS = Counter(
    "llm_input_tokens_total", "Provider-reported input tokens.", ["model"]
)
OUTPUT_TOKENS = Counter(
    "llm_output_tokens_total", "Provider-reported output tokens.", ["model"]
)
USAGE_MISSING = Counter("llm_usage_unavailable_total", "Responses without token usage.")
TOOL_CALLS = Counter("tool_calls_total", "Tool calls.", ["tool", "outcome"])
GUARDRAIL_BLOCKS = Counter(
    "agent_guardrail_blocks_total", "Refusals by guardrail.", ["reason"]
)


def record_request(route, status, seconds):
    REQUESTS.labels(route, status).inc()
    REQUEST_DURATION.labels(route).observe(seconds)
    if status == "api_unavailable":
        ERRORS.labels(status).inc()


def record_llm(status, seconds):
    LLM_REQUESTS.labels(status).inc()
    if status != "unconfigured":  # no HTTP call was made
        LLM_DURATION.observe(seconds)


def record_tokens(model, counts):
    """Count only what the provider reported; never estimate."""
    if "input_tokens" not in counts or "output_tokens" not in counts:
        USAGE_MISSING.inc()
    if "input_tokens" in counts:
        INPUT_TOKENS.labels(model).inc(counts["input_tokens"])
    if "output_tokens" in counts:
        OUTPUT_TOKENS.labels(model).inc(counts["output_tokens"])
