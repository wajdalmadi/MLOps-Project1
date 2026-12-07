
import os
import joblib
import pandas as pd
import mlflow
import mlflow.sklearn

from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report
)

# 1. Configure MLflow
mlflow.set_experiment("Breast_Cancer_Classification")

# 2. Load Dataset
data = load_breast_cancer(as_frame=True)

X = data.data
y = data.target

print("Dataset loaded successfully!")
print("Dataset shape:", X.shape)
print("Features:", X.shape[1])

print("\nClass distribution:")
print(y.value_counts())

# 3. Split Dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# 4. Define Models
models = {
    "Logistic Regression": Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(max_iter=1000))
    ]),

    "Random Forest": RandomForestClassifier(
        n_estimators=100,
        random_state=42
    )
}

# 5. Create Models Directory
os.makedirs("models", exist_ok=True)

results = []

# 6. Train, Evaluate and Track Models
for name, model in models.items():

    print(f"\nTraining {name}...")

    with mlflow.start_run(run_name=name):

        # Train Model
        model.fit(X_train, y_train)

        # Make Predictions
        predictions = model.predict(X_test)

        # Calculate Metrics
        metrics = {
            "Accuracy": accuracy_score(y_test, predictions),

            "Malignant_Precision": precision_score(
                y_test, predictions, pos_label=0
            ),

            "Malignant_Recall": recall_score(
                y_test, predictions, pos_label=0
            ),

            "Malignant_F1": f1_score(
                y_test, predictions, pos_label=0
            )
        }

        # Log Model Parameters
        mlflow.log_param("model_name", name)
        mlflow.log_param("training_samples", len(X_train))
        mlflow.log_param("test_samples", len(X_test))
        mlflow.log_param("random_state", 42)

        if name == "Random Forest":
            mlflow.log_param("n_estimators", 100)

        if name == "Logistic Regression":
            mlflow.log_param("max_iter", 1000)

        # Log Metrics
        mlflow.log_metrics(metrics)

        # Log Model Artifact
        mlflow.sklearn.log_model(
         model,
         name="model",
         serialization_format="skops",
         skops_trusted_types=[
        "sklearn.tree._tree.Tree"
         ]
         )        

        # Print Results
        print(metrics)

        print("\nClassification Report:")
        print(classification_report(
            y_test,
            predictions,
            labels=[0, 1],
            target_names=["Malignant", "Benign"]
        ))

        # Save Model Locally
        filename = name.lower().replace(" ", "_") + ".joblib"

        joblib.dump(
            model,
            f"models/{filename}"
        )

        results.append({
            "Model": name,
            **metrics
        })

# 7. Compare Models
results_df = pd.DataFrame(results)

print("\n========== MODEL COMPARISON ==========")
print(results_df.to_string(index=False))

# 8. Save Comparison Results
results_df.to_csv(
    "models/model_results.csv",
    index=False
)

print("\nModels and results saved successfully!")
print("MLflow tracking completed!")
