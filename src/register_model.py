
import mlflow
from mlflow.tracking import MlflowClient

# 1. Model Configuration
MODEL_NAME = "BreastCancerClassifier"

RUN_ID = "d5058781f237458081b197ca5e31976e"

MODEL_URI = f"runs:/{RUN_ID}/model"

# 2. Connect to MLflow
client = MlflowClient()

print("Registering approved model...")

# 3. Register Model
registered_model = mlflow.register_model(
    model_uri=MODEL_URI,
    name=MODEL_NAME
)

# 4. Wait until registration is ready
client = MlflowClient()

client.set_model_version_tag(
    name=MODEL_NAME,
    version=registered_model.version,
    key="promotion_status",
    value="APPROVED"
)

# 5. Create an Alias
client.set_registered_model_alias(
    name=MODEL_NAME,
    alias="approved",
    version=registered_model.version
)

# 6. Display Registration Information
print("\n========== MODEL REGISTRY ==========")

print("Model Name:", MODEL_NAME)
print("Model Version:", registered_model.version)
print("Source Run ID:", RUN_ID)
print("Alias: approved")
print("Status: READY")

print("\nModel registered successfully!")
