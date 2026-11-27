from fastapi.testclient import TestClient

from app import config
from app.db import configure_db, init_db
from app.main import app


def test_analysis_persists_across_engine_restart_and_ranks_by_severity(tmp_path, monkeypatch):
    db_file = tmp_path / "persist.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setattr(config, "DATABASE_URL", db_url)
    configure_db(db_url)
    init_db()

    sample_code = (
        "import os\n"
        "import subprocess\n\n"
        "def run_cmd(user_input):\n"
        "    if user_input:\n"
        "        subprocess.Popen(user_input, shell=True)\n"
        "    return undefined_var\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        resp = client.post("/api/analyze", files={"file": ("vuln.py", sample_code)})
        assert resp.status_code == 200
        created = resp.json()
        run_id = created["run_id"]
        assert created["findings_count"] >= 3

    # Simulate server restart by disposing and rebinding SQLAlchemy engine to the same SQLite file
    configure_db(db_url)
    init_db()

    with TestClient(app) as client:
        runs = client.get("/api/runs")
        assert runs.status_code == 200
        assert any(r["run_id"] == run_id for r in runs.json())

        run_detail = client.get(f"/api/runs/{run_id}")
        assert run_detail.status_code == 200
        assert run_detail.json()["filename"] == "vuln.py"

        ranked = client.get(f"/api/runs/{run_id}/findings?sort=severity")
        assert ranked.status_code == 200
        findings = ranked.json()
        scores = [f["baseline_score"] for f in findings]
        assert scores == sorted(scores, reverse=True)
        assert findings[0]["severity"] in {"CRITICAL", "HIGH"}

        first_id = findings[0]["id"]
        fb = client.post(f"/api/findings/{first_id}/feedback", json={"label": "tp"})
        assert fb.status_code == 200
        assert fb.json()["feedback"] == "tp"

        exp = client.post(f"/api/findings/{first_id}/explain")
        assert exp.status_code == 200
        assert exp.json()["source"] == "deterministic"
        assert findings[0]["rule_id"] in exp.json()["explanation"]

        csv_resp = client.get(f"/api/runs/{run_id}/report.csv")
        assert csv_resp.status_code == 200
        assert "finding_id,tool,rule_id" in csv_resp.text

        html_resp = client.get(f"/api/runs/{run_id}/report.html")
        assert html_resp.status_code == 200
        assert "CodeSage AI Analysis Report" in html_resp.text
