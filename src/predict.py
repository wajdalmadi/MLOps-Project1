
import mlflow
import mlflow.sklearn

from sklearn.datasets import load_breast_cancer

# 1. Load model from MLflow Registry
model = mlflow.sklearn.load_model(
    "models:/BreastCancerClassifier@approved"
)

# 2. Load sample data
data = load_breast_cancer(as_frame=True)

sample = data.data.iloc[[0]]

# 3. Make prediction
prediction = model.predict(sample)[0]

label = "Malignant" if prediction == 0 else "Benign"

print("Model source: MLflow Model Registry")
print("Model: BreastCancerClassifier")
print("Alias: approved")
print("Prediction:", label)
print("Registry model loaded successfully!")
