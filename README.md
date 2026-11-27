# CodeSage AI

AI-assisted Python static analysis and risk triage platform combining **Ruff** and **Bandit** findings, **AST/Radon** complexity metrics, **SQLite** persistence, and an **ML risk ranker** trained on BugsInPy historical bug patches.

## Features

- **Sandboxed Upload & Analysis (`POST /api/analyze`)**: Accepts `.py` or `.zip` archives with zip-slip, symlink, size, and file-count protections.
- **Unified Findings Schema (`app/schemas.py`)**: Normalizes Ruff and Bandit JSON outputs into one canonical `Finding` shape with code snippets.
- **AST & Radon Feature Extraction (`app/core/metrics.py`, `app/core/features.py`)**: Computes file LOC/SLOC, cyclomatic complexity, enclosing function length, nesting depth, parameter count, and finding density.
- **Persistence & Triage (`app/models.py`, `app/api/runs.py`)**: Persists runs, findings, triage feedback (`tp`/`fp`/`ignored`), and explanations in SQLite across restarts.
- **ML Risk Ranking & SHAP (`ml/build_dataset.py`, `ml/train.py`, `app/core/ml_scorer.py`)**: Evaluates Logistic Regression, Random Forest, and HistGradientBoosting against a severity baseline on project-level held-out splits (`PR-AUC`, `precision@k`), with per-finding SHAP drivers.
- **Reports & Optional LLM Explainer**: Export CSV/HTML reports and generate finding explanations using an OpenAI-compatible LLM when configured, or deterministic context-aware explanations when LLM is off.
- **React Dashboard (`frontend/`)**: Upload files, browse run history, filter/sort findings, inspect code snippets + SHAP drivers, submit triage feedback, and export reports.

## Quickstart

### Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Tests & Demo

```bash
cd backend
pytest -v
python scripts/demo.py
```

## Optional Environment Variables

- `CODESAGE_DATABASE_URL`: SQLAlchemy URL (defaults to `sqlite:///.../data/codesage.db`)
- `CODESAGE_LLM_API_KEY` (or `OPENAI_API_KEY`): Enables LLM explanations; if unset, deterministic explanations are used.
- `CODESAGE_LLM_BASE_URL` / `CODESAGE_LLM_MODEL`: Override OpenAI-compatible endpoint/model.
