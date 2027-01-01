"""Prometheus metrics and input-drift monitoring for the Part 1 API."""

import json
import math
import threading
import time
from bisect import bisect_right
from collections import deque
from pathlib import Path

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.core import GaugeMetricFamily

REQUESTS = Counter(
    "api_requests_total", "HTTP requests.", ["method", "endpoint", "status"]
)
DURATION = Histogram(
    "api_request_duration_seconds",
    "HTTP request duration in seconds.",
    ["endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
PREDICTIONS = Counter("model_predictions_total", "Predictions by class.", ["label"])

BASELINE_PATH = Path(__file__).with_name("drift_baseline.json")
WINDOW_SIZE = 500
MIN_SAMPLES = 200
EPSILON = 1e-4


def psi(expected, actual):
    """Population Stability Index between two lists of bin proportions."""
    return sum(
        (max(a, EPSILON) - max(e, EPSILON))
        * math.log(max(a, EPSILON) / max(e, EPSILON))
        for e, a in zip(expected, actual)
    )


class DriftMonitor:
    """PSI of each feature over the last WINDOW_SIZE predicted rows."""

    def __init__(self, baseline, window_size=WINDOW_SIZE, min_samples=MIN_SAMPLES):
        self.features = baseline["features"]
        self.min_samples = min_samples
        self.rows = deque(maxlen=window_size)
        self.lock = threading.Lock()

    def add(self, features):
        with self.lock:
            self.rows.append(dict(features))

    def reset(self):
        with self.lock:
            self.rows.clear()

    def scores(self):
        with self.lock:
            rows = list(self.rows)
        if len(rows) < self.min_samples:
            return {}
        result = {}
        for name, spec in self.features.items():
            counts = [0] * len(spec["proportions"])
            for row in rows:
                counts[bisect_right(spec["edges"], row[name])] += 1
            result[name] = psi(spec["proportions"], [c / len(rows) for c in counts])
        return result

    def collect(self):
        """Called by Prometheus on every scrape."""
        scores = self.scores()
        yield GaugeMetricFamily(
            "model_drift_window_samples",
            "Rows currently in the drift window.",
            value=len(self.rows),
        )
        # Below MIN_SAMPLES no PSI is exported: a small sample would look like drift.
        per_feature = GaugeMetricFamily(
            "model_drift_psi", "PSI against the training split.", labels=["feature"]
        )
        for name, value in scores.items():
            per_feature.add_metric([name], value)
        yield per_feature
        maximum = GaugeMetricFamily("model_drift_psi_max", "Largest feature PSI.")
        if scores:
            maximum.add_metric([], max(scores.values()))
        yield maximum


drift = DriftMonitor(json.loads(BASELINE_PATH.read_text(encoding="utf-8")))
REGISTRY.register(drift)


def instrument(app: FastAPI):
    @app.middleware("http")
    async def measure(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            # The route template keeps label values bounded.
            route = request.scope.get("route")
            endpoint = getattr(route, "path", "unmatched")
            if endpoint != "/metrics":
                REQUESTS.labels(request.method, endpoint, str(status)).inc()
                DURATION.labels(endpoint).observe(time.perf_counter() - start)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
