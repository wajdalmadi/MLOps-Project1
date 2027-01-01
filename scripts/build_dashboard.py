"""Generate monitoring/grafana/dashboards/mlops.json."""
import json
from pathlib import Path

API = 'api_requests_total{endpoint="/predict"}'
DS = {"type": "prometheus", "uid": "prometheus"}
NAMESPACES = 'namespace=~"default|agent|llm-serving",container!="",container!="POD"'


def quantile(q, metric, by="le", extra=""):
    return f"histogram_quantile({q}, sum by ({by}) (rate({metric}_bucket{extra}[5m])))"


def latency(metric, extra=""):
    return [
        (quantile(q, metric, extra=extra), f"p{int(q * 100)}") for q in (0.5, 0.95, 0.99)
    ]


# title, unit, [(PromQL, legend)]
PANELS = [
    ("Total /predict requests", "short", [(f"sum({API})", "total")]),
    ("Request rate", "reqps",
     [("sum by (endpoint) (rate(api_requests_total[5m]))", "{{endpoint}}")]),
    ("Error ratio (5xx)", "percentunit",
     [("sli:api_error_ratio:rate5m or vector(0)", "5m")]),
    ("SLO: share of /predict under 250 ms (target 0.95)", "percentunit",
     [("sli:api_latency_good_ratio:rate5m", "5m")]),
    ("API latency", "s",
     latency("api_request_duration_seconds", '{endpoint="/predict"}')),
    ("Firing alerts", "short",
     [('sum by (alertname) (ALERTS{alertstate="firing"}) or vector(0)',
       "{{alertname}}")]),
    ("Container CPU (cores)", "short",
     [(f"sum by (namespace, container) (rate(container_cpu_usage_seconds_total"
       f"{{{NAMESPACES}}}[5m]))", "{{namespace}}/{{container}}")]),
    ("Container memory", "bytes",
     [(f"sum by (namespace, container) (container_memory_working_set_bytes"
       f"{{{NAMESPACES}}})", "{{namespace}}/{{container}}")]),
    ("Agent requests by status", "reqps",
     [("sum by (route, status) (rate(agent_requests_total[5m]))",
       "{{route}} {{status}}")]),
    ("LLM latency", "s", latency("llm_request_duration_seconds")),
    ("LLM tokens (increase over 5m)", "short",
     [("sum(increase(llm_input_tokens_total[5m]))", "input"),
      ("sum(increase(llm_output_tokens_total[5m]))", "output")]),
    ("LLM outcomes", "short",
     [("sum by (status) (increase(llm_requests_total[5m]))", "{{status}}")]),
    ("Tool calls", "short",
     [("sum by (tool, outcome) (increase(tool_calls_total[5m]))",
       "{{tool}} {{outcome}}")]),
    ("Retrieval latency", "s", latency("retrieval_duration_seconds")),
    ("Guardrail refusals", "short",
     [("sum by (reason) (increase(agent_guardrail_blocks_total[5m]))", "{{reason}}")]),
    ("Input drift: max PSI (alert above 0.25)", "short",
     [("model_drift_psi_max", "max PSI")]),
    ("Input drift: top 5 features", "short",
     [("topk(5, model_drift_psi)", "{{feature}}")]),
    ("Drift window rows (PSI needs 200)", "short",
     [("model_drift_window_samples", "rows")]),
]


def panel(index, title, unit, queries):
    return {
        "id": index + 1,
        "title": title,
        "type": "stat" if title.startswith("Total") else "timeseries",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 12, "x": 12 * (index % 2), "y": 8 * (index // 2)},
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
        "targets": [
            {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": "ABC"[i]}
            for i, (expr, legend) in enumerate(queries)
        ],
    }


dashboard = {
    "uid": "mlops-part2",
    "title": "Breast Cancer MLOps: service, agent, drift",
    "schemaVersion": 39,
    "refresh": "15s",
    "time": {"from": "now-1h", "to": "now"},
    "panels": [panel(i, *spec) for i, spec in enumerate(PANELS)],
}
out = Path(__file__).resolve().parents[1] / "monitoring/grafana/dashboards/mlops.json"
out.write_text(json.dumps(dashboard, indent=1) + "\n")
