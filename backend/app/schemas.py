from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ToolName = Literal["ruff", "bandit"]
Severity = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
Confidence = Literal["HIGH", "MEDIUM", "LOW"]
FeedbackLabel = Literal["tp", "fp", "ignored"]


class FindingBase(BaseModel):
    tool: ToolName
    rule_id: str
    category: str
    severity: Severity
    confidence: Confidence
    file_path: str
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    col_start: int | None = None
    col_end: int | None = None
    message: str
    code_snippet: str = ""


class Finding(FindingBase):
    id: str | None = None
    run_id: str | None = None
    baseline_score: float = 0.0
    ml_score: float | None = None
    final_score: float = 0.0
    explanation: str | None = None
    shap_values: dict[str, float] | None = None
    feedback: FeedbackLabel | None = None
    metrics: dict[str, Any] | None = None


class RunSummary(BaseModel):
    run_id: str
    filename: str
    status: str
    created_at: datetime
    files_count: int
    findings_count: int
    tool_errors: list[str] = Field(default_factory=list)
    high_severity_count: int = 0
    avg_complexity: float = 0.0


class RunDetail(RunSummary):
    files: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    label: FeedbackLabel | None = None


class ModelEvaluationResponse(BaseModel):
    available: bool
    selected_model: str | None = None
    feature_columns: list[str] = Field(default_factory=list)
    dataset_summary: dict[str, Any] = Field(default_factory=dict)
    models: dict[str, dict[str, Any]] = Field(default_factory=dict)
    baseline: dict[str, Any] = Field(default_factory=dict)
    shap_summary: dict[str, float] = Field(default_factory=dict)


class ExplanationResponse(BaseModel):
    finding_id: str
    explanation: str
    source: Literal["llm", "deterministic"]
