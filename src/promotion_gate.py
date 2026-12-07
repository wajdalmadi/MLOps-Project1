
import os
import json
import joblib
import mlflow
import mlflow.sklearn

from mlflow.tracking import MlflowClient

# 1. Configuration
EXPERIMENT_NAME = "Breast_Cancer_Classification"

LOGISTIC_RUN_ID = "d5058781f237458081b197ca5e31976e"

MIN_MALIGNANT_RECALL = 0.95
MIN_MALIGNANT_F1 = 0.95

client = MlflowClient()

# 2. Get Experiment
experiment = client.get_experiment_by_name(EXPERIMENT_NAME)

if experiment is None:
    raise ValueError("Experiment not found!")

# 3. Get Logistic Regression Run
logistic_run = client.get_run(LOGISTIC_RUN_ID)

if logistic_run.info.experiment_id != experiment.experiment_id:
    raise ValueError("Run does not belong to the expected experiment!")

if logistic_run.info.status != "FINISHED":
    raise ValueError("Logistic Regression run is not finished!")

# 4. Get Latest Successful Random Forest Run
runs = client.search_runs(
    experiment_ids=[experiment.experiment_id],
    filter_string="attributes.status = 'FINISHED'",
    order_by=["attributes.start_time DESC"],
    max_results=100
)

random_forest_runs = [
    run for run in runs
    if run.info.run_name == "Random Forest"
]

if not random_forest_runs:
    raise ValueError("No successful Random Forest run found!")

random_forest_run = random_forest_runs[0]

# 5. Define Candidate Models
candidates = [
    logistic_run,
    random_forest_run
]

approved_models = []

print("\n========== PROMOTION GATE ==========")

# 6. Evaluate Each Model
for run in candidates:

    metrics = run.data.metrics

    recall = metrics["Malignant_Recall"]
    f1 = metrics["Malignant_F1"]

    passed = (
        recall >= MIN_MALIGNANT_RECALL
        and f1 >= MIN_MALIGNANT_F1
    )

    status = "APPROVED" if passed else "REJECTED"

    client.set_tag(
        run.info.run_id,
        "promotion_status",
        status
    )

    print(f"\nModel: {run.info.run_name}")
    print(f"Malignant Recall: {recall:.4f}")
    print(f"Malignant F1: {f1:.4f}")
    print(f"Gate Result: {status}")

    if passed:
        approved_models.append(run)

# 7. Select Best Approved Model
if not approved_models:

    print("\nNo model passed the Promotion Gate.")
    print("No production model was selected.")

    raise SystemExit(1)

best_model_run = max(
    approved_models,
    key=lambda run: (
        run.data.metrics["Malignant_Recall"],
        run.data.metrics["Malignant_F1"]
    )
)

# 8. Load Approved Model
model_uri = f"runs:/{best_model_run.info.run_id}/model"

production_model = mlflow.sklearn.load_model(model_uri)

# 9. Save Production Model
os.makedirs("models", exist_ok=True)

joblib.dump(
    production_model,
    "models/production_model.joblib"
)

# 10. Save Promotion Decision
decision = {
    "selected_model": best_model_run.info.run_name,
    "run_id": best_model_run.info.run_id,
    "promotion_status": "APPROVED",
    "malignant_recall": best_model_run.data.metrics[
        "Malignant_Recall"
    ],
    "malignant_f1": best_model_run.data.metrics[
        "Malignant_F1"
    ],
    "minimum_recall": MIN_MALIGNANT_RECALL,
    "minimum_f1": MIN_MALIGNANT_F1
}

decision_path = "models/promotion_decision.json"

with open(decision_path, "w") as file:
    json.dump(decision, file, indent=4)

# 11. Log Promotion Decision in MLflow
client.set_tag(
    best_model_run.info.run_id,
    "production_model",
    "true"
)

client.log_artifact(
    best_model_run.info.run_id,
    decision_path,
    artifact_path="promotion"
)

# 12. Final Result
print("\n========== FINAL DECISION ==========")
print("Selected Model:", best_model_run.info.run_name)
print("Promotion Status: APPROVED")
print("Production model saved successfully!")
print("File: models/production_model.joblib")
