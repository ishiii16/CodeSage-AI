from __future__ import annotations

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.normalizers import normalize_all
from app.core.patch_mapper import finding_matches_patch, parse_bug_patch
from app.core.runners import run_bandit, run_ruff


def main() -> None:
    data_dir = BACKEND_DIR.parent / "data"
    repo = data_dir / "repos" / "cookiecutter"
    bugs_dir = data_dir / "bugsinpy" / "projects" / "cookiecutter" / "bugs"

    for bug_dir in sorted(bugs_dir.iterdir(), key=lambda p: int(p.name)):
        info = dict(
            line.split("=", 1)
            for line in (bug_dir / "bug.info").read_text(encoding="utf-8").splitlines()
            if "=" in line
        )
        buggy_commit = info["buggy_commit_id"].strip().strip('"')
        patch_text = (bug_dir / "bug_patch.txt").read_text(encoding="utf-8", errors="replace")
        changed = parse_bug_patch(patch_text)

        subprocess.run(
            ["git", "-C", str(repo), "checkout", "-f", buggy_commit],
            check=True,
            capture_output=True,
        )
        ruff_res = run_ruff(repo, select="E,W,F,B,S,SIM,C90,PL")
        bandit_res = run_bandit(repo)
        findings = normalize_all(ruff_res.findings_raw, bandit_res.findings_raw, repo)
        matched = [
            f
            for f in findings
            if finding_matches_patch(f.file_path, f.line_start, f.line_end, changed, tolerance=3)
        ]
        print(f"Bug {bug_dir.name} ({buggy_commit[:8]}): changed={changed}")
        print(f"  Total findings={len(findings)}, matched_on_patch={len(matched)}")
        for m in matched[:5]:
            print(f"    -> [{m.tool}:{m.rule_id}] {m.file_path}:{m.line_start} - {m.message}")


if __name__ == "__main__":
    main()
