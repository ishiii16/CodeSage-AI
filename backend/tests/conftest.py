import pytest

from app import config
from app.core.ml_scorer import clear_model_cache
from app.db import configure_db, init_db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_codesage.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setattr(config, "DATABASE_URL", db_url)
    configure_db(db_url)
    init_db()
    clear_model_cache()
    yield db_file
