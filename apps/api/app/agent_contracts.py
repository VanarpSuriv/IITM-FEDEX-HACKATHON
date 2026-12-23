"""Strict contracts for multi-round model-driven investigation turns.

Every model output is validated for schema shape, closed read-only tool
membership, unique hypothesis IDs, existing unflagged evidence citations,
and logical consistency before the orchestrator acts on it.
"""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator, model_validator

from .schemas import Query, Strict
from .tools import TOOLS

ShortText = Annotated[str, StringConstraints(min_length=1, max_length=300)]
IdText = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
]
EvIdText = Annotated[str, StringConstraints(min_length=1, max_length=64)]


def _check_citations(
    supporting: list[str],
    contradicting: list[str],
    evidence_ids: set[str],
    flagged_ids: set[str] | None,
    overlap_message: str,
) -> None:
    """Reject flagged prompt-injection IDs, fabricated IDs, and support/contradict overlap."""
    cited = set(supporting) | set(contradicting)
    if flagged_ids and (cited & flagged_ids):
        raise ValueError("Flagged prompt-injection evidence cannot be cited")
    if cited - evidence_ids:
        raise ValueError("Unknown evidence")
    if set(supporting) & set(contradicting):
        raise ValueError(overlap_message)


class ToolRequest(Strict):
    """Typed read-only tool invocation proposed by the model."""

    tool: str = Field(min_length=1, max_length=64)
    query: Query = Field(default_factory=Query)
    purpose: str = Field(default="", max_length=300)

    @field_validator("query", mode="before")
    @classmethod
    def _coerce_query_dict(cls, value):
        if isinstance(value, dict):
            return Query.model_validate(value)
        return value

    @model_validator(mode="after")
    def allowed_tool(self):
        if self.tool not in TOOLS:
            raise ValueError("Unregistered tool")
        return self


class ModelHypothesis(Strict):
    """Competing causal hypothesis generated or added by the model."""

    id: IdText
    domain: str = Field(default="unknown", min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=500)
    mechanism: str = Field(min_length=1, max_length=500)
    component: str = Field(default="", max_length=160)
    evidence_needed: list[ShortText] = Field(min_length=1, max_length=8)
    tools: list[ShortText] = Field(min_length=1, max_length=8)
    rationale: str = Field(min_length=1, max_length=500)
    initial_requests: list[ToolRequest] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def allowed_tools(self):
        if set(self.tools) - TOOLS.keys():
            raise ValueError("Unregistered tool")
        if any(req.tool not in TOOLS for req in self.initial_requests):
            raise ValueError("Unregistered tool")
        return self


class InitialInvestigation(Strict):
    """Initial set of competing hypotheses before Round 1 tool execution."""

    hypotheses: list[ModelHypothesis] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [h.id for h in self.hypotheses]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate hypothesis")
        return self

    def validate_limits(self, max_hypotheses: int):
        """Ensure hypothesis count stays within the configured investigation budget."""
        if len(self.hypotheses) > max_hypotheses:
            raise ValueError("Hypothesis budget exceeded")
        return self


class EvidenceAssessment(Strict):
    """Per-hypothesis evaluation after examining retrieved unflagged evidence."""

    hypothesis_id: IdText
    status: Literal["unresolved", "supported", "contradicted", "abandoned"] = (
        "unresolved"
    )
    supporting: list[EvIdText] = Field(default_factory=list, max_length=100)
    contradicting: list[EvIdText] = Field(default_factory=list, max_length=100)
    unresolved: list[ShortText] = Field(default_factory=list, max_length=8)
    reasoning: str = Field(default="", max_length=600)
    revised_description: str | None = Field(default=None, max_length=500)
    revised_mechanism: str | None = Field(default=None, max_length=500)
    next_requests: list[ToolRequest] = Field(default_factory=list, max_length=8)
    next_tools: list[ShortText] = Field(default_factory=list, max_length=8)
    continue_investigation: bool

    @model_validator(mode="after")
    def allowed_tools(self):
        if set(self.next_tools) - TOOLS.keys():
            raise ValueError("Unregistered tool")
        if any(req.tool not in TOOLS for req in self.next_requests):
            raise ValueError("Unregistered tool")
        return self

    def validate_context(
        self,
        hypothesis_ids: set[str],
        evidence_ids: set[str],
        flagged_ids: set[str] | None = None,
    ):
        """Validate hypothesis membership, evidence provenance, and closed tools."""
        if self.hypothesis_id not in hypothesis_ids:
            raise ValueError("Unknown hypothesis")
        _check_citations(
            self.supporting,
            self.contradicting,
            evidence_ids,
            flagged_ids,
            "Evidence cannot support and contradict the same hypothesis",
        )
        if set(self.next_tools) - TOOLS.keys():
            raise ValueError("Unregistered tool")
        if any(req.tool not in TOOLS for req in self.next_requests):
            raise ValueError("Unregistered tool")
        return self


class RoundAssessment(Strict):
    """Batch evaluation returned by the model at the end of an investigation round."""

    assessments: list[EvidenceAssessment] = Field(min_length=1, max_length=16)
    new_hypotheses: list[ModelHypothesis] = Field(default_factory=list, max_length=4)
    gaps: list[ShortText] = Field(default_factory=list, max_length=16)
    continue_investigation: bool
    stop_reason: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def unique_entries(self):
        new_ids = [h.id for h in self.new_hypotheses]
        if len(new_ids) != len(set(new_ids)):
            raise ValueError("Duplicate hypothesis")
        target_ids = [a.hypothesis_id for a in self.assessments]
        if len(target_ids) != len(set(target_ids)):
            raise ValueError("Duplicate assessment")
        return self

    def validate_context(
        self,
        hypothesis_ids: set[str],
        evidence_ids: set[str],
        flagged_ids: set[str] | None = None,
        max_hypotheses: int | None = None,
    ):
        """Validate all round assessments and newly opened hypotheses against runtime state."""
        new_ids = {h.id for h in self.new_hypotheses}
        if new_ids & hypothesis_ids:
            raise ValueError("Duplicate hypothesis")
        known_ids = hypothesis_ids | new_ids
        for assessment in self.assessments:
            assessment.validate_context(known_ids, evidence_ids, flagged_ids)
        if max_hypotheses is not None:
            abandoned = {
                a.hypothesis_id for a in self.assessments if a.status == "abandoned"
            }
            active = (known_ids - abandoned)
            if len(active) > max_hypotheses:
                raise ValueError("Hypothesis budget exceeded")
        return self


class ProposedRecommendation(Strict):
    """Non-executable remediation proposal authored for human approval."""

    action: str = Field(default="Collect more evidence", min_length=1, max_length=160)
    target_component: str = Field(default="unknown", max_length=160)
    target_file: str | None = Field(default=None, max_length=260)
    proposed_change: str = Field(default="", max_length=1000)
    reason: str = Field(default="", max_length=1000)
    risk: str = Field(default="", max_length=600)
    validation_plan: list[ShortText] = Field(default_factory=list, max_length=8)
    rollback_plan: str = Field(default="", max_length=600)
    status: Literal["proposed_not_applied"] = "proposed_not_applied"


class ModelDiagnosis(Strict):
    """Final model-authored diagnosis subject to deterministic corroboration gates."""

    status: Literal["strongly_supported", "probable", "inconclusive", "false_alarm"]
    domain: str = Field(default="unknown", min_length=1, max_length=80)
    severity: Literal["critical", "high", "medium", "low", "none"] = "medium"
    affected_components: list[ShortText] = Field(default_factory=list, max_length=20)
    root_cause: str = Field(max_length=1000)
    causal_sequence: list[ShortText] = Field(default_factory=list, max_length=20)
    supporting: list[EvIdText] = Field(default_factory=list, max_length=100)
    contradicting: list[EvIdText] = Field(default_factory=list, max_length=100)
    missing: list[ShortText] = Field(default_factory=list, max_length=20)
    alternative_explanations: list[ShortText] = Field(
        default_factory=list, max_length=12
    )
    confidence_rationale: str = Field(default="", max_length=600)
    limitations: list[ShortText] = Field(default_factory=list, max_length=16)
    recommendation: ProposedRecommendation | None = None

    def validate_context(
        self, evidence_ids: set[str], flagged_ids: set[str] | None = None
    ):
        """Validate evidence citations and non-inconclusive support requirements."""
        _check_citations(
            self.supporting,
            self.contradicting,
            evidence_ids,
            flagged_ids,
            "Conflicting evidence classification",
        )
        if self.status in {"strongly_supported", "probable"}:
            if not self.supporting:
                raise ValueError("Diagnosis requires supporting evidence")
            if not self.root_cause.strip():
                raise ValueError("Diagnosis requires non-empty root_cause")
        return self
