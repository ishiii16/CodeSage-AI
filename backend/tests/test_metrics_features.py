from pathlib import Path

import pandas as pd

from app.core.features import FEATURE_COLUMNS, attach_finding_metrics, build_feature_dataframe
from app.core.metrics import compute_project_metrics, metrics_for_line
from app.core.normalizers import normalize_all
from app.core.runners import run_bandit, run_ruff


def test_metrics_and_feature_dataframe(tmp_path: Path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    target = pkg / "logic.py"
    target.write_text(
        "import os\n"
        "import subprocess\n\n"
        "def risky(items, flag=True):\n"
        "    if flag:\n"
        "        for item in items:\n"
        "            if item > 0:\n"
        "                subprocess.Popen(str(item), shell=True)\n"
        "    return missing_var\n",
        encoding="utf-8",
    )

    ruff_res = run_ruff(tmp_path)
    bandit_res = run_bandit(tmp_path)
    findings = normalize_all(ruff_res.findings_raw, bandit_res.findings_raw, tmp_path)
    metrics_by_file = compute_project_metrics(tmp_path)

    assert "pkg/logic.py" in metrics_by_file
    fm = metrics_by_file["pkg/logic.py"]
    assert fm.num_functions == 1
    assert fm.max_cc >= 4
    assert fm.functions[0].max_nesting_depth == 3
    assert fm.functions[0].num_params == 2

    line_m = metrics_for_line(fm, 8)
    assert line_m["in_function"] == 1
    assert line_m["func_name"] == "risky"
    assert line_m["max_nesting_depth"] == 3

    attach_finding_metrics(findings, metrics_by_file)
    df = build_feature_dataframe(findings, metrics_by_file=metrics_by_file)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == FEATURE_COLUMNS
    assert len(df) == len(findings)
    assert not df.isna().any().any()
    assert (df["in_function"] == 1.0).any()
