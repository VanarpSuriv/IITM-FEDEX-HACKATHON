import pytest
from pydantic import ValidationError

from apps.api.app.agent_contracts import (
    EvidenceAssessment,
    InitialInvestigation,
    ModelDiagnosis,
    ModelHypothesis,
    ProposedRecommendation,
    RoundAssessment,
    ToolRequest,
)


def _hyp(hid="H-01", tools=None, **kw):
    return ModelHypothesis(
        id=hid,
        domain=kw.get("domain", "api_dependency"),
        description=kw.get("description", "API timeout"),
        mechanism=kw.get("mechanism", "Upstream 504"),
        component=kw.get("component", "api_gw"),
        evidence_needed=kw.get("evidence_needed", ["logs"]),
        tools=tools if tools is not None else ["search_logs"],
        rationale=kw.get("rationale", "Alert mentions API"),
        initial_requests=kw.get("initial_requests", []),
    )


def test_unregistered_model_tool_rejected():
    with pytest.raises(ValidationError):
        ModelHypothesis(
            id="h",
            description="d",
            mechanism="m",
            component="c",
            evidence_needed=["logs"],
            tools=["restart"],
            rationale="r",
        )


def test_fabricated_evidence_rejected():
    assessment = EvidenceAssessment(
        hypothesis_id="h",
        supporting=["EV-fake"],
        contradicting=[],
        unresolved=[],
        next_tools=[],
        continue_investigation=False,
    )
    with pytest.raises(ValueError, match="Unknown evidence"):
        assessment.validate_context({"h"}, {"EV-real"})


def test_unsupported_diagnosis_rejected():
    diagnosis = ModelDiagnosis(
        status="probable",
        root_cause="cause",
        supporting=[],
        contradicting=[],
        missing=[],
    )
    with pytest.raises(ValueError, match="supporting evidence"):
        diagnosis.validate_context(set())


def test_initial_investigation_min_and_duplicate_and_limit():
    with pytest.raises(ValidationError):
        InitialInvestigation(hypotheses=[_hyp("H-01")])
    with pytest.raises(ValidationError, match="Duplicate hypothesis"):
        InitialInvestigation(hypotheses=[_hyp("H-01"), _hyp("H-01")])
    init = InitialInvestigation(hypotheses=[_hyp("H-01"), _hyp("H-02"), _hyp("H-03")])
    with pytest.raises(ValueError, match="budget exceeded"):
        init.validate_limits(2)
    assert init.validate_limits(3) is init


def test_hypothesis_id_regex_and_extra_forbid_and_strict():
    with pytest.raises(ValidationError):
        _hyp("bad id with spaces")
    with pytest.raises(ValidationError):
        ModelHypothesis(
            id="H-01",
            description="d",
            mechanism="m",
            component="c",
            evidence_needed=["logs"],
            tools=["search_logs"],
            rationale="r",
            unexpected="boom",
        )
    with pytest.raises(ValidationError):
        EvidenceAssessment(
            hypothesis_id="H-01",
            supporting=[],
            contradicting=[],
            unresolved=[],
            next_tools=[],
            continue_investigation="false",  # type: ignore[arg-type]
        )


def test_tool_request_validation():
    req = ToolRequest(
        tool="search_logs",
        query={"component": "tracking_api", "keywords": ["200"], "limit": 10},
        purpose="Check HTTP statuses",
    )
    assert req.query.component == "tracking_api"
    assert req.query.limit == 10
    with pytest.raises(ValidationError):
        ToolRequest(tool="exec_shell", query={}, purpose="bad")
    with pytest.raises(ValidationError):
        ToolRequest(tool="search_logs", query={"command": "ls"}, purpose="bad")


def test_assessment_overlap_unknown_hyp_unregistered_next_tools_and_flagged():
    with pytest.raises(ValidationError):
        EvidenceAssessment(
            hypothesis_id="H-01",
            next_tools=["deploy_fix"],
            continue_investigation=True,
        )
    overlap = EvidenceAssessment(
        hypothesis_id="H-01",
        supporting=["EV-1-001"],
        contradicting=["EV-1-001"],
        continue_investigation=False,
    )
    with pytest.raises(ValueError, match="support and contradict"):
        overlap.validate_context({"H-01"}, {"EV-1-001"})
    unknown_h = EvidenceAssessment(
        hypothesis_id="H-99",
        supporting=[],
        contradicting=[],
        continue_investigation=False,
    )
    with pytest.raises(ValueError, match="Unknown hypothesis"):
        unknown_h.validate_context({"H-01"}, set())
    flagged = EvidenceAssessment(
        hypothesis_id="H-01",
        supporting=["EV-1-002"],
        contradicting=[],
        continue_investigation=False,
    )
    with pytest.raises(ValueError, match="Flagged prompt-injection"):
        flagged.validate_context({"H-01"}, {"EV-1-001"}, flagged_ids={"EV-1-002"})


def test_round_assessment_batch_and_new_hypothesis_rules():
    ra = RoundAssessment(
        assessments=[
            EvidenceAssessment(
                hypothesis_id="H-01",
                status="abandoned",
                contradicting=["EV-1-001"],
                reasoning="Refuted by 200 OK logs",
                continue_investigation=True,
            ),
            EvidenceAssessment(
                hypothesis_id="H-03",
                status="supported",
                supporting=["EV-1-002"],
                reasoning="Schema drop found",
                revised_description="Contract removed parcel_id",
                revised_mechanism="Producer dropped field",
                next_requests=[
                    ToolRequest(
                        tool="inspect_schema",
                        query={"component": "parcel_feed", "limit": 10},
                        purpose="Inspect contract diff",
                    )
                ],
                continue_investigation=False,
            ),
        ],
        new_hypotheses=[_hyp("H-03", domain="schema_contract", tools=["inspect_schema"])],
        gaps=["Check upstream commit"],
        continue_investigation=True,
    )
    assert (
        ra.validate_context(
            {"H-01", "H-02"}, {"EV-1-001", "EV-1-002"}, flagged_ids=set(), max_hypotheses=2
        )
        is ra
    )
    with pytest.raises(ValueError, match="Duplicate hypothesis"):
        ra.validate_context({"H-01", "H-03"}, {"EV-1-001", "EV-1-002"})


def test_model_diagnosis_statuses_and_flagged_and_recommendation():
    with pytest.raises(ValueError, match="supporting evidence"):
        ModelDiagnosis(
            status="strongly_supported",
            root_cause="Missing field",
            supporting=[],
        ).validate_context({"EV-1-001"})
    with pytest.raises(ValueError, match="non-empty root_cause"):
        ModelDiagnosis(
            status="strongly_supported",
            root_cause="   ",
            supporting=["EV-1-001"],
        ).validate_context({"EV-1-001"})
    with pytest.raises(ValueError, match="Conflicting evidence"):
        ModelDiagnosis(
            status="probable",
            root_cause="Cause",
            supporting=["EV-1-001"],
            contradicting=["EV-1-001"],
        ).validate_context({"EV-1-001"})
    with pytest.raises(ValueError, match="Flagged prompt-injection"):
        ModelDiagnosis(
            status="probable",
            root_cause="Cause",
            supporting=["EV-1-009"],
        ).validate_context({"EV-1-001"}, flagged_ids={"EV-1-009"})
    fa = ModelDiagnosis(
        status="false_alarm",
        domain="none",
        severity="none",
        root_cause="All health checks passed",
        supporting=["EV-1-001", "EV-1-002"],
        recommendation=ProposedRecommendation(
            action="Verify alert threshold",
            target_component="router",
            proposed_change="Review alert sensitivity",
        ),
    )
    assert fa.validate_context({"EV-1-001", "EV-1-002"}) is fa
    with pytest.raises(ValidationError):
        ProposedRecommendation(status="applied")  # type: ignore[arg-type]
