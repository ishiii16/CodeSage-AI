from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.explainer import generate_explanation
from app.core.persistence import (
    get_finding,
    get_run_detail,
    list_runs,
    update_finding_explanation,
    update_finding_feedback,
)
from app.core.reports import render_csv_report, render_html_report
from app.db import get_db
from app.schemas import ExplanationResponse, FeedbackRequest, Finding, RunDetail, RunSummary

router = APIRouter(prefix="/api")


@router.get("/runs", response_model=list[RunSummary])
def api_list_runs(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    return list_runs(db, limit=limit)


@router.get("/runs/{run_id}", response_model=RunDetail)
def api_get_run(
    run_id: str,
    sort: str = Query(default="severity", pattern="^(severity|ml|line)$"),
    db: Session = Depends(get_db),
):
    run = get_run_detail(db, run_id, sort=sort)
    if run is None:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    return run


@router.get("/runs/{run_id}/findings", response_model=list[Finding])
def api_get_run_findings(
    run_id: str,
    sort: str = Query(default="severity", pattern="^(severity|ml|line)$"),
    severity: str | None = Query(default=None),
    tool: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    run = get_run_detail(db, run_id, sort=sort)
    if run is None:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    findings = run.findings
    if severity:
        sev_upper = severity.upper()
        findings = [f for f in findings if f.severity == sev_upper]
    if tool:
        tool_lower = tool.lower()
        findings = [f for f in findings if f.tool == tool_lower]
    if category:
        cat_lower = category.lower()
        findings = [f for f in findings if f.category.lower() == cat_lower]
    return findings


@router.post("/findings/{finding_id}/feedback", response_model=Finding)
def api_update_feedback(
    finding_id: str,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
):
    updated = update_finding_feedback(db, finding_id, payload.label)
    if updated is None:
        raise HTTPException(status_code=404, detail="Finding not found.")
    return updated


@router.post("/findings/{finding_id}/explain", response_model=ExplanationResponse)
async def api_explain_finding(finding_id: str, db: Session = Depends(get_db)):
    finding = get_finding(db, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found.")
    result = await generate_explanation(finding)
    update_finding_explanation(db, finding_id, result.explanation)
    return result


@router.get("/runs/{run_id}/report.csv")
def api_download_csv(run_id: str, db: Session = Depends(get_db)):
    run = get_run_detail(db, run_id, sort="severity")
    if run is None:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    csv_text = render_csv_report(run)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="codesage-{run_id[:8]}.csv"'},
    )


@router.get("/runs/{run_id}/report.html")
def api_download_html(run_id: str, db: Session = Depends(get_db)):
    run = get_run_detail(db, run_id, sort="severity")
    if run is None:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    html_text = render_html_report(run)
    return Response(
        content=html_text,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="codesage-{run_id[:8]}.html"'},
    )
