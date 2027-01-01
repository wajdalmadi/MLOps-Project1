"""HTTP wrapper around llm.agent.run so Prometheus can scrape a running agent."""

import logging
import os

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from . import metrics
from .agent import run

app = FastAPI(title="Breast Cancer Agent")
logger = logging.getLogger(__name__)


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    # Wider than the 1000-character guardrail so the guardrail records the refusal.
    question: str = Field(min_length=1, max_length=5000)
    features: dict[str, float] | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def scrape():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/ask")
def ask(body: Ask):
    try:
        return run(
            body.question,
            body.features,
            tracing=os.getenv("AGENT_TRACING", "1") == "1",
        )
    except Exception as exc:
        metrics.ERRORS.labels("exception").inc()
        # The exception type only: messages could echo user input.
        logger.error("Agent failed: %s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="The agent failed.") from None
