export default function ChartsPanel({ findings, evaluation }) {
  const severities = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"];
  const sevCounts = severities.map((s) => ({
    label: s,
    count: findings.filter((f) => f.severity === s).length,
  }));
  const maxSev = Math.max(1, ...sevCounts.map((x) => x.count));

  const toolCounts = [
    { label: "Ruff", count: findings.filter((f) => f.tool === "ruff").length, color: "#0284c7" },
    { label: "Bandit", count: findings.filter((f) => f.tool === "bandit").length, color: "#dc2626" },
  ];
  const maxTool = Math.max(1, ...toolCounts.map((x) => x.count));

  const sevColors = {
    CRITICAL: "#991b1b",
    HIGH: "#dc2626",
    MEDIUM: "#d97706",
    LOW: "#0284c7",
    INFO: "#64748b",
  };

  return (
    <div className="charts-grid">
      <div className="card">
        <h3 style={{ marginTop: 0, marginBottom: 12, fontSize: "1rem" }}>Findings Distribution</h3>
        {findings.length === 0 ? (
          <p className="muted">Upload a Python file or ZIP archive to inspect severity and tool distribution.</p>
        ) : (
          <>
            {sevCounts.map((row) => (
              <div className="bar-row" key={row.label}>
                <span>{row.label}</span>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{
                      width: `${(row.count / maxSev) * 100}%`,
                      background: sevColors[row.label],
                    }}
                  />
                </div>
                <span style={{ textAlign: "right", fontWeight: 600 }}>{row.count}</span>
              </div>
            ))}
            <hr style={{ border: 0, borderTop: "1px solid #e2e8f0", margin: "12px 0" }} />
            {toolCounts.map((row) => (
              <div className="bar-row" key={row.label}>
                <span>{row.label}</span>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{
                      width: `${(row.count / maxTool) * 100}%`,
                      background: row.color,
                    }}
                  />
                </div>
                <span style={{ textAlign: "right", fontWeight: 600 }}>{row.count}</span>
              </div>
            ))}
          </>
        )}
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, marginBottom: 12, fontSize: "1rem" }}>
          ML Ranking Evaluation {evaluation?.selected_model ? `(${evaluation.selected_model})` : ""}
        </h3>
        {!evaluation || !evaluation.available ? (
          <p className="muted">No trained model metrics found yet. Baseline severity ranking is active.</p>
        ) : (
          <>
            <table className="eval-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>PR-AUC</th>
                  <th>P@5</th>
                  <th>P@10</th>
                  <th>P@20</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>baseline</strong></td>
                  <td>{evaluation.baseline?.pr_auc?.toFixed(3)}</td>
                  <td>{evaluation.baseline?.precision_at_5?.toFixed(2)}</td>
                  <td>{evaluation.baseline?.precision_at_10?.toFixed(2)}</td>
                  <td>{evaluation.baseline?.precision_at_20?.toFixed(2)}</td>
                </tr>
                {Object.entries(evaluation.models || {}).map(([name, m]) => (
                  <tr key={name} style={name === evaluation.selected_model ? { background: "#eff6ff" } : undefined}>
                    <td>
                      <strong>{name}</strong>
                      {name === evaluation.selected_model ? " *" : ""}
                    </td>
                    <td>{m.pr_auc?.toFixed(3)}</td>
                    <td>{m.precision_at_5?.toFixed(2)}</td>
                    <td>{m.precision_at_10?.toFixed(2)}</td>
                    <td>{m.precision_at_20?.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {evaluation.dataset_summary && (
              <p className="muted" style={{ marginTop: 8, marginBottom: 4 }}>
                Held-out test projects: {(evaluation.dataset_summary.test_projects || []).join(", ")} (
                {evaluation.dataset_summary.test_rows} findings, {evaluation.dataset_summary.test_positives} positives)
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}
