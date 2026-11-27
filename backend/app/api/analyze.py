from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.sandbox import run_sandbox
from app.core.upload_validation import (
    UploadValidationError,
    read_limited,
    safe_extract_zip,
    save_python_file,
    validate_filename,
)

router = APIRouter(prefix="/api")


@router.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    try:
        safe_name, ext = validate_filename(file.filename)
        data = await read_limited(file)
        run_id = uuid4().hex

        with run_sandbox() as sandbox:
            if ext == ".py":
                paths = save_python_file(data, safe_name, sandbox)
            else:
                paths = safe_extract_zip(data, sandbox)
            # Day 3: Ruff and Bandit will run here, inside the sandbox
            files = [p.relative_to(sandbox).as_posix() for p in paths]
    except UploadValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    return {"run_id": run_id, "status": "accepted", "files": files}