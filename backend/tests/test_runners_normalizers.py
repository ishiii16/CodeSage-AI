import json
from pathlib import Path

from app.core.normalizers import (
    normalize_all,
    normalize_bandit_output,
    normalize_ruff_output,
)
from app.core.runners import run_bandit, run_ruff
from app.schemas import Finding

FIXTURES = Path(__file__).parent / "fixtures"


def test_runners_produce_raw_findings(tmp_path: Path):
    sample = tmp_path / "sample.py"
    sample.write_text(
        "import os\nimport subprocess\n\ndef f(x=[]):\n    subprocess.Popen(x, shell=True)\n    return y\n",
        encoding="utf-8",
    )
    ruff_res = run_ruff(tmp_path)
    bandit_res = run_bandit(tmp_path)

    assert ruff_res.error is None
    assert not ruff_res.timed_out
    assert any(item.get("code") == "F401" for item in ruff_res.findings_raw)
    assert any(item.get("code") == "B006" for item in ruff_res.findings_raw)

    assert bandit_res.error is None
    assert not bandit_res.timed_out
    assert any(item.get("test_id") == "B602" for item in bandit_res.findings_raw)


def test_runner_timeout_handled(tmp_path: Path, monkeypatch):
    import subprocess
    from app.core import runners

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=1)

    monkeypatch.setattr(runners.subprocess, "run", fake_run)
    res = run_ruff(tmp_path, timeout=1)
    assert res.timed_out is True
    assert "timed out" in (res.error or "")


def test_normalizers_produce_identical_finding_shape(tmp_path: Path):
    root = Path("/tmp/sandbox")
    ruff_raw = json.loads((FIXTURES / "ruff_sample.json").read_text(encoding="utf-8"))
    bandit_raw = json.loads((FIXTURES / "bandit_sample.json").read_text(encoding="utf-8"))

    ruff_findings = normalize_ruff_output(ruff_raw, root)
    bandit_findings = normalize_bandit_output(bandit_raw, root)
    combined = normalize_all(ruff_raw, bandit_raw, root)

    assert len(ruff_findings) == 3
    assert len(bandit_findings) == 1
    assert len(combined) == 4

    expected_keys = set(Finding.model_fields.keys())
    for item in combined:
        assert isinstance(item, Finding)
        assert set(item.model_dump().keys()) == expected_keys
        assert item.file_path == "pkg/app.py"
        assert item.line_start >= 1
        assert item.line_end >= item.line_start
        assert item.severity in {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"}
        assert item.confidence in {"HIGH", "MEDIUM", "LOW"}
