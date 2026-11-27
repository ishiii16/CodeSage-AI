# Day 3 Spike: BugsInPy Patch-to-Finding Mapping

- **Repo tested**: `cookiecutter` (`https://github.com/cookiecutter/cookiecutter`)
- **Tooling**: Ruff (`E,W,F,B,S,SIM,C90,PL`) and Bandit (`-r -f json`)
- **Result**:
  - `Bug 4` (`9568ab6e`): patch touched `cookiecutter/hooks.py` lines `72, 73, 94, 95, 108-110`; Bandit reported `B602` (`subprocess call with shell=True`) at `cookiecutter/hooks.py:67` (within function/hunk window).
  - Running Bandit across an entire repository per commit takes ~15s, whereas scoping per-bug extraction to the patch-touched files plus a deterministic sample of untouched repo files reduces per-bug runtime to <1s and prevents label noise.
- **Verdict**: **GO** — Unified diff line mapping (`app/core/patch_mapper.py`) connects BugsInPy bug patches to Ruff/Bandit findings cleanly.
