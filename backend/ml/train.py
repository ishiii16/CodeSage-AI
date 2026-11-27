from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import config
from app.core.features import FEATURE_COLUMNS


def precision_at_k(y_true: np.ndarray, y_score: np.ndarray, k: int) -> float:
    if len(y_true) == 0 or k <= 0:
        return 0.0
    k_eff = min(k, len(y_true))
    order = np.argsort(-y_score, kind="mergesort")[:k_eff]
    return float(np.mean(y_true[order]))


def recall_at_k(y_true: np.ndarray, y_score: np.ndarray, k: int) -> float:
    positives = float(np.sum(y_true))
    if positives <= 0 or k <= 0:
        return 0.0
    k_eff = min(k, len(y_true))
    order = np.argsort(-y_score, kind="mergesort")[:k_eff]
    return float(np.sum(y_true[order]) / positives)


def evaluate_predictions(y_true: np.ndarray, y_score: np.ndarray) -> dict[str, float]:
    has_both = len(np.unique(y_true)) > 1
    pr_auc = float(average_precision_score(y_true, y_score)) if has_both else 0.0
    roc_auc = float(roc_auc_score(y_true, y_score)) if has_both else 0.5
    return {
        "pr_auc": round(pr_auc, 4),
        "roc_auc": round(roc_auc, 4),
        "precision_at_5": round(precision_at_k(y_true, y_score, 5), 4),
        "precision_at_10": round(precision_at_k(y_true, y_score, 10), 4),
        "precision_at_20": round(precision_at_k(y_true, y_score, 20), 4),
        "recall_at_20": round(recall_at_k(y_true, y_score, 20), 4),
    }


def _compute_global_shap(model: Any, X_test: pd.DataFrame) -> dict[str, float]:
    if X_test.empty:
        return {}
    try:
        import shap

        sample = X_test.iloc[: min(200, len(X_test))]
        estimator = model
        X_in = sample
        if hasattr(model, "named_steps"):
            steps = list(model.named_steps.values())
            estimator = steps[-1]
            for tr in steps[:-1]:
                X_in = tr.transform(X_in)

        cls_name = type(estimator).__name__
        if "Forest" in cls_name or "GradientBoosting" in cls_name or "Tree" in cls_name:
            explainer = shap.TreeExplainer(estimator)
            vals = explainer.shap_values(X_in)
        elif "Logistic" in cls_name:
            explainer = shap.LinearExplainer(estimator, np.zeros((1, X_in.shape[1])))
            vals = explainer.shap_values(X_in)
        else:
            return {}

        arr = np.asarray(vals)
        if arr.ndim == 3:
            arr = arr[:, :, 1]
        mean_abs = np.mean(np.abs(arr), axis=0)
        pairs = sorted(
            ((col, round(float(val), 4)) for col, val in zip(X_test.columns, mean_abs)),
            key=lambda kv: kv[1],
            reverse=True,
        )
        return dict(pairs[:10])
    except Exception:
        return {}


def train_and_evaluate(
    dataset_path: Path | None = None,
    model_path: Path | None = None,
    metrics_path: Path | None = None,
) -> dict[str, Any]:
    ds_path = dataset_path or config.DATASET_PATH
    out_model = model_path or config.MODEL_PATH
    out_metrics = metrics_path or config.METRICS_PATH
    out_model.parent.mkdir(parents=True, exist_ok=True)
    out_metrics.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(ds_path)
    train_df = df[df["split"] == "train"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    X_train = train_df[FEATURE_COLUMNS].fillna(0.0)
    y_train = train_df["label"].astype(int).to_numpy()
    X_test = test_df[FEATURE_COLUMNS].fillna(0.0)
    y_test = test_df["label"].astype(int).to_numpy()

    baseline_scores = test_df["baseline_score"].astype(float).to_numpy()
    baseline_metrics = evaluate_predictions(y_test, baseline_scores)

    candidates = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=150,
            max_depth=5,
            learning_rate=0.06,
            class_weight="balanced",
            random_state=42,
        ),
    }

    trained: dict[str, Any] = {}
    model_results: dict[str, dict[str, float]] = {}

    for name, clf in candidates.items():
        clf.fit(X_train, y_train)
        probs = clf.predict_proba(X_test)[:, 1]
        model_results[name] = evaluate_predictions(y_test, probs)
        trained[name] = clf

    selected_name = max(
        model_results.keys(),
        key=lambda n: (model_results[n]["pr_auc"], model_results[n]["precision_at_10"]),
    )
    selected_model = trained[selected_name]
    shap_summary = _compute_global_shap(selected_model, X_test)

    joblib.dump(
        {
            "model": selected_model,
            "model_name": selected_name,
            "feature_columns": FEATURE_COLUMNS,
        },
        out_model,
    )

    report = {
        "selected_model": selected_name,
        "feature_columns": FEATURE_COLUMNS,
        "dataset_summary": {
            "total_rows": int(len(df)),
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "train_positives": int(y_train.sum()),
            "test_positives": int(y_test.sum()),
            "train_projects": sorted(train_df["project"].unique().tolist()),
            "test_projects": sorted(test_df["project"].unique().tolist()),
        },
        "baseline": baseline_metrics,
        "models": model_results,
        "shap_summary": shap_summary,
    }
    out_metrics.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    report = train_and_evaluate()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
