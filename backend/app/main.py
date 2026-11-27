from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api.analyze import router as analyze_router
from app.api.model import router as model_router
from app.api.runs import router as runs_router
from app.core.ml_scorer import load_model_artifact
from app.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CodeSage AI", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router)
app.include_router(runs_router)
app.include_router(model_router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "codesage-backend",
        "ml_available": load_model_artifact() is not None,
        "llm_enabled": bool(config.LLM_API_KEY),
    }
