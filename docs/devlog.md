# Devlog

## Day 1
- Built: /api/health, React page calling it, first pytest
- Broke:
- Learned:

## Day 2
- Built: `/api/analyze` upload endpoint, `run_sandbox` temp workspace cleanup, `upload_validation` (`.py`/`.zip` extension check, size/file-count limits, UTF-8/binary checks, zip-slip/symlink/zip-bomb protections), and 17 upload/sandbox tests in `tests/test_upload.py`
- Broke: `pip freeze` ran outside `.venv` and dumped 365 global packages into `requirements.txt`, an extra `frontend/requirements.txt` and empty `backend/pytest` file were created
- Learned: Always verify `(.venv)` is active before freezing dependencies, and keep `pytest.ini` (`pythonpath = .`) so test imports resolve cleanly
