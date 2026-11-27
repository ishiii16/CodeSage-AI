from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app

SAMPLE_PYTHON = '''import os
import pickle
import subprocess


def run_task(user_cmd, items=[]):
    if user_cmd:
        for item in items:
            if item:
                subprocess.Popen(user_cmd, shell=True)
    return pickle.loads(b"")
'''


def main() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        print("Health:", json.dumps(health))

        res = client.post("/api/analyze", files={"file": ("demo_sample.py", SAMPLE_PYTHON.encode("utf-8"))})
        res.raise_for_status()
        run = res.json()
        print(f"Run {run['run_id']}: {run['findings_count']} findings, avg_cc={run['avg_complexity']}")

        sort_mode = "ml" if health.get("ml_available") else "severity"
        ranked = client.get(f"/api/runs/{run['run_id']}/findings?sort={sort_mode}").json()
        for f in ranked[:5]:
            score = f["ml_score"] if f["ml_score"] is not None else f["baseline_score"]
            print(f"  [{f['severity']}] {f['tool']}:{f['rule_id']} line {f['line_start']} score={score:.3f} - {f['message']}")

        eval_data = client.get("/api/model/evaluation").json()
        print("Model evaluation available:", eval_data.get("available"), "selected:", eval_data.get("selected_model"))


if __name__ == "__main__":
    main()
