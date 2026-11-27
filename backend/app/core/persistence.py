from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ranker import sort_findings
from app.models import AnalysisRunRow, FindingRow
from app.schemas import Finding, RunDetail, RunSummary


def _row_to_finding(row: FindingRow) -> Finding:
    return Finding(
        id=row.id,
        run_id=row.run_id,
        tool=row.tool,  # type: ignore[arg-type]
        rule_id=row.rule_id,
        category=row.category,
        severity=row.severity,  # type: ignore[arg-type]
        confidence=row.confidence,  # type: ignore[arg-type]
        file_path=row.file_path,
        line_start=row.line_start,
        line_end=row.line_end,
        col_start=row.col_start,
        col_end=row.col_end,
        message=row.message,
        code_snippet=row.code_snippet,
        baseline_score=row.baseline_score,
        ml_score=row.ml_score,
        final_score=row.final_score,
        explanation=row.explanation,
        shap_values=json.loads(row.shap_values_json) if row.shap_values_json else None,
        feedback=row.feedback,  # type: ignore[arg-type]
        metrics=json.loads(row.metrics_json) if row.metrics_json else None,
    )


def _row_to_summary(row: AnalysisRunRow) -> RunSummary:
    files = json.loads(row.files_json or "[]")
    tool_errors = json.loads(row.tool_errors_json or "[]")
    high_sev = sum(1 for f in row.findings if f.severity in {"CRITICAL", "HIGH"})
    return RunSummary(
        run_id=row.run_id,
        filename=row.filename,
        status=row.status,
        created_at=row.created_at,
        files_count=len(files),
        findings_count=len(row.findings),
        tool_errors=tool_errors,
        high_severity_count=high_sev,
        avg_complexity=row.avg_complexity,
    )


def save_run(
    db: Session,
    *,
    run_id: str,
    filename: str,
    status: str,
    files: list[str],
    tool_errors: list[str],
    avg_complexity: float,
    findings: list[Finding],
) -> RunDetail:
    run_row = AnalysisRunRow(
        run_id=run_id,
        filename=filename,
        status=status,
        files_json=json.dumps(files),
        tool_errors_json=json.dumps(tool_errors),
        avg_complexity=avg_complexity,
    )
    db.add(run_row)

    for f in findings:
        fid = f.id or uuid4().hex
        f.id = fid
        f.run_id = run_id
        db.add(
            FindingRow(
                id=fid,
                run_id=run_id,
                tool=f.tool,
                rule_id=f.rule_id,
                category=f.category,
                severity=f.severity,
                confidence=f.confidence,
                file_path=f.file_path,
                line_start=f.line_start,
                line_end=f.line_end,
                col_start=f.col_start,
                col_end=f.col_end,
                message=f.message,
                code_snippet=f.code_snippet,
                baseline_score=f.baseline_score,
                ml_score=f.ml_score,
                final_score=f.final_score,
                explanation=f.explanation,
                shap_values_json=json.dumps(f.shap_values) if f.shap_values is not None else None,
                feedback=f.feedback,
                metrics_json=json.dumps(f.metrics) if f.metrics is not None else None,
            )
        )

    db.commit()
    db.refresh(run_row)
    return get_run_detail(db, run_id)  # type: ignore[return-value]


def list_runs(db: Session, limit: int = 50) -> list[RunSummary]:
    stmt = select(AnalysisRunRow).order_by(AnalysisRunRow.created_at.desc()).limit(limit)
    rows = db.scalars(stmt).all()
    return [_row_to_summary(row) for row in rows]


def get_run_detail(db: Session, run_id: str, sort: str = "severity") -> RunDetail | None:
    row = db.get(AnalysisRunRow, run_id)
    if row is None:
        return None
    summary = _row_to_summary(row)
    findings = sort_findings([_row_to_finding(fr) for fr in row.findings], sort=sort)
    return RunDetail(
        **summary.model_dump(),
        files=json.loads(row.files_json or "[]"),
        findings=findings,
    )


def get_finding(db: Session, finding_id: str) -> Finding | None:
    row = db.get(FindingRow, finding_id)
    return _row_to_finding(row) if row is not None else None


def update_finding_feedback(db: Session, finding_id: str, label: str | None) -> Finding | None:
    row = db.get(FindingRow, finding_id)
    if row is None:
        return None
    row.feedback = label
    db.commit()
    db.refresh(row)
    return _row_to_finding(row)


def update_finding_explanation(db: Session, finding_id: str, explanation: str) -> Finding | None:
    row = db.get(FindingRow, finding_id)
    if row is None:
        return None
    row.explanation = explanation
    db.commit()
    db.refresh(row)
    return _row_to_finding(row)
