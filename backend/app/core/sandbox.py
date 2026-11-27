import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def run_sandbox():
    """Create a temp folder for one analysis run and always delete it."""
    sandbox = Path(tempfile.mkdtemp(prefix="codesage_")).resolve()
    try:
        yield sandbox
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)