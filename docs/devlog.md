# Devlog

## Day 1
- Built: /api/health, React page calling it, first pytest
- Broke:
- Learned:

## Day 2
- Built: `/api/analyze` upload endpoint, `run_sandbox` temp workspace cleanup, `upload_validation` (`.py`/`.zip` extension check, size/file-count limits, UTF-8/binary checks, zip-slip/symlink/zip-bomb protections), and 17 upload/sandbox tests in `tests/test_upload.py`
- Broke: `pip freeze` ran outside `.venv` and dumped 365 global packages into `requirements.txt`, an extra `frontend/requirements.txt` and empty `backend/pytest` file were created
- Learned: Always verify `(.venv)` is active before freezing dependencies, and keep `pytest.ini` (`pythonpath = .`) so test imports resolve cleanly

## Day 3
- Built: `app/core/runners.py` (`run_ruff`, `run_bandit` with JSON output & timeout handling) and `app/core/patch_mapper.py` + `scripts/spike_bugsinpy.py`
- Learned: Day 3 spike on `cookiecutter` confirmed unified-diff patch mapping matches static findings (`bandit:B602` on Bug 4); scoping per-bug extraction to patch-touched files plus sampled negatives keeps dataset generation under 1s/bug.

## Day 4
- Built: `app/schemas.py` (`Finding`, `RunSummary`, `RunDetail`, `FeedbackRequest`, `ModelEvaluationResponse`, `ExplanationResponse`), `app/core/normalizers.py`, JSON fixtures, and `tests/test_runners_normalizers.py`

## Day 5
- Built: `app/core/metrics.py` (`radon` + Python `ast` file/function LOC, cyclomatic complexity, nesting depth, parameter count) and `app/core/features.py` (`build_feature_dataframe` with 20 canonical features) + `tests/test_metrics_features.py`

## Days 6–7
- Built: `app/db.py`, `app/models.py`, `app/core/persistence.py`, `app/core/ranker.py`, `app/api/runs.py` (`/api/runs`, `/api/runs/{id}`, `/api/runs/{id}/findings?sort=severity`), and restart persistence test in `tests/test_runs_api.py`

## Days 8–10
- Built: `ml/build_dataset.py` across 8 BugsInPy projects (`1,086` rows, `161` positives, project-level split into 6 train / 2 held-out test projects saved to `data/dataset.parquet`) and `ml/train.py` comparing Logistic Regression, Random Forest, and HistGradientBoosting against the baseline.
- Learned: Logistic Regression achieved `0.3086` PR-AUC and `0.40` precision@10 on held-out `httpie` + `tqdm` vs baseline `0.1603` PR-AUC and `0.00` precision@10, with `func_complexity` and `func_loc` as top SHAP drivers.

## Days 11–14
- Built: `app/core/ml_scorer.py` (`sort=ml`, SHAP drivers), `/api/model/evaluation`, `app/core/reports.py` (CSV/HTML downloads), `app/core/explainer.py` (optional OpenAI-compatible LLM + deterministic fallback), React dashboard (`frontend/src/*`), `scripts/demo.py`, and `README.md`.
