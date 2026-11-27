from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from radon.complexity import cc_visit
from radon.raw import analyze as raw_analyze

_NESTING_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.ExceptHandler,
)
if hasattr(ast, "TryStar"):
    _NESTING_NODES = _NESTING_NODES + (ast.TryStar,)
if hasattr(ast, "Match"):
    _NESTING_NODES = _NESTING_NODES + (ast.Match,)


@dataclass
class FunctionMetrics:
    name: str
    start_line: int
    end_line: int
    loc: int
    complexity: int
    max_nesting_depth: int
    num_params: int


@dataclass
class FileMetrics:
    file_path: str
    loc: int
    sloc: int
    comments: int
    blank: int
    num_functions: int
    max_cc: int
    avg_cc: float
    is_test_file: bool
    functions: list[FunctionMetrics] = field(default_factory=list)


def _is_test_path(rel_path: str) -> bool:
    lower = rel_path.replace("\\", "/").lower()
    parts = lower.split("/")
    filename = parts[-1]
    return (
        "tests" in parts
        or "test" in parts
        or filename.startswith("test_")
        or filename.endswith("_test.py")
    )


def _max_nesting_in_node(node: ast.AST, depth: int = 0) -> int:
    max_depth = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            # Nested definitions start their own scope; do not inflate parent depth
            continue
        next_depth = depth + 1 if isinstance(child, _NESTING_NODES) else depth
        max_depth = max(max_depth, _max_nesting_in_node(child, next_depth))
    return max_depth


def _count_params(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    args = node.args
    total = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
    if args.vararg is not None:
        total += 1
    if args.kwarg is not None:
        total += 1
    return total


def compute_file_metrics(source: str, rel_path: str) -> FileMetrics:
    """Compute raw LOC, cyclomatic complexity, and AST function metrics for Python source."""
    lines = source.splitlines()
    loc = len(lines)
    sloc = sum(1 for line in lines if line.strip() and not line.lstrip().startswith("#"))
    comments = sum(1 for line in lines if line.lstrip().startswith("#"))
    blank = sum(1 for line in lines if not line.strip())

    try:
        raw_stats = raw_analyze(source)
        loc = int(raw_stats.loc)
        sloc = int(raw_stats.sloc)
        comments = int(raw_stats.comments)
        blank = int(raw_stats.blank)
    except Exception:
        pass

    cc_by_span: dict[tuple[int, str], int] = {}
    try:
        for block in cc_visit(source):
            cc_by_span[(int(block.lineno), str(block.name))] = int(block.complexity)
    except Exception:
        pass

    functions: list[FunctionMetrics] = []
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = int(node.lineno)
                end = int(getattr(node, "end_lineno", start) or start)
                func_loc = max(1, end - start + 1)
                cc_val = cc_by_span.get((start, node.name), 1)
                nesting = _max_nesting_in_node(node, depth=0)
                functions.append(
                    FunctionMetrics(
                        name=node.name,
                        start_line=start,
                        end_line=end,
                        loc=func_loc,
                        complexity=cc_val,
                        max_nesting_depth=nesting,
                        num_params=_count_params(node),
                    )
                )
    except SyntaxError:
        pass

    complexities = [f.complexity for f in functions]
    max_cc = max(complexities) if complexities else 0
    avg_cc = round(sum(complexities) / len(complexities), 3) if complexities else 0.0

    return FileMetrics(
        file_path=rel_path,
        loc=loc,
        sloc=sloc,
        comments=comments,
        blank=blank,
        num_functions=len(functions),
        max_cc=max_cc,
        avg_cc=avg_cc,
        is_test_file=_is_test_path(rel_path),
        functions=functions,
    )


def compute_project_metrics(root: Path, files: list[Path] | None = None) -> dict[str, FileMetrics]:
    """Compute FileMetrics for all Python files under root."""
    root_resolved = root.resolve()
    targets = files if files is not None else sorted(root_resolved.rglob("*.py"))
    metrics_map: dict[str, FileMetrics] = {}
    for path in targets:
        try:
            resolved = path.resolve()
            rel = resolved.relative_to(root_resolved).as_posix()
            source = resolved.read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue
        metrics_map[rel] = compute_file_metrics(source, rel)
    return metrics_map


def metrics_for_line(file_metrics: FileMetrics | None, line_number: int) -> dict[str, Any]:
    """Return flattened file and enclosing-function metrics for a finding's line."""
    if file_metrics is None:
        return {
            "file_loc": 0,
            "file_sloc": 0,
            "file_comments": 0,
            "file_blank": 0,
            "file_num_functions": 0,
            "file_max_cc": 0,
            "file_avg_cc": 0.0,
            "in_function": 0,
            "func_name": None,
            "func_loc": 0,
            "func_complexity": 0,
            "max_nesting_depth": 0,
            "num_params": 0,
            "is_test_file": 0,
        }

    enclosing = [
        fn
        for fn in file_metrics.functions
        if fn.start_line <= line_number <= fn.end_line
    ]
    # Pick the innermost function if nested
    innermost = min(enclosing, key=lambda fn: fn.loc) if enclosing else None

    return {
        "file_loc": file_metrics.loc,
        "file_sloc": file_metrics.sloc,
        "file_comments": file_metrics.comments,
        "file_blank": file_metrics.blank,
        "file_num_functions": file_metrics.num_functions,
        "file_max_cc": file_metrics.max_cc,
        "file_avg_cc": file_metrics.avg_cc,
        "in_function": 1 if innermost is not None else 0,
        "func_name": innermost.name if innermost is not None else None,
        "func_loc": innermost.loc if innermost is not None else 0,
        "func_complexity": innermost.complexity if innermost is not None else 0,
        "max_nesting_depth": innermost.max_nesting_depth if innermost is not None else 0,
        "num_params": innermost.num_params if innermost is not None else 0,
        "is_test_file": 1 if file_metrics.is_test_file else 0,
    }
