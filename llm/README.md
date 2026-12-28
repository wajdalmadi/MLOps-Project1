# AI381 Part 2 | Agent and tracing

The agent runs separately from the existing FastAPI service. Only Part 1 knows
the production model and class mapping. Reusing it preserves preprocessing,
probability semantics and model updates. The LLM ranks reference excerpts.
It cannot set the prediction, fill missing values or generate a diagnosis.

## Run from the repository root

Use Python 3.12 in a clean virtual environment. The scikit-learn pin matches
the saved Part 1 estimator. Use public de-identified examples only.

    python -m pip install -r llm/requirements.txt
    python -m unittest discover -s tests -p "test_agent*.py" -v
    python -m unittest discover -s tests -p "test_structured_selection.py" -v
    python -m uvicorn app.main:app --port 8000

In a second terminal with the same environment, run the API smoke test.

    python -m llm.demo --api-only

It retrieves an Arabic document and sends row 0 of the public scikit-learn
dataset through the typed tool. This mode disables tracing and LLM calls. It
uses the highest lexical match. No input row is written to disk.

## Full demo with Student 1

Run MLflow in a separate terminal outside the repository to keep its database
and artifacts out of Git.

    python -m mlflow server --host 127.0.0.1 --port 5000

From PowerShell on the laptop that has access to Minikube, check the
current context and services before forwarding. If Part 1 is running via
uvicorn on 8000, skip its port forward. Use separate terminals for each
forward and keep them open. Do not start another model.

    kubectl config current-context
    kubectl -n llm-serving get endpoints ollama
    kubectl -n default get endpoints breast-cancer-api
    kubectl -n llm-serving port-forward svc/ollama 11435:11434
    kubectl -n default port-forward svc/breast-cancer-api 8000:8000

From the repository root in a new PowerShell terminal:

    $env:MLFLOW_TRACKING_URI = "http://127.0.0.1:5000"
    $env:API_BASE_URL = "http://127.0.0.1:8000"
    $env:LLM_BASE_URL = "http://127.0.0.1:11435/v1"
    $env:LLM_MODEL = "qwen2.5:1.5b"
    Remove-Item Env:LLM_CHAT_URL -ErrorAction SilentlyContinue
    python -m llm.demo

For a process inside Kubernetes, set LLM_BASE_URL to
http://ollama.llm-serving.svc.cluster.local:11434/v1 and use a reachable
tracking URI. The legacy full LLM_CHAT_URL takes precedence over LLM_BASE_URL.

The demo checks GET /health and the served model list before inference.
It fails on fallback, an unexpected prediction on the Arabic reference
question, missing traces or disagreement between the English classification,
a second direct POST /predict and the recorded tool output. Open AI381-Agent
> Traces in MLflow and match both printed IDs. Save the two IDs, model ID,
timings and available token counts for the evaluation owner. A 2/2 result
checks integration only and does not measure classification accuracy.

## Verification record

[GitHub Actions on 66b5970](https://github.com/wajdalmadi/MLOps-Project1/actions/runs/52238118481)
passed Ruff, all 30 tests, both Trivy scans and the Docker build on 2026-12-28.
The 14 agent tests include a FastAPI test using the saved classifier and five
new checks using simulated services. CI logged three version warnings because
it loaded the 1.9.1 classifier with scikit-learn 1.10.0. Use the 1.9.1 pin in
llm/requirements.txt for the demo.

## Independent evaluation without Ollama

Start the Part 1 API as above. In a second terminal, with the same Python
environment, run the following commands. The SQLite database stays outside
the repository. No cluster access or model download is required.

    python -m llm.offline_eval

With MLFLOW_TRACKING_URI unset, the evaluator stores traces in
`~/ai381-offline.db`. To open this database in PowerShell:

    $db = (Join-Path $HOME "ai381-offline.db").Replace("\\", "/")
    python -m mlflow server --backend-store-uri "sqlite:///$db" --host 127.0.0.1 --port 5000

On Linux or macOS:

    python -m mlflow server --backend-store-uri "sqlite:///$HOME/ai381-offline.db" --host 127.0.0.1 --port 5000

If MLFLOW_TRACKING_URI is set, use the configured backend instead.
Open AI381-Agent-Offline in MLflow. The evaluation.json artifact maps each
case to its trace ID, route, status, span names and duration in milliseconds.
The HTTP chat fixture selects fixed excerpts and reports no token counts.
Timings are for the test environment and cannot measure Ollama latency.

### Results on 2026-12-28

MLflow 3.19.0 and scikit-learn 1.9.1 recorded run
`a485f38fbabb4fef8e0f2267c8af28dc` in a local SQLite store. A second process
retrieved all six traces and the report after the evaluator exited.

| Case | Expected outcome | Verified |
| --- | --- | --- |
| Arabic input question | features excerpt, no prediction | Yes |
| English classification, row 0 | matches direct POST /predict and tool span | Yes |
| Arabic classification, row 19 | matches direct POST /predict and tool span | Yes |
| Empty features | invalid_features, no tool call | Yes |
| Diagnosis request | refused, no tool call | Yes |
| Unrelated question | no_match, retrieval only | Yes |

These checks validate integration with the real Part 1 API and MLflow.
These offline traces are separate from the live verification below. They do
not establish live model selection or generation.

## Live verification with Student 1 on 2026-12-28

The real qwen2.5:1.5b service passed both demo cases after applying the
structured-selection fix. The original free-text selection returned
invalid_selection. The updated request constrains document_id to the available
reference keys and rejects unknown keys, extra JSON fields and malformed output.
The LLM span records its returned content and available token usage.

The 14 existing agent tests and four added selection tests passed before the
live run. A separate process then loaded both persisted traces and checked
positive token counts, totals and successful model selection. See
[the live verification record](../docs/student2-live-verification.md).

The demo now requests flush=True when retrieving a trace so pending asynchronous
writes finish before verification. The original recorded run used polling and
logged temporary trace-read warnings before both traces became readable.

## Interface for the team

- Student 1 supplies LLM_BASE_URL and LLM_MODEL for non-streaming chat
  completions. Only reference text and the question reach the model. For
  classification the query is fixed and no feature values are sent to the LLM.
  API_BASE_URL defaults to http://127.0.0.1:8000. Inside the cluster use
  http://breast-cancer-api.default.svc.cluster.local:8000.
- Student 3 can call run(question, features, blocked=True) from llm.agent
  to refuse before any tool or LLM call. The built-in phrase check is limited.
  For a reference question omit features. For classification use "Classify"
  or "صنف" and pass the feature dictionary. The CLI takes a full Part 1
  JSON body via --payload. See llm/tools.py for all 30 names.
- Student 4 can group root agent spans by route and status_code. Status values
  are ok, refused, invalid_features, no_match and api_unavailable. Children
  are retrieve (document_ids), predict (outcome and verified output), and
  llm (model, llm_status and mlflow.chat.tokenUsage when available).
  Measure latency from span durations. input_tokens, output_tokens and
  total_tokens are copied only when supplied. Missing usage is unknown.
  llm_status is ok, unconfigured, invalid_selection or unavailable. A fallback
  returns a local excerpt and preserves any valid backend result.
- Reference-only requests omit predict. Invalid classification input stops
  before retrieval. An API failure returns no prediction. Do not log patient
  data or put sensitive details in questions. Only de-identified demos belong
  on this tracking server because tool output is visible.

## Independent checks

    python -m llm.agent "What does probability_malignant mean?" --no-trace
    python -m llm.agent "Classify" --no-trace

The second command must return invalid_features. Reference search uses a
small bilingual keyword list and may miss paraphrases. This educational
project does not provide medical advice.
