from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import joblib

from app import config
from app.core.features import FEATURE_COLUMNS, build_feature_dataframe
from app.schemas import Finding

_LOCK = threading.Lock()
_CACHED_ARTIFACT: dict[str, Any] | None = None
_CACHED_MTIME: float | None = None


def load_model_artifact(model_path: Path | None = None) -> dict[str, Any] | None:
    """Load and cache trained model bundle if present on disk."""
    global _CACHED_ARTIFACT, _CACHED_MTIME
    path = model_path or config.MODEL_PATH
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    with _LOCK:
        if _CACHED_ARTIFACT is not None and _CACHED_MTIME == mtime:
            return _CACHED_ARTIFACT
        loaded = joblib.load(path)
        if isinstance(loaded, dict) and "model" in loaded:
            _CACHED_ARTIFACT = loaded
        else:
            _CACHED_ARTIFACT = {"model": loaded, "feature_columns": FEATURE_COLUMNS, "model_name": "unknown"}
        _CACHED_MTIME = mtime
        return _CACHED_ARTIFACT


def clear_model_cache() -> None:
    global _CACHED_ARTIFACT, _CACHED_MTIME
    with _LOCK:
        _CACHED_ARTIFACT = None
        _CACHED_MTIME = None


def load_evaluation_metrics(metrics_path: Path | None = None) -> dict[str, Any] | None:
    path = metrics_path or config.METRICS_PATH
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _compute_shap_contributions(
    artifact: dict[str, Any],
    X_df,
) -> list[dict[str, float]] | None:
    """Best-effort per-finding SHAP contributions; returns None if unavailable."""
    model = artifact.get("model")
    if model is None or X_df.empty:
        return None
    try:
        import numpy as np
        import shap

        estimator = model
        X_input = X_df
        if hasattr(model, "named_steps"):
            # Unwrap sklearn Pipeline(scaler, clf)
            steps = list(model.named_steps.values())
            estimator = steps[-1]
            for transformer in steps[:-1]:
                X_input = transformer.transform(X_input)

        cls_name = type(estimator).__name__
        if "Forest" in cls_name or "GradientBoosting" in cls_name or "Tree" in cls_name:
            explainer = shap.TreeExplainer(estimator)
            vals = explainer.shap_values(X_input)
        elif "Logistic" in cls_name or "Linear" in cls_name:
            bg = np.zeros((1, X_input.shape[1]))
            explainer = shap.LinearExplainer(estimator, bg)
            vals = explainer.shap_values(X_input)
        else:
            return None

        arr = np.asarray(vals)
        if arr.ndim == 3:
            # Binary classifiers may return shape (n_samples, n_features, 2)
            arr = arr[:, :, 1]
        elif isinstance(vals, list) and len(vals) == 2:
            arr = np.asarray(vals[1])

        cols = list(X_df.columns)
        results: list[dict[str, float]] = []
        for row in arr:
            pairs = sorted(
                ((col, round(float(val), 4)) for col, val in zip(cols, row)),
                key=lambda item: abs(item[1]),
                reverse=True,
            )
            results.append(dict(pairs[:6]))
        return results
    except Exception:
        return None


def score_ml(findings: list[Finding], model_path: Path | None = None) -> list[Finding]:
    """Attach ml_score (and optional shap_values) when a trained model artifact is available."""
    if not findings:
        return findings
    artifact = load_model_artifact(model_path)
    if artifact is None:
        return findings

    model = artifact["model"]
    feature_cols = artifact.get("feature_columns", FEATURE_COLUMNS)
    df = build_feature_dataframe(findings)
    for col in feature_cols:
        if col not in df.columns:
            df[col] = 0.0
    X = df[feature_cols]

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(X)[:, 1]
    else:
        probs = model.predict(X)

    shap_rows = _compute_shap_contributions(artifact, X)

    for idx, finding in enumerate(findings):
        prob = round(float(max(0.0, min(1.0, probs[idx]))), 4)
        finding.ml_score = prob
        finding.final_score = prob
        if shap_rows is not None and idx < len(shap_rows):
            finding.shap_values = shap_rows[idx]

    return findings
