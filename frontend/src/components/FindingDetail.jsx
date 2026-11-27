export default function FindingDetail({
  finding,
  onFeedback,
  onExplain,
  explaining,
}) {
  if (!finding) {
    return (
      <div className="card">
        <h3 style={{ marginTop: 0 }}>Finding Details</h3>
        <p className="muted">Select a finding from the table to inspect code context, complexity metrics, SHAP drivers, and triage actions.</p>
      </div>
    );
  }

  const metrics = finding.metrics || {};
  const shapEntries = finding.shap_values ? Object.entries(finding.shap_values) : [];

  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <span className={`sev sev-${finding.severity}`}>{finding.severity}</span>
        <span className="pill">{finding.tool.toUpperCase()} : {finding.rule_id}</span>
      </div>

      <h3 style={{ margin: "10px 0 4px", fontSize: "1rem" }}>{finding.message}</h3>
      <p className="muted" style={{ margin: 0 }}>
        <code>{finding.file_path}:{finding.line_start}</code> | Category: <strong>{finding.category}</strong> | Confidence: <strong>{finding.confidence}</strong>
      </p>

      <div className="metrics-tags">
        <span className="metric-chip">Baseline: {finding.baseline_score.toFixed(3)}</span>
        <span className="metric-chip">
          ML Score: {finding.ml_score !== null && finding.ml_score !== undefined ? finding.ml_score.toFixed(3) : "N/A"}
        </span>
        {metrics.func_name && <span className="metric-chip">Fn: {metrics.func_name}()</span>}
        <span className="metric-chip">CC: {metrics.func_complexity ?? 0}</span>
        <span className="metric-chip">Nesting: {metrics.max_nesting_depth ?? 0}</span>
        <span className="metric-chip">File LOC: {metrics.file_loc ?? 0}</span>
      </div>

      {finding.code_snippet && (
        <pre className="snippet">{finding.code_snippet}</pre>
      )}

      {shapEntries.length > 0 && (
        <div style={{ marginTop: 12 }}>
          <strong style={{ fontSize: "0.85rem" }}>Top ML Feature Drivers (SHAP)</strong>
          <div style={{ marginTop: 6 }}>
            {shapEntries.map(([feat, val]) => (
              <div className="bar-row" key={feat} style={{ gridTemplateColumns: "130px 1fr 60px" }}>
                <span style={{ fontSize: "0.78rem" }}>{feat}</span>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{
                      width: `${Math.min(100, Math.abs(val) * 200)}%`,
                      background: val >= 0 ? "#dc2626" : "#16a34a",
                    }}
                  />
                </div>
                <span style={{ textAlign: "right", fontSize: "0.78rem" }}>
                  {val >= 0 ? `+${val.toFixed(3)}` : val.toFixed(3)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div style={{ marginTop: 14 }}>
        <strong style={{ fontSize: "0.85rem", display: "block", marginBottom: 6 }}>Triage Feedback</strong>
        <div className="toolbar-group">
          {[
            { key: "tp", label: "True Positive" },
            { key: "fp", label: "False Positive" },
            { key: "ignored", label: "Ignore" },
          ].map((opt) => (
            <button
              key={opt.key}
              type="button"
              className={`btn ${finding.feedback === opt.key ? "active" : ""}`}
              onClick={() => onFeedback(finding.id, finding.feedback === opt.key ? null : opt.key)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ marginTop: 14 }}>
        <button
          type="button"
          className="btn primary"
          disabled={explaining}
          onClick={() => onExplain(finding.id)}
        >
          {explaining ? "Generating Explanation..." : "Explain Finding"}
        </button>

        {finding.explanation && (
          <div
            style={{
              marginTop: 10,
              padding: 12,
              borderRadius: 8,
              background: "#f8fafc",
              border: "1px solid #cbd5e1",
              fontSize: "0.85rem",
            }}
          >
            {finding.explanation}
          </div>
        )}
      </div>
    </div>
  );
}
