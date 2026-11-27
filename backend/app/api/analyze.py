from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.features import attach_finding_metrics
from app.core.metrics import compute_project_metrics
from app.core.ml_scorer import score_ml
from app.core.normalizers import normalize_all
from app.core.persistence import save_run
from app.core.ranker import score_baseline, sort_findings
from app.core.runners import run_bandit, run_ruff
from app.core.sandbox import run_sandbox
from app.core.upload_validation import (
    UploadValidationError,
    read_limited,
    safe_extract_zip,
    save_python_file,
    validate_filename,
)
from app.db import get_db
from app.schemas import RunDetail

router = APIRouter(prefix="/api")


@router.post("/analyze", response_model=RunDetail)
async def analyze(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        safe_name, ext = validate_filename(file.filename)
        data = await read_limited(file)
        run_id = uuid4().hex

        with run_sandbox() as sandbox:
            if ext == ".py":
                paths = save_python_file(data, safe_name, sandbox)
            else:
                paths = safe_extract_zip(data, sandbox)

            files = sorted(p.relative_to(sandbox).as_posix() for p in paths)
            ruff_res = run_ruff(sandbox)
            bandit_res = run_bandit(sandbox)

            tool_errors = [
                err
                for err in (ruff_res.error, bandit_res.error)
                if err is not None
            ]

            findings = normalize_all(ruff_res.findings_raw, bandit_res.findings_raw, sandbox)
            metrics_by_file = compute_project_metrics(sandbox, files=paths)
            attach_finding_metrics(findings, metrics_by_file)
            score_baseline(findings)
            score_ml(findings)
            sort_mode = "ml" if any(f.ml_score is not None for f in findings) else "severity"
            findings = sort_findings(findings, sort=sort_mode)

            complexities = [m.avg_cc for m in metrics_by_file.values() if m.num_functions > 0]
            avg_complexity = round(sum(complexities) / len(complexities), 3) if complexities else 0.0

    except UploadValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    return save_run(
        db,
        run_id=run_id,
        filename=safe_name,
        status="accepted",
        files=files,
        tool_errors=tool_errors,
        avg_complexity=avg_complexity,
        findings=findings,
    )
