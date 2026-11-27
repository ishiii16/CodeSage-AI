import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
DATA_DIR = Path(os.getenv("CODESAGE_DATA_DIR", str(PROJECT_ROOT / "data")))
MODELS_DIR = DATA_DIR / "models"
DATASET_PATH = Path(os.getenv("CODESAGE_DATASET_PATH", str(DATA_DIR / "dataset.parquet")))
MODEL_PATH = Path(os.getenv("CODESAGE_MODEL_PATH", str(MODELS_DIR / "model.joblib")))
METRICS_PATH = Path(os.getenv("CODESAGE_METRICS_PATH", str(MODELS_DIR / "metrics.json")))
DATABASE_URL = os.getenv(
    "CODESAGE_DATABASE_URL",
    f"sqlite:///{(DATA_DIR / 'codesage.db').as_posix()}",
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024            # 5 MB per upload
MAX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024     # 20 MB total after unzip
MAX_FILES_IN_ZIP = 200
ALLOWED_UPLOAD_EXTENSIONS = {".py", ".zip"}

TOOL_TIMEOUT_SECONDS = int(os.getenv("CODESAGE_TOOL_TIMEOUT", "30"))
RUFF_SELECT_RULES = os.getenv("CODESAGE_RUFF_SELECT", "E,W,F,B,S,SIM,C90")

# Optional LLM explainer settings (app runs cleanly when unset)
LLM_API_KEY = os.getenv("CODESAGE_LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
LLM_BASE_URL = os.getenv("CODESAGE_LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("CODESAGE_LLM_MODEL", "gpt-4o-mini")
