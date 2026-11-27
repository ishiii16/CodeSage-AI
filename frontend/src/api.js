const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let detail = `Backend returned HTTP ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = payload.detail;
    } catch {
      // keep HTTP error
    }
    throw new Error(detail);
  }
  return response.json();
}

export function getHealth() {
  return requestJson("/api/health");
}

export function listRuns() {
  return requestJson("/api/runs");
}

export function getRun(runId, sort = "severity") {
  return requestJson(`/api/runs/${encodeURIComponent(runId)}?sort=${encodeURIComponent(sort)}`);
}

export function getRunFindings(runId, { sort = "severity", severity = "", tool = "" } = {}) {
  const params = new URLSearchParams({ sort });
  if (severity) params.set("severity", severity);
  if (tool) params.set("tool", tool);
  return requestJson(`/api/runs/${encodeURIComponent(runId)}/findings?${params.toString()}`);
}

export function analyzeFile(file) {
  const form = new FormData();
  form.append("file", file);
  return requestJson("/api/analyze", { method: "POST", body: form });
}

export function submitFeedback(findingId, label) {
  return requestJson(`/api/findings/${encodeURIComponent(findingId)}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label }),
  });
}

export function explainFinding(findingId) {
  return requestJson(`/api/findings/${encodeURIComponent(findingId)}/explain`, {
    method: "POST",
  });
}

export function getModelEvaluation() {
  return requestJson("/api/model/evaluation");
}

export function reportDownloadUrl(runId, format) {
  return `${API_BASE}/api/runs/${encodeURIComponent(runId)}/report.${format}`;
}
