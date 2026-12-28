# Live agent integration verification

Run date — 28 December 2026

Model — qwen2.5:1.5b, served by the existing Ollama deployment in Minikube.

MLflow experiment — AI381-Agent-Live

## Tested code and scope

The run used PR 5 head 5e6adcf787f86afaaa45d316023181f4d1dcdcc3 plus the
structured-selection correction included in this branch. The original PR
returned invalid_selection with the real model and did not pass the live demo.
This record applies to the corrected code. Rahaf's original commits remain in
the branch history.

The LLM selects a reference document. The agent's application logic decides
when to call the Part 1 classifier. Prediction values come from that classifier.
The model does not supply or change the classifier's result.

The Part 1 API was started from the isolated project snapshot with the saved
production model and scikit-learn 1.9.1. The classification example used row 0
of the public scikit-learn breast-cancer dataset. The endpoint was checked
before the demo. The real model was warmed once before the two integration
cases.

## Results

| Case | Expected route | Persisted spans | Input tokens | Output tokens | Total tokens |
|---|---|---|---:|---:|---:|
| Arabic input-fields question | reference | agent, retrieve, llm | 84 | 8 | 92 |
| English classification with public example | predict | agent, retrieve, predict, llm | 90 | 8 | 98 |

Reference trace

```text
tr-43459243995f90ac189c0a0e33c95180
```

Prediction trace

```text
tr-63740d439a36df8a1eb63db3d7b25dbd
```

The returned document IDs were features and labels. Both cases recorded
llm_status=ok. The classifier returned class_id=0, label=Malignant and
probability_malignant=0.9999999938818932 for the public example. The demo
checked equality against a second direct POST /predict and the stored tool
output. This verifies integration and consistency for the two cases. It is
not an accuracy evaluation or medical guidance.

Fourteen existing agent tests and four added structured-selection tests passed
before the live demo. A second Python process reloaded both traces after the
demo exited and verified token counts, totals, model identity and span names.
The final verification message confirmed the real model, API parity, persisted
traces and token usage. Latency and monetary cost were not measured in this
run.

## Trace-read warnings

The recorded run emitted temporary warnings about unreadable span data while
asynchronous trace writes were pending. Polling subsequently retrieved both
traces, and the independent process verified them again. The demo in this
branch now passes flush=True to get_trace. The mocked integration test checks
that option. The flush change was made after the recorded live run. The full
local test suite subsequently passed with 34 tests, including this regression
check, and the CI lint command passed. Container build and security scans must
still run in GitHub Actions for the integration branch.

## Evidence files

The local run saved live-demo.log, live-verification.json,
structured-selection.patch and format-fix.json in the operator's evidence
directory. The trace IDs above identify the records to inspect in MLflow.
The tracking database and service logs stay outside Git.
