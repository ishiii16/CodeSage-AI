import { useEffect, useMemo, useState } from "react";
import "./App.css";
import {
  analyzeFile,
  explainFinding,
  getHealth,
  getModelEvaluation,
  getRun,
  listRuns,
  reportDownloadUrl,
  submitFeedback,
} from "./api";
import ChartsPanel from "./components/ChartsPanel";
import FindingDetail from "./components/FindingDetail";

export default function App() {
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");
  const [runs, setRuns] = useState([]);
  const [activeRun, setActiveRun] = useState(null);
  const [evaluation, setEvaluation] = useState(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [actionError, setActionError] = useState("");
  const [explaining, setExplaining] = useState(false);

  const [sortMode, setSortMode] = useState("ml");
  const [severityFilter, setSeverityFilter] = useState("");
  const [toolFilter, setToolFilter] = useState("");
  const [searchText, setSearchText] = useState("");
  const [selectedFindingId, setSelectedFindingId] = useState(null);

  const refreshRunsAndSelect = async (runIdToLoad, sort) => {
    const runList = await listRuns();
    setRuns(runList);
    const targetId = runIdToLoad || runList[0]?.run_id;
    if (targetId) {
      const detail = await getRun(targetId, sort);
      setActiveRun(detail);
      setSelectedFindingId(detail.findings[0]?.id ?? null);
    }
  };

  useEffect(() => {
    let cancelled = false;
    async function initDashboard() {
      try {
        const h = await getHealth();
        if (!cancelled) {
          setHealth(h);
          setSortMode(h.ml_available ? "ml" : "severity");
        }
        const [ev, runList] = await Promise.all([
          getModelEvaluation().catch(() => null),
          listRuns().catch(() => []),
        ]);
        if (!cancelled) {
          if (ev) setEvaluation(ev);
          setRuns(runList);
        }
        if (!cancelled && runList[0]?.run_id) {
          const detail = await getRun(runList[0].run_id, h.ml_available ? "ml" : "severity");
          if (!cancelled) {
            setActiveRun(detail);
            setSelectedFindingId(detail.findings[0]?.id ?? null);
          }
        }
      } catch (e) {
        if (!cancelled) setHealthError(e.message);
      }
    }
    initDashboard();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleAnalyze(e) {
    e.preventDefault();
    if (!selectedFile) {
      setActionError("Please choose a .py file or .zip archive first.");
      return;
    }
    setActionError("");
    setUploading(true);
    try {
      const result = await analyzeFile(selectedFile);
      const preferredSort = health?.ml_available ? "ml" : "severity";
      setSortMode(preferredSort);
      await refreshRunsAndSelect(result.run_id, preferredSort);
    } catch (err) {
      setActionError(err.message || "Analysis failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleSortChange(nextSort) {
    setSortMode(nextSort);
    if (!activeRun) return;
    try {
      const detail = await getRun(activeRun.run_id, nextSort);
      setActiveRun(detail);
    } catch (err) {
      setActionError(err.message);
    }
  }

  async function handleSelectRun(runId) {
    if (!runId) return;
    setActionError("");
    try {
      const detail = await getRun(runId, sortMode);
      setActiveRun(detail);
      setSelectedFindingId(detail.findings[0]?.id ?? null);
    } catch (err) {
      setActionError(err.message);
    }
  }

  async function handleFeedback(findingId, label) {
    try {
      const updated = await submitFeedback(findingId, label);
      setActiveRun((prev) =>
        prev
          ? {
              ...prev,
              findings: prev.findings.map((f) => (f.id === findingId ? updated : f)),
            }
          : prev
      );
    } catch (err) {
      setActionError(err.message);
    }
  }

  async function handleExplain(findingId) {
    setExplaining(true);
    setActionError("");
    try {
      const res = await explainFinding(findingId);
      setActiveRun((prev) =>
        prev
          ? {
              ...prev,
              findings: prev.findings.map((f) =>
                f.id === findingId ? { ...f, explanation: res.explanation } : f
              ),
            }
          : prev
      );
    } catch (err) {
      setActionError(err.message);
    } finally {
      setExplaining(false);
    }
  }

  const findings = useMemo(() => activeRun?.findings ?? [], [activeRun]);
  const filteredFindings = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return findings.filter((f) => {
      if (severityFilter && f.severity !== severityFilter) return false;
      if (toolFilter && f.tool !== toolFilter) return false;
      if (
        q &&
        !f.file_path.toLowerCase().includes(q) &&
        !f.rule_id.toLowerCase().includes(q) &&
        !f.message.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [findings, severityFilter, toolFilter, searchText]);

  const selectedFinding = useMemo(
    () => findings.find((f) => f.id === selectedFindingId) || filteredFindings[0] || null,
    [findings, filteredFindings, selectedFindingId]
  );

  return (
    <div className="page">
      <header className="topbar">
        <div className="brand">
          <h1>CodeSage AI</h1>
          <p>Static Analysis Triage with AST Complexity Features &amp; ML Risk Ranking</p>
        </div>
        <div className="status-pills">
          {healthError && <span className="pill warn">Backend offline: {healthError}</span>}
          {health && (
            <>
              <span className="pill ok">API: {health.status}</span>
              <span className={`pill ${health.ml_available ? "info" : ""}`}>
                Ranker: {health.ml_available ? "ML Active" : "Severity Baseline"}
              </span>
              <span className="pill">
                Explainer: {health.llm_enabled ? "LLM + Deterministic" : "Deterministic (LLM Off)"}
              </span>
            </>
          )}
        </div>
      </header>

      <div className="upload-row">
        <div className="card">
          <strong>Analyze Python File or Project Archive</strong>
          <form className="upload-form" onSubmit={handleAnalyze}>
            <input
              type="file"
              accept=".py,.zip"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            />
            <button type="submit" className="btn primary" disabled={uploading}>
              {uploading ? "Analyzing..." : "Run Analysis"}
            </button>
          </form>
          {actionError && <div className="error-banner">{actionError}</div>}
          {activeRun?.tool_errors?.length > 0 && (
            <div className="error-banner">Tool warning: {activeRun.tool_errors.join("; ")}</div>
          )}
        </div>

        <div className="card">
          <strong>Analysis History</strong>
          <div style={{ marginTop: 10, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <select
              className="select"
              style={{ flex: 1, minWidth: 200 }}
              value={activeRun?.run_id || ""}
              onChange={(e) => handleSelectRun(e.target.value)}
            >
              {runs.length === 0 && <option value="">No persisted runs yet</option>}
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.filename} ({r.findings_count} findings) — {r.run_id.slice(0, 8)}
                </option>
              ))}
            </select>
            {activeRun && (
              <>
                <a className="btn" href={reportDownloadUrl(activeRun.run_id, "csv")} download>
                  CSV
                </a>
                <a className="btn" href={reportDownloadUrl(activeRun.run_id, "html")} download>
                  HTML
                </a>
              </>
            )}
          </div>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="card">
          <div className="kpi-label">Files Scanned</div>
          <div className="kpi-value">{activeRun?.files_count ?? 0}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Total Findings</div>
          <div className="kpi-value">{activeRun?.findings_count ?? 0}</div>
        </div>
        <div className="card">
          <div className="kpi-label">High / Critical</div>
          <div className="kpi-value">{activeRun?.high_severity_count ?? 0}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Avg Cyclomatic Complexity</div>
          <div className="kpi-value">{(activeRun?.avg_complexity ?? 0).toFixed(2)}</div>
        </div>
      </div>

      <ChartsPanel findings={findings} evaluation={evaluation} />

      <div className="workspace-grid">
        <div className="card">
          <div className="toolbar">
            <div className="toolbar-group">
              <strong style={{ fontSize: "0.95rem" }}>
                Ranked Findings ({filteredFindings.length})
              </strong>
              <button
                type="button"
                className={`btn ${sortMode === "ml" ? "active" : ""}`}
                onClick={() => handleSortChange("ml")}
              >
                ML Score
              </button>
              <button
                type="button"
                className={`btn ${sortMode === "severity" ? "active" : ""}`}
                onClick={() => handleSortChange("severity")}
              >
                Severity
              </button>
              <button
                type="button"
                className={`btn ${sortMode === "line" ? "active" : ""}`}
                onClick={() => handleSortChange("line")}
              >
                File / Line
              </button>
            </div>

            <div className="toolbar-group">
              <select
                className="select"
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
              >
                <option value="">All Severities</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
                <option value="INFO">INFO</option>
              </select>
              <select
                className="select"
                value={toolFilter}
                onChange={(e) => setToolFilter(e.target.value)}
              >
                <option value="">All Tools</option>
                <option value="ruff">Ruff</option>
                <option value="bandit">Bandit</option>
              </select>
              <input
                className="input"
                type="search"
                placeholder="Filter file, rule, message..."
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
              />
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Severity</th>
                  <th>Rule</th>
                  <th>Location</th>
                  <th>Score</th>
                  <th>Triage</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {filteredFindings.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="muted">
                      No findings match the current view.
                    </td>
                  </tr>
                ) : (
                  filteredFindings.map((f) => {
                    const score =
                      sortMode === "ml" && f.ml_score !== null && f.ml_score !== undefined
                        ? f.ml_score
                        : f.baseline_score;
                    const isSelected = selectedFinding?.id === f.id;
                    return (
                      <tr
                        key={f.id}
                        className={`clickable ${isSelected ? "selected" : ""}`}
                        onClick={() => setSelectedFindingId(f.id)}
                      >
                        <td>
                          <span className={`sev sev-${f.severity}`}>{f.severity}</span>
                        </td>
                        <td>
                          <code>{f.tool}:{f.rule_id}</code>
                        </td>
                        <td>
                          <code>{f.file_path}:{f.line_start}</code>
                        </td>
                        <td>
                          <strong>{score.toFixed(3)}</strong>
                        </td>
                        <td>{f.feedback ? f.feedback.toUpperCase() : "—"}</td>
                        <td>{f.message}</td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        <FindingDetail
          finding={selectedFinding}
          onFeedback={handleFeedback}
          onExplain={handleExplain}
          explaining={explaining}
        />
      </div>
    </div>
  );
}
