from __future__ import annotations

import re
from dataclasses import dataclass

_DIFF_FILE_RE = re.compile(r"^---\s+(?:a/)?(.+)$")
_HUNK_RE = re.compile(r"^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@")


@dataclass
class PatchHunk:
    file_path: str
    old_start: int
    old_count: int
    changed_lines: set[int]


def parse_bug_patch(patch_text: str) -> dict[str, set[int]]:
    """
    Parse a unified diff (buggy -> fixed) and return a mapping of
    relative POSIX file path -> set of buggy-side line numbers touched by the patch.

    Removed lines ('-') map directly to their buggy line number.
    Pure-addition hunks map to the insertion anchor line in the buggy file.
    """
    changed_by_file: dict[str, set[int]] = {}
    current_file: str | None = None
    old_line = 0
    in_hunk = False

    for raw_line in patch_text.splitlines():
        if raw_line.startswith("diff --git "):
            in_hunk = False
            current_file = None
            continue

        file_match = _DIFF_FILE_RE.match(raw_line)
        if file_match and not raw_line.startswith("--- /dev/null"):
            candidate = file_match.group(1).strip().replace("\\", "/")
            if candidate.startswith("a/"):
                candidate = candidate[2:]
            current_file = candidate
            changed_by_file.setdefault(current_file, set())
            in_hunk = False
            continue

        if raw_line.startswith("+++ "):
            continue

        hunk_match = _HUNK_RE.match(raw_line)
        if hunk_match and current_file is not None:
            old_start = int(hunk_match.group(1))
            old_line = old_start
            in_hunk = True
            continue

        if not in_hunk or current_file is None:
            continue

        if raw_line.startswith("-"):
            changed_by_file[current_file].add(old_line)
            old_line += 1
        elif raw_line.startswith("+"):
            # Anchor pure insertions on the surrounding buggy line
            changed_by_file[current_file].add(max(1, old_line))
        elif raw_line.startswith(" "):
            old_line += 1

    return {k: v for k, v in changed_by_file.items() if v}


def finding_matches_patch(
    file_path: str,
    line_start: int,
    line_end: int,
    changed_by_file: dict[str, set[int]],
    tolerance: int = 2,
) -> bool:
    """Return True if a finding overlaps any patch-touched line within +/- tolerance."""
    norm = file_path.replace("\\", "/").lstrip("./")
    changed_lines = changed_by_file.get(norm)
    if not changed_lines:
        return False
    low = max(1, line_start - tolerance)
    high = max(line_start, line_end) + tolerance
    return any(low <= ln <= high for ln in changed_lines)
