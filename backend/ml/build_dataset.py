from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import config
from app.core.features import FEATURE_COLUMNS, attach_finding_metrics, build_feature_dataframe
from app.core.metrics import compute_project_metrics
from app.core.normalizers import normalize_all
from app.core.patch_mapper import finding_matches_patch, parse_bug_patch
from app.core.ranker import score_baseline
from app.core.runners import run_bandit, run_ruff


def _parse_bug_info(info_path: Path) -> dict[str, str]:
    info: dict[str, str] = {}
    for line in info_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip().strip('"')
    return info


def _collect_target_files(repo: Path, changed_files: list[str], extra_negatives: int = 2) -> list[Path]:
    targets: list[Path] = []
    seen: set[Path] = set()
    for rel in changed_files:
        if not rel.endswith(".py"):
            continue
        candidate = (repo / rel).resolve()
        if candidate.is_file() and candidate not in seen:
            targets.append(candidate)
            seen.add(candidate)

    if not targets:
        return []

    added = 0
    for py_file in sorted(repo.rglob("*.py")):
        resolved = py_file.resolve()
        if resolved in seen:
            continue
        rel_str = resolved.relative_to(repo.resolve()).as_posix()
        if "/.git/" in rel_str or "setup.py" in rel_str:
            continue
        targets.append(resolved)
        seen.add(resolved)
        added += 1
        if added >= extra_negatives:
            break
    return targets


def _copy_targets_to_temp(repo: Path, targets: list[Path], tmp_root: Path) -> list[Path]:
    repo_root = repo.resolve()
    copied: list[Path] = []
    for src in targets:
        rel = src.resolve().relative_to(repo_root)
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(dst)
    return copied


def _build_bugsinpy_rows(data_dir: Path) -> list[dict]:
    bugsinpy_projects = data_dir / "bugsinpy" / "projects"
    repos_dir = data_dir / "repos"
    rows: list[dict] = []

    if not bugsinpy_projects.exists() or not repos_dir.exists():
        return rows

    for repo_dir in sorted(repos_dir.iterdir()):
        if not repo_dir.is_dir():
            continue
        project = repo_dir.name
        bugs_dir = bugsinpy_projects / project / "bugs"
        if not bugs_dir.exists():
            continue

        bug_dirs = sorted(
            [p for p in bugs_dir.iterdir() if p.is_dir() and p.name.isdigit()],
            key=lambda p: int(p.name),
        )
        print(f"[build_dataset] Scanning {project} ({len(bug_dirs)} bugs)...")

        for bug_dir in bug_dirs:
            info_path = bug_dir / "bug.info"
            patch_path = bug_dir / "bug_patch.txt"
            if not info_path.exists() or not patch_path.exists():
                continue

            info = _parse_bug_info(info_path)
            commit_id = info.get("buggy_commit_id", "")
            if not commit_id:
                continue

            patch_text = patch_path.read_text(encoding="utf-8", errors="replace")
            changed_by_file = parse_bug_patch(patch_text)
            if not changed_by_file:
                continue

            checkout = subprocess.run(
                ["git", "-C", str(repo_dir), "checkout", "-f", commit_id],
                capture_output=True,
                text=True,
                check=False,
            )
            if checkout.returncode != 0:
                continue

            targets = _collect_target_files(repo_dir, list(changed_by_file.keys()), extra_negatives=2)
            if not targets:
                continue

            with tempfile.TemporaryDirectory(prefix=f"cs_{project}_") as tmp_dir:
                tmp_root = Path(tmp_dir).resolve()
                copied = _copy_targets_to_temp(repo_dir, targets, tmp_root)
                ruff_res = run_ruff(tmp_root, timeout=20)
                bandit_res = run_bandit(tmp_root, timeout=20)
                findings = normalize_all(ruff_res.findings_raw, bandit_res.findings_raw, tmp_root)
                if not findings:
                    continue

                metrics_by_file = compute_project_metrics(tmp_root, files=copied)
                attach_finding_metrics(findings, metrics_by_file)
                score_baseline(findings)
                feat_df = build_feature_dataframe(findings, metrics_by_file=metrics_by_file)

                # Determine which functions contain patch-changed lines for function-level backup
                patch_funcs: set[tuple[str, str]] = set()
                for rel_file, lines in changed_by_file.items():
                    fm = metrics_by_file.get(rel_file)
                    if fm is None:
                        continue
                    for fn in fm.functions:
                        if any(fn.start_line <= ln <= fn.end_line for ln in lines):
                            patch_funcs.add((rel_file, fn.name))

                for idx, finding in enumerate(findings):
                    line_match = finding_matches_patch(
                        finding.file_path,
                        finding.line_start,
                        finding.line_end,
                        changed_by_file,
                        tolerance=5,
                    )
                    fn_name = (finding.metrics or {}).get("func_name")
                    func_match = bool(fn_name and (finding.file_path, fn_name) in patch_funcs)
                    label = 1 if (line_match or func_match) else 0

                    row = {col: float(feat_df.iloc[idx][col]) for col in FEATURE_COLUMNS}
                    row.update(
                        {
                            "project": project,
                            "bug_id": int(bug_dir.name),
                            "tool": finding.tool,
                            "rule_id": finding.rule_id,
                            "category": finding.category,
                            "severity": finding.severity,
                            "file_path": finding.file_path,
                            "line_start": finding.line_start,
                            "baseline_score": finding.baseline_score,
                            "label": label,
                            "source": "bugsinpy",
                        }
                    )
                    rows.append(row)

    return rows


def assign_project_split(df: pd.DataFrame) -> pd.DataFrame:
    """Assign deterministic project-level train/test split (~70/30 rows & positives)."""
    stats = (
        df.groupby("project")["label"]
        .agg(total="count", pos="sum")
        .sort_values(["pos", "total"], ascending=[False, False])
    )
    total_rows = int(len(df))
    total_pos = int(df["label"].sum())

    # Greedily select ~25-35% of rows and positives for held-out test, keeping >=50% projects in train
    test_projects: set[str] = set()
    test_rows = 0
    test_pos = 0
    projects = list(stats.index)
    # Pick every 3rd project in descending order (starting index 1) for balanced held-out diversity
    for idx, proj in enumerate(projects):
        if idx % 3 == 1 and len(projects) - len(test_projects) > max(2, len(projects) // 2):
            r_cnt = int(stats.loc[proj, "total"])
            p_cnt = int(stats.loc[proj, "pos"])
            if (test_rows + r_cnt) <= total_rows * 0.40 and (test_pos + p_cnt) <= total_pos * 0.45:
                test_projects.add(proj)
                test_rows += r_cnt
                test_pos += p_cnt

    if not test_projects and len(projects) >= 2:
        test_projects.add(projects[-1])

    df = df.copy()
    df["split"] = df["project"].apply(lambda p: "test" if p in test_projects else "train")
    return df


def main() -> None:
    data_dir = config.DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    rows = _build_bugsinpy_rows(data_dir)
    if not rows:
        raise RuntimeError("No BugsInPy rows extracted. Ensure data/bugsinpy and data/repos are populated.")

    df = pd.DataFrame(rows)
    # Deduplicate identical static-analyzer findings per project/file/rule/line keeping positive label if any
    df = (
        df.sort_values("label", ascending=False)
        .drop_duplicates(subset=["project", "file_path", "rule_id", "line_start"], keep="first")
        .reset_index(drop=True)
    )

    df = assign_project_split(df)
    out_path = config.DATASET_PATH
    df.to_parquet(out_path, index=False)

    print(f"[build_dataset] Saved {len(df)} rows to {out_path}")
    print(df.groupby(["split", "project"])["label"].agg(["count", "sum"]).to_string())


if __name__ == "__main__":
    main()
