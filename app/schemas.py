from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ManifestSelection(BaseModel):
    model_config = ConfigDict(extra="ignore")

    selected_manifests: List[str] = Field(default_factory=list)
    selection_rules_applied: List[str] = Field(default_factory=list)


class ResourceSet(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: str
    resources: List[str] = Field(default_factory=list)


class IterationSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_iterations: int
    passed: int
    failed: int


class RunIngestRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source: str
    schema_version: str
    gate_verdict: Literal["PASS", "FAIL"]
    exit_code: int
    timestamp: str
    duration_seconds: float
    changed_files: List[str] = Field(default_factory=list)
    manifest_selection: ManifestSelection
    resource_set: ResourceSet
    iterations: List[Dict[str, Any]] = Field(default_factory=list)
    summary: IterationSummary
    # Enhanced diagnostics for AI analysis (v1.1+)
    error_categories: List[str] = Field(default_factory=list)
    changed_file_types: List[str] = Field(default_factory=list)
    analysis_request: Optional[Dict[str, Any]] = None


class RunIngestResponse(BaseModel):
    ok: bool
    ingested_run_id: str
    stored_at: str
    ai_summary: Optional[Any] = None
    warnings: Optional[List[str]] = None


class ChatQueryContext(BaseModel):
    model_config = ConfigDict(extra="ignore")

    timezone: Optional[str] = None
    time_range: Optional[Dict[str, Any]] = None
    filters: Optional[Dict[str, Any]] = None


class ChatQueryRequest(BaseModel):
    question: str
    context: Optional[ChatQueryContext] = None


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    run_id: Optional[str] = None
    manifest: Optional[str] = None
    verdict: Optional[str] = None


class ChatQueryResponse(BaseModel):
    answer: str
    confidence: Literal["low", "medium", "high"]
    evidence: List[EvidenceItem] = Field(default_factory=list)
    metrics: Optional[Dict[str, Any]] = None
    warnings: Optional[List[str]] = None
