import json
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app import config
from app.core.features import FEATURE_COLUMNS
from app.core.ml_scorer import clear_model_cache, score_ml
from app.main import app
from app.schemas import Finding
from ml.train import train_and_evaluate


def test_ml_training_scoring_and_evaluation_endpoint(tmp_path: Path, monkeypatch):
    rows = []
    for i in range(40):
        is_pos = i % 2 == 0
        row = {col: 0.0 for col in FEATURE_COLUMNS}
        row["tool_is_bandit"] = 1.0 if is_pos else 0.0
        row["severity_num"] = 4.0 if is_pos else 2.0
        row["confidence_num"] = 3.0 if is_pos else 2.0
        row["is_security"] = 1.0 if is_pos else 0.0
        row["is_style"] = 0.0 if is_pos else 1.0
        row["func_complexity"] = 8.0 if is_pos else 1.0
        row["file_loc"] = 120.0
        row["baseline_score"] = 0.85 if is_pos else 0.25
        row["project"] = "proj_test" if i >= 28 else "proj_train"
        row["split"] = "test" if i >= 28 else "train"
        row["label"] = 1 if is_pos else 0
        rows.append(row)

    ds_path = tmp_path / "dataset.parquet"
    model_path = tmp_path / "model.joblib"
    metrics_path = tmp_path / "metrics.json"
    pd.DataFrame(rows).to_parquet(ds_path, index=False)

    report = train_and_evaluate(dataset_path=ds_path, model_path=model_path, metrics_path=metrics_path)
    assert model_path.exists()
    assert metrics_path.exists()
    assert report["selected_model"] in {"logistic_regression", "random_forest", "hist_gradient_boosting"}
    assert report["models"][report["selected_model"]]["pr_auc"] > 0.8

    monkeypatch.setattr(config, "MODEL_PATH", model_path)
    monkeypatch.setattr(config, "METRICS_PATH", metrics_path)
    clear_model_cache()

    f_high = Finding(
        tool="bandit",
        rule_id="B602",
        category="security",
        severity="HIGH",
        confidence="HIGH",
        file_path="app.py",
        line_start=5,
        line_end=5,
        message="shell=True",
        baseline_score=0.85,
        metrics={"func_complexity": 8, "file_loc": 120},
    )
    f_low = Finding(
        tool="ruff",
        rule_id="F401",
        category="unused",
        severity="LOW",
        confidence="HIGH",
        file_path="app.py",
        line_start=1,
        line_end=1,
        message="unused import",
        baseline_score=0.25,
        metrics={"func_complexity": 1, "file_loc": 120},
    )
    scored = score_ml([f_low, f_high], model_path=model_path)
    assert scored[1].ml_score is not None and scored[0].ml_score is not None
    assert scored[1].ml_score > scored[0].ml_score

    with TestClient(app) as client:
        ev = client.get("/api/model/evaluation")
        assert ev.status_code == 200
        body = ev.json()
        assert body["available"] is True
        assert body["selected_model"] == report["selected_model"]

        sample = b"import os\nimport subprocess\n\ndef f(x):\n    subprocess.Popen(x, shell=True)\n"
        run_resp = client.post("/api/analyze", files={"file": ("ml_check.py", sample)})
        assert run_resp.status_code == 200
        run_id = run_resp.json()["run_id"]
        ml_findings = client.get(f"/api/runs/{run_id}/findings?sort=ml").json()
        assert ml_findings[0]["ml_score"] is not None
        ml_scores = [f["ml_score"] for f in ml_findings]
        assert ml_scores == sorted(ml_scores, reverse=True)
