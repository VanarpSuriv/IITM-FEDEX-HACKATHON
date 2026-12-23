from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .config import Limits


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


Score = Annotated[float, Field(ge=0, le=1)]
Title = Annotated[str, StringConstraints(min_length=1, max_length=160)]
Signal = Annotated[str, StringConstraints(min_length=1, max_length=1800)]
Kind = Literal[
    "logs",
    "metrics",
    "runs",
    "configuration",
    "changes",
    "git",
    "schema",
    "dependencies",
    "history",
    "samples",
    "metadata",
    "signal",
]


class Intake(Strict):
    name: Title = "Manual signal"
    signal: Signal
    component: str = Field(default="", max_length=100)
    timestamp: str | None = None


class Incident(Intake):
    id: str
    origin: str
    created_at: str


class Record(Strict):
    model_config = ConfigDict(frozen=True)
    path: str
    record: int
    kind: Kind
    content: str
    component: str = ""
    timestamp: str | None = None
    flagged: bool = False
    upstream: tuple[str, ...] = ()
    downstream: tuple[str, ...] = ()


class Evidence(Record):
    id: str
    retrieved_at: str
    tool: str
    content_ref: str


class Query(Strict):
    component: str | None = Field(default=None, max_length=160)
    keywords: list[str] = Field(default_factory=list, max_length=16)
    start: str | None = None
    end: str | None = None
    near: str | None = None
    limit: int = Field(default=40, ge=1, le=100)


class Result(Strict):
    evidence: list[Evidence]
    error: str | None = None
    truncated: bool = False


class Hypothesis(Strict):
    id: str
    domain: str
    description: str
    status: Literal["unresolved", "supported", "contradicted", "abandoned"] = (
        "unresolved"
    )
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    reasoning_summary: str = "Awaiting evidence"
    confidence: Score = 0.0
    origin: Literal["playbook", "model"] = "playbook"
    mechanism: str | None = None
    rationale: str | None = None
    evidence_needed: list[str] = Field(default_factory=list)
    revision_history: list[str] = Field(default_factory=list)


class Claim(Strict):
    description: str
    evidence_refs: list[str] = Field(min_length=1)
    timestamp: str | None = None


class Detection(Strict):
    incident_status: Literal["real_incident", "false_alarm", "inconclusive"]
    failure_domain: str
    severity: Literal["low", "medium", "high", "critical", "unknown"]
    first_affected_component: str
    business_impact: str
    affected_components: list[str]
    related_alerts: list[str]
    detection_rationale: list[str]
    evidence_refs: list[str]
    confidence: Score


class Dependencies(Strict):
    upstream: list[str]
    downstream: list[str]
    evidence_refs: list[str]


class Investigation(Strict):
    hypotheses: list[Hypothesis]
    timeline: list[Claim]
    dependencies: Dependencies
    evidence: list[Evidence]


class Diagnosis(Strict):
    status: Literal["likely", "inconclusive", "false_alarm"]
    symptom: str
    root_cause: str
    evidence_refs: list[str]
    affected_component: str
    causal_chain: list[Claim]
    confidence: Score
    confidence_basis: str = "heuristic"
    missing_evidence: list[str]
    alternative_explanations: list[str] = Field(default_factory=list)
    outcome: Literal[
        "strongly_supported", "probable", "inconclusive", "false_alarm"
    ] = "inconclusive"
    severity: Literal["critical", "high", "medium", "low", "none"] | None = None
    domain: str | None = None
    affected_components: list[str] = Field(default_factory=list)
    causal_sequence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class Target(Strict):
    component: str
    file: str | None


class Recommendation(Strict):
    action: str
    target: Target
    proposed_change: str
    reason: str
    status: Literal["proposed_not_applied"] = "proposed_not_applied"
    risk: str
    impact: list[str]
    validation_plan: list[str]
    rollback_plan: str
    evidence_refs: list[str]


class Review(Strict):
    reviewer: Title
    comments: str | None = Field(default=None, max_length=1500)
    run: int = Field(default=1, ge=1)


Decision = Literal["approved", "rejected", "further_investigation"]


class Approval(Strict):
    status: Literal[
        "pending_approval", "approved", "rejected", "further_investigation"
    ] = "pending_approval"
    reviewer: str | None = None
    decision: Decision | None = None
    comments: str | None = None
    decided_at: str | None = None
    changes_applied: Literal[False] = False


class Event(Strict):
    sequence: int
    stage: Literal[
        "observe", "detect", "investigate", "diagnose", "recommend", "approval", "error"
    ]
    event: str
    timestamp: str
    tool: str | None = None
    parameters: Query | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    hypotheses: list[Hypothesis] | None = None
    round: int | None = None
    detail: dict[str, Any] | None = None


class Audit(Strict):
    incident_id: str
    run: int
    trace: list[Event]


class Usage(Strict):
    provider: str
    model: str
    returned_model: str | None = None
    prompt_version: str
    temperature: float | None = None
    seed: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: int = 0
    rounds: int = 0
    rounds_completed: int = 0
    duration_ms: int = 0
    external_services: list[str] = Field(default_factory=list)
    limits: Limits
    stop_reason: str | None = None
    playbook_version: str
    mode: Literal["deterministic", "model_multi_round", "model_fallback"] = (
        "deterministic"
    )
    model_calls: int = 0
    fallback_count: int = 0


class Package(Strict):
    schema_version: Literal["1.0"] = "1.0"
    incident: Incident
    detection: Detection
    investigation: Investigation
    diagnosis: Diagnosis
    recommendation: Recommendation
    approval: Approval
    audit: Audit
    usage: Usage

    @model_validator(mode="after")
    def check_refs(self):
        inv = self.investigation
        ids = {e.id for e in inv.evidence}
        if len(ids) != len(inv.evidence):
            raise ValueError("Duplicate evidence ID")
        refs = self.detection.related_alerts + (
            self.diagnosis.evidence_refs
            + self.detection.evidence_refs
            + self.recommendation.evidence_refs
            + inv.dependencies.evidence_refs
        )
        for item in [*inv.timeline, *self.diagnosis.causal_chain, *self.audit.trace]:
            refs += item.evidence_refs
        for h in inv.hypotheses + [
            h for event in self.audit.trace for h in event.hypotheses or []
        ]:
            refs += h.supporting_evidence + h.contradicting_evidence
        if set(refs) - ids:
            raise ValueError("Unknown citation")
        if (
            self.diagnosis.status == "likely"
            and len(
                {
                    e.path
                    for e in inv.evidence
                    if e.id in self.diagnosis.evidence_refs and not e.flagged
                }
            )
            < 2
        ):
            raise ValueError("Uncorroborated diagnosis")
        return self
