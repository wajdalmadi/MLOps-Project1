"""Write app/drift_baseline.json from the same training split as src/train.py."""
import json
from bisect import bisect_right
from pathlib import Path

import numpy as np
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split

data = load_breast_cancer(as_frame=True)
train, _, _, _ = train_test_split(
    data.data, data.target, test_size=0.2, random_state=42, stratify=data.target
)
features = {}
for name in train.columns:
    values = train[name].to_numpy()
    edges = sorted(set(np.quantile(values, np.linspace(0.1, 0.9, 9)).tolist()))
    counts = [0] * (len(edges) + 1)
    for value in values:
        counts[bisect_right(edges, value)] += 1
    features[name] = {"edges": edges, "proportions": [c / len(values) for c in counts]}

path = Path(__file__).resolve().parents[1] / "app" / "drift_baseline.json"
path.write_text(json.dumps({"rows": len(train), "features": features}, indent=1) + "\n")
print(f"Wrote {path} from {len(train)} training rows")
