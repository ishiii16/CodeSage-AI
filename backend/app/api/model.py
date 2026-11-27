from __future__ import annotations

from fastapi import APIRouter

from app.core.ml_scorer import load_evaluation_metrics
from app.schemas import ModelEvaluationResponse

router = APIRouter(prefix="/api")


@router.get("/model/evaluation", response_model=ModelEvaluationResponse)
def api_model_evaluation():
    metrics = load_evaluation_metrics()
    if not metrics:
        return ModelEvaluationResponse(available=False)
    return ModelEvaluationResponse(
        available=True,
        selected_model=metrics.get("selected_model"),
        feature_columns=metrics.get("feature_columns", []),
        dataset_summary=metrics.get("dataset_summary", {}),
        models=metrics.get("models", {}),
        baseline=metrics.get("baseline", {}),
        shap_summary=metrics.get("shap_summary", {}),
    )
