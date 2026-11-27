from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app import config


@dataclass
class ToolRunResult:
    tool: str
    raw_output: Any
    exit_code: int | None = None
    timed_out: bool = False
    error: str | None = None
    findings_raw: list[dict[str, Any]] = field(default_factory=list)


def _venv_executable(name: str) -> str:
    """Resolve CLI executable next to current Python interpreter when available."""
    scripts_dir = Path(sys.executable).resolve().parent
    for suffix in (".exe", ""):
        candidate = scripts_dir / f"{name}{suffix}"
        if candidate.exists():
            return str(candidate)
    return name


def run_ruff(target: Path, timeout: int | None = None, select: str | None = None) -> ToolRunResult:
    """Run Ruff in JSON mode on target path with timeout protection."""
    timeout_s = timeout if timeout is not None else config.TOOL_TIMEOUT_SECONDS
    rules = select if select is not None else config.RUFF_SELECT_RULES
    cmd = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--output-format",
        "json",
        "--no-cache",
        "--isolated",
        "--select",
        rules,
        str(target),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolRunResult(
            tool="ruff",
            raw_output=[],
            timed_out=True,
            error=f"ruff timed out after {timeout_s}s",
        )
    except OSError as exc:
        return ToolRunResult(
            tool="ruff",
            raw_output=[],
            error=f"failed to invoke ruff: {exc}",
        )

    stdout = proc.stdout.strip()
    if not stdout:
        err = proc.stderr.strip() or None
        if proc.returncode not in (0, 1) and not err:
            err = f"ruff exited with code {proc.returncode}"
        return ToolRunResult(
            tool="ruff",
            raw_output=[],
            exit_code=proc.returncode,
            error=err,
            findings_raw=[],
        )

    try:
        parsed = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return ToolRunResult(
            tool="ruff",
            raw_output=stdout,
            exit_code=proc.returncode,
            error=f"ruff returned invalid JSON: {exc}",
        )

    items = parsed if isinstance(parsed, list) else []
    err = proc.stderr.strip() if proc.returncode not in (0, 1) else None
    return ToolRunResult(
        tool="ruff",
        raw_output=parsed,
        exit_code=proc.returncode,
        error=err,
        findings_raw=items,
    )


def run_bandit(target: Path, timeout: int | None = None) -> ToolRunResult:
    """Run Bandit recursively in JSON mode on target path with timeout protection."""
    timeout_s = timeout if timeout is not None else config.TOOL_TIMEOUT_SECONDS
    cmd = [
        sys.executable,
        "-m",
        "bandit",
        "-r",
        "-f",
        "json",
        "-q",
        str(target),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolRunResult(
            tool="bandit",
            raw_output={},
            timed_out=True,
            error=f"bandit timed out after {timeout_s}s",
        )
    except OSError as exc:
        return ToolRunResult(
            tool="bandit",
            raw_output={},
            error=f"failed to invoke bandit: {exc}",
        )

    stdout = proc.stdout.strip()
    if not stdout:
        err = proc.stderr.strip() or None
        if proc.returncode not in (0, 1) and not err:
            err = f"bandit exited with code {proc.returncode}"
        return ToolRunResult(
            tool="bandit",
            raw_output={},
            exit_code=proc.returncode,
            error=err,
            findings_raw=[],
        )

    try:
        parsed = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return ToolRunResult(
            tool="bandit",
            raw_output=stdout,
            exit_code=proc.returncode,
            error=f"bandit returned invalid JSON: {exc}",
        )

    results = parsed.get("results", []) if isinstance(parsed, dict) else []
    err = proc.stderr.strip() if proc.returncode not in (0, 1) else None
    return ToolRunResult(
        tool="bandit",
        raw_output=parsed,
        exit_code=proc.returncode,
        error=err,
        findings_raw=results,
    )
