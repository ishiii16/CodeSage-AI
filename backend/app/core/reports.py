from __future__ import annotations

import csv
import html
import io

from app.schemas import RunDetail


def render_csv_report(run: RunDetail) -> str:
    """Render run findings as a UTF-8 CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "finding_id",
            "tool",
            "rule_id",
            "category",
            "severity",
            "confidence",
            "file_path",
            "line_start",
            "line_end",
            "baseline_score",
            "ml_score",
            "final_score",
            "feedback",
            "message",
        ]
    )
    for f in run.findings:
        writer.writerow(
            [
                f.id or "",
                f.tool,
                f.rule_id,
                f.category,
                f.severity,
                f.confidence,
                f.file_path,
                f.line_start,
                f.line_end,
                f.baseline_score,
                "" if f.ml_score is None else f.ml_score,
                f.final_score,
                f.feedback or "",
                f.message,
            ]
        )
    return buf.getvalue()


def render_html_report(run: RunDetail) -> str:
    """Render a self-contained HTML report for an analysis run."""
    rows_html = []
    for f in run.findings:
        score_display = f"{(f.ml_score if f.ml_score is not None else f.baseline_score):.3f}"
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(f.severity)}</td>"
            f"<td>{html.escape(f.tool)}:{html.escape(f.rule_id)}</td>"
            f"<td>{html.escape(f.category)}</td>"
            f"<td><code>{html.escape(f.file_path)}:{f.line_start}</code></td>"
            f"<td>{score_display}</td>"
            f"<td>{html.escape(f.feedback or '-')}</td>"
            f"<td>{html.escape(f.message)}</td>"
            "</tr>"
        )

    body_rows = "\n".join(rows_html) if rows_html else (
        '<tr><td colspan="7">No findings detected.</td></tr>'
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>CodeSage AI Report - {html.escape(run.filename)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #0f172a; }}
    h1 {{ margin-bottom: 0.25rem; }}
    .meta {{ color: #475569; margin-bottom: 1.5rem; font-size: 0.95rem; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 0.5rem 0.65rem; text-align: left; vertical-align: top; }}
    th {{ background: #f1f5f9; }}
    code {{ background: #f8fafc; padding: 0.1rem 0.25rem; border-radius: 4px; }}
  </style>
</head>
<body>
  <h1>CodeSage AI Analysis Report</h1>
  <div class="meta">
    Run ID: <code>{html.escape(run.run_id)}</code> |
    File: <strong>{html.escape(run.filename)}</strong> |
    Files: {run.files_count} |
    Findings: {run.findings_count} |
    Avg Complexity: {run.avg_complexity:.2f}
  </div>
  <table>
    <thead>
      <tr>
        <th>Severity</th>
        <th>Rule</th>
        <th>Category</th>
        <th>Location</th>
        <th>Risk Score</th>
        <th>Feedback</th>
        <th>Message</th>
      </tr>
    </thead>
    <tbody>
      {body_rows}
    </tbody>
  </table>
</body>
</html>
"""
