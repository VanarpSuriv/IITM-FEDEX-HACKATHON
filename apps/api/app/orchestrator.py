import json
import threading
from time import monotonic
from typing import Any

from .agent_contracts import (
    InitialInvestigation,
    ModelDiagnosis,
    RoundAssessment,
)
from .analysis import (
    chronology,
    claim,
    evaluate,
    excerpt,
    features,
    graph,
    scope,
    summarize,
    unique,
    validate_grounding,
    validate_grounding_model,
)
from .config import AGENT_PROMPT_VERSION, LIMITS, MODEL, PROMPT_VERSION, PROVIDER
from .planner import (
    BOOKS,
    VERSION,
    Compatible,
    Mock,
    ModelOutputError,
    ModelTimeoutError,
    TokenBudgetError,
    TurnUsage,
)
from .schemas import (
    Approval,
    Audit,
    Detection,
    Diagnosis,
    Event,
    Hypothesis,
    Investigation,
    Package,
    Query,
    Recommendation,
    Target,
    Usage,
)
from .tools import TOOLS, Bundle, Registry, now

TOOL_DESCRIPTIONS: dict[str, str] = {
    "read_signal": "Raw alert signal",
    "search_logs": "Service/pipeline logs",
    "get_metric_series": "Metrics and thresholds",
    "get_pipeline_runs": "Pipeline/DAG run statuses",
    "inspect_configuration": "Runtime/pipeline configs",
    "get_recent_changes": "Recent deploys/changes",
    "inspect_git_history": "Git commit history",
    "inspect_schema": "Contracts and schema diffs",
    "trace_dependencies": "Upstream/downstream edges",
    "search_past_incidents": "Past incident records",
    "inspect_source_data": "Bounded source samples",
    "get_component_metadata": "Component metadata",
}


def _run_with_timeout(fn, timeout_s: float):
    """Execute fn on a daemon thread so timed-out calls never starve a shared pool."""
    if timeout_s <= 0:
        raise ModelTimeoutError("Model timeout")
    box: dict[str, Any] = {}

    def target():
        try:
            box["value"] = fn()
        except BaseException as exc:  # pragma: no cover - captured and re-raised
            box["error"] = exc

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(timeout=timeout_s)
    if worker.is_alive():
        raise ModelTimeoutError("Model timeout")
    if "error" in box:
        raise box["error"]
    return box.get("value")


def _tool_catalog(available: set[str]) -> dict[str, str]:
    """Return compact descriptions for currently available read-only tools only."""
    return {
        name: f"{kind}: {TOOL_DESCRIPTIONS.get(name, kind)}"
        for name, kind in TOOLS.items()
        if kind in available
    }


def _request_key(tool: str, query: Query) -> str:
    return tool + "::" + json.dumps(query.model_dump(), sort_keys=True)


def _evidence_for_model(
    records: list[Any],
    max_bytes: int,
    prioritize_ids: set[str] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Serialize non-flagged evidence entries within max_bytes, dropping all flagged records."""
    flagged_count = sum(1 for e in records if e.flagged)
    safe = [e for e in records if not e.flagged]
    if prioritize_ids:
        safe.sort(key=lambda e: (0 if e.id in prioritize_ids else 1, chronology(e)))
    else:
        safe.sort(key=chronology)
    items: list[dict[str, Any]] = []
    used = 2
    for e in safe:
        entry = {
            "id": e.id,
            "kind": e.kind,
            "path": e.path,
            "component": e.component,
            "timestamp": e.timestamp,
            "content": e.content[:600],
        }
        encoded = json.dumps(entry, separators=(",", ":"), ensure_ascii=True)
        cost = len(encoded.encode("utf-8")) + 1
        if items and used + cost > max_bytes:
            break
        if used + cost <= max_bytes or not items:
            items.append(entry)
            used += cost
    return items, flagged_count


def _hypothesis_summary(h: Hypothesis) -> dict[str, Any]:
    return {
        "id": h.id,
        "domain": h.domain,
        "status": h.status,
        "origin": h.origin,
        "description": h.description,
        "mechanism": h.mechanism,
        "supporting_evidence": h.supporting_evidence,
        "contradicting_evidence": h.contradicting_evidence,
        "evidence_needed": h.evidence_needed,
        "revision_history": h.revision_history,
    }


def _heuristic_hypothesis_confidence(
    status: str, supporting: list[str], contradicting: list[str], by_id: dict[str, Any]
) -> float:
    if status == "abandoned":
        return 0.0
    sup_paths = len({by_id[eid].path for eid in supporting if eid in by_id})
    con_paths = len({by_id[eid].path for eid in contradicting if eid in by_id})
    if status == "supported" and sup_paths >= 2:
        score = 0.65 + 0.08 * min(4, sup_paths) - 0.12 * min(3, con_paths)
        return round(max(0.0, min(0.92, score)), 2)
    score = 0.18 * min(3, sup_paths) - 0.12 * min(3, con_paths)
    return round(max(0.0, min(0.45, score)), 2)


def _merge_turn_into_usage(usage: Usage, turn: TurnUsage | None) -> None:
    if turn is None:
        return
    usage.model_calls += max(1, turn.attempts)
    if turn.input_tokens is not None:
        usage.input_tokens = (usage.input_tokens or 0) + turn.input_tokens
    if turn.output_tokens is not None:
        usage.output_tokens = (usage.output_tokens or 0) + turn.output_tokens
    if turn.returned_model:
        usage.returned_model = turn.returned_model
    if turn.service and turn.service not in usage.external_services:
        usage.external_services.append(turn.service)
    if turn.temperature is not None:
        usage.temperature = turn.temperature


def _build_safe_inconclusive_package(
    incident,
    registry: Registry,
    audit: Audit,
    usage: Usage,
    hs: list[Hypothesis],
    gaps: list[str],
    limitations: list[str],
    log,
    start: float,
    root_cause: str,
) -> Package:
    """Build a strictly grounded inconclusive package when a model run hits a hard stop."""
    safe_rows = sorted(
        [e for e in registry.store.values() if not e.flagged], key=chronology
    )
    focus = incident.component or next(
        (e.component for e in safe_rows if e.component), "unknown"
    )
    deps = graph(safe_rows, focus)
    missing = unique([*gaps, *limitations])
    det = Detection(
        incident_status="inconclusive",
        failure_domain="unknown",
        severity="unknown",
        first_affected_component=focus,
        business_impact="No verified business impact",
        affected_components=unique([e.component for e in safe_rows if e.component]),
        related_alerts=[e.id for e in safe_rows if e.kind == "signal"],
        detection_rationale=[usage.stop_reason or "Investigation terminated early"],
        evidence_refs=[],
        confidence=0.25,
    )
    diag = Diagnosis(
        status="inconclusive",
        outcome="inconclusive",
        severity=None,
        domain="unknown",
        symptom=incident.signal,
        root_cause=root_cause,
        evidence_refs=[],
        affected_component=focus,
        affected_components=det.affected_components,
        causal_chain=[],
        causal_sequence=[],
        confidence=0.25,
        confidence_basis="heuristic",
        missing_evidence=missing,
        alternative_explanations=[h.description for h in hs],
        limitations=unique(limitations),
    )
    rec = Recommendation(
        action="Collect more evidence",
        target=Target(component=focus, file=None),
        proposed_change="Collect additional verified telemetry or resolve model availability before making any change.",
        reason=root_cause,
        status="proposed_not_applied",
        risk="Acting on incomplete evidence may worsen the incident.",
        impact=unique(det.affected_components + deps.downstream),
        validation_plan=["Review audit trace limitations before re-running investigation."],
        rollback_plan="No system change proposed.",
        evidence_refs=[],
    )
    log("diagnose", f"inconclusive · {usage.stop_reason or 'stopped'}")
    for lim in unique(limitations):
        log("diagnose", lim)
    log("recommend", rec.action + " · proposed only")
    inv = Investigation(
        hypotheses=hs,
        timeline=[claim(e) for e in safe_rows if e.timestamp],
        dependencies=deps,
        evidence=list(registry.store.values()),
    )
    pkg = Package(
        incident=incident,
        detection=det,
        diagnosis=diag,
        investigation=inv,
        recommendation=rec,
        approval=Approval(),
        audit=audit,
        usage=usage,
    )
    validate_grounding_model(pkg, registry.store, incident.component)
    log("approval", "Awaiting human review · no changes applied")
    usage.duration_ms = round((monotonic() - start) * 1000)
    return pkg


def _investigate_deterministic(
    incident,
    records,
    run,
    publish,
    limits,
    provider,
    provider_name,
    model_name,
    fallback_from_error: str | None = None,
):
    start = monotonic()
    deadline = start + limits.seconds
    usage = Usage(
        provider=provider_name,
        model=model_name,
        prompt_version=PROMPT_VERSION,
        limits=limits,
        playbook_version=VERSION,
        mode="model_fallback" if fallback_from_error else "deterministic",
        fallback_count=1 if fallback_from_error else 0,
    )
    audit = Audit(incident_id=incident.id, run=run, trace=[])
    registry = Registry(Bundle(records), run)
    available = registry.connector.available()
    remaining = set(available)
    gaps = []
    if fallback_from_error:
        gaps.append(fallback_from_error)

    def log(stage, event, **kw):
        item = Event(
            sequence=len(audit.trace) + 1,
            stage=stage,
            event=event,
            timestamp=now(),
            round=usage.rounds,
            **kw,
        )
        audit.trace.append(item)
        publish(item)

    def exhausted():
        if monotonic() >= deadline:
            usage.stop_reason = "Duration budget reached"
        elif usage.tool_calls >= limits.calls:
            usage.stop_reason = "Tool budget reached"
        return bool(usage.stop_reason)

    def fetch(kind, stage):
        if kind not in remaining or exhausted():
            return
        remaining.remove(kind)
        tool = next(t for t, v in TOOLS.items() if v == kind)
        q = Query(limit=min(100, 40 * run), near=incident.timestamp)
        result = registry.invoke(tool, q)
        usage.tool_calls += 1
        refs = [e.id for e in result.evidence]
        log(
            stage,
            result.error or f"Retrieved {len(refs)} {kind} records",
            tool=tool,
            parameters=q,
            evidence_refs=refs,
        )
        if result.error:
            gaps.append(result.error)
        if result.truncated:
            gaps.append(f"Partial {kind} sample ({q.limit} records).")
        flagged = [e.id for e in result.evidence if e.flagged]
        if flagged:
            log(stage, "Instruction-like content excluded", evidence_refs=flagged)

    def current():
        return scope(registry.store.values(), incident.component)

    log(
        "observe",
        f"Signal received · {len(available)} source types · {provider_name} / {model_name}",
    )
    if fallback_from_error:
        log("error", fallback_from_error)
    fetch("signal", "observe")
    log("detect", "Checking for independent failure and health signals")
    for k in ["logs", "runs", "metrics", "dependencies"]:
        fetch(k, "detect")
    info = features(current())
    if incident.timestamp:
        log(
            "detect",
            "Scoring dated observations from 24 hours before through one hour after the signal",
        )
    sources = sorted(remaining)
    plan = Mock().plan(info, sources, usage, 0)
    if provider is not None and not exhausted():
        try:
            remaining_time = max(0.001, deadline - monotonic())
            plan = _run_with_timeout(
                lambda: provider.plan(info, sources, usage, remaining_time),
                remaining_time,
            )
            usage.model_calls += 1
            usage.external_services = unique(usage.external_services)
            log("detect", "Validated model plan · " + ", ".join(plan.domains))
        except Exception as e:
            usage.fallback_count += 1
            log(
                "detect",
                f"Model plan unavailable ({type(e).__name__}). Using local ranking.",
            )
            gaps.append("External plan unavailable. Used deterministic fallback.")
    order = unique(plan.domains + Mock().plan(info, sources, usage, 0).domains)
    hs = []
    for d in order[: limits.hypotheses]:
        hs.append(
            Hypothesis(
                id=f"H-{len(hs) + 1:02}",
                domain=d,
                description=BOOKS[d].description,
                origin="playbook",
            )
        )
        log(
            "investigate",
            f"Opened {hs[-1].id} · {hs[-1].description}",
            hypotheses=list(hs),
        )
    for i in range(limits.rounds):
        usage.rounds = i + 1
        usage.rounds_completed = i + 1
        log(
            "investigate",
            f"Round {i + 1} · compare candidates against retrieved sources",
        )
        ranked = sorted(hs, key=lambda h: -h.confidence)
        choices = unique(
            plan.sources + [s for h in ranked for s in BOOKS[h.domain].sources]
        )
        if i or run > 1 or "unknown" in order[: limits.hypotheses]:
            choices = unique(choices + BOOKS["unknown"].sources)
        for k in [s for s in choices if s in remaining][:2]:
            fetch(k, "investigate")
        rows = current()
        updated = features(rows)
        outsider = max(updated, key=lambda d: updated[d]["score"])
        if (
            outsider not in [h.domain for h in hs]
            and updated[outsider]["mechanisms"]
            and updated[outsider]["score"] > max(updated[h.domain]["score"] for h in hs)
        ):
            old = min(hs, key=lambda h: updated[h.domain]["score"])
            hs.remove(old)
            log(
                "investigate",
                f"Retired {old.id} · weaker support after new observations",
            )
            hs.append(
                Hypothesis(
                    id=f"H-R{i + 1}",
                    domain=outsider,
                    description=BOOKS[outsider].description,
                    origin="playbook",
                )
            )
            log("investigate", "Opened alternative · " + outsider, hypotheses=list(hs))
        for index, h in enumerate(hs):
            v = evaluate(h, rows)
            hs[index] = v
            log(
                "investigate",
                f"{h.id} {v.status} · {h.confidence:.0%} to {v.confidence:.0%} · {v.reasoning_summary}",
                hypotheses=list(hs),
                evidence_refs=v.supporting_evidence + v.contradicting_evidence,
            )
        if exhausted():
            break
        if not remaining:
            usage.stop_reason = "Available sources exhausted"
            break
        strong = [h for h in hs if h.status == "supported"]
        if (
            len(strong) == 1
            and strong[0].confidence >= 0.8
            and not remaining.intersection(BOOKS[strong[0].domain].sources)
            and run == 1
        ):
            usage.stop_reason = "Corroborated mechanism"
            break
        log(
            "investigate",
            "Checking additional sources for alternatives and contradictions",
        )
    if not usage.stop_reason:
        usage.stop_reason = "Round budget reached"
    if "budget" in usage.stop_reason:
        gaps.append(usage.stop_reason)
    if remaining:
        gaps.append("Unexamined sources · " + ", ".join(sorted(remaining)))
    log("diagnose", usage.stop_reason)
    det, deps, diag, rec = summarize(incident, current(), hs, gaps)
    log(
        "diagnose",
        f"{det.incident_status} · {diag.status} · {diag.confidence:.0%}",
        evidence_refs=diag.evidence_refs,
    )
    for gap in diag.missing_evidence:
        log("diagnose", gap)
    log("recommend", rec.action + " · proposed only", evidence_refs=rec.evidence_refs)
    inv = Investigation(
        hypotheses=hs,
        timeline=[claim(e) for e in current() if e.timestamp],
        dependencies=deps,
        evidence=list(registry.store.values()),
    )
    package = Package(
        incident=incident,
        detection=det,
        diagnosis=diag,
        investigation=inv,
        recommendation=rec,
        approval=Approval(),
        audit=audit,
        usage=usage,
    )
    validate_grounding(package, registry.store, incident.component)
    log("approval", "Awaiting human review · no changes applied")
    usage.duration_ms = round((monotonic() - start) * 1000)
    return package


def _investigate_multi_round(
    incident,
    records,
    run,
    publish,
    limits,
    agent_provider,
    provider_name,
    model_name,
    allow_initial_fallback: bool,
):
    start = monotonic()
    deadline = start + limits.seconds
    usage = Usage(
        provider=provider_name,
        model=model_name,
        prompt_version=AGENT_PROMPT_VERSION,
        limits=limits,
        playbook_version=VERSION,
        mode="model_multi_round",
    )
    audit = Audit(incident_id=incident.id, run=run, trace=[])
    registry = Registry(Bundle(records), run)
    available = registry.connector.available()
    executed: set[str] = set()
    gaps: list[str] = []
    limitations: list[str] = []
    hs: list[Hypothesis] = []
    round_num = 0

    def log(stage, event, **kw):
        item = Event(
            sequence=len(audit.trace) + 1,
            stage=stage,
            event=event,
            timestamp=now(),
            round=round_num,
            **kw,
        )
        audit.trace.append(item)
        publish(item)

    def used_tokens() -> int:
        return (usage.input_tokens or 0) + (usage.output_tokens or 0)

    def budget_exhausted() -> str | None:
        if monotonic() >= deadline:
            return "Duration budget reached"
        if usage.tool_calls >= limits.calls:
            return "Tool budget reached"
        if len(registry.store) >= limits.evidence_records:
            return "Evidence record budget reached"
        if usage.model_calls >= limits.model_calls:
            return "Model call budget reached"
        if used_tokens() >= limits.tokens:
            return "Token budget reached"
        return None

    def model_budget_error() -> str | None:
        if monotonic() >= deadline:
            return "Duration budget reached"
        if usage.model_calls >= limits.model_calls:
            return "Model call budget reached"
        if limits.tokens - used_tokens() < 64:
            return "Token budget reached"
        return None

    def call_model(fn, context: dict[str, Any]):
        err = model_budget_error()
        if err:
            raise TokenBudgetError(err) if "Token" in err or "call" in err else ModelTimeoutError(err)
        remaining_time = max(0.001, deadline - monotonic())
        call_timeout = min(limits.model_timeout_seconds, remaining_time)
        # Keep a 1.0s inner margin so HTTP aborts and returns partial turn_usage before watchdog fires.
        inner_timeout = call_timeout - 1.0 if call_timeout > 3.0 else call_timeout
        snapshot = usage.model_copy(deep=True)
        try:
            result = _run_with_timeout(
                lambda: fn(context, snapshot, inner_timeout), call_timeout
            )
        except (ModelTimeoutError, TokenBudgetError, ModelOutputError) as exc:
            # Preserve tokens and model_calls recorded from any completed attempt before failure.
            if getattr(exc, "turn_usage", None) is not None:
                _merge_turn_into_usage(usage, exc.turn_usage)
            raise
        if isinstance(result, tuple) and len(result) == 2:
            parsed, turn = result
        else:
            parsed, turn = result, TurnUsage()
        _merge_turn_into_usage(usage, turn)
        return parsed

    def execute_request(req_tool: str, req_query: Any, purpose: str) -> list[str]:
        if req_tool not in TOOLS:
            limitations.append(f"Rejected unregistered tool request: {req_tool}")
            log(
                "investigate",
                f"Rejected unregistered tool · {req_tool}",
                detail={"rejected_tool": req_tool, "reason": "unregistered_tool"},
            )
            return []
        try:
            q = (
                req_query
                if isinstance(req_query, Query)
                else Query.model_validate(req_query or {})
            )
        except Exception as exc:
            limitations.append(
                f"Rejected invalid query for {req_tool} ({type(exc).__name__})"
            )
            log(
                "investigate",
                f"Rejected invalid query · {req_tool}",
                detail={"rejected_tool": req_tool, "reason": "invalid_query"},
            )
            return []
        if TOOLS[req_tool] not in available:
            log(
                "investigate",
                f"Skipped unavailable source tool · {req_tool}",
                detail={"tool": req_tool, "reason": "source_unavailable"},
            )
            return []
        key = _request_key(req_tool, q)
        if key in executed:
            return []
        if monotonic() >= deadline:
            usage.stop_reason = "Duration budget reached"
            return []
        if usage.tool_calls >= limits.calls:
            usage.stop_reason = "Tool budget reached"
            return []
        if len(registry.store) >= limits.evidence_records:
            usage.stop_reason = "Evidence record budget reached"
            return []
        executed.add(key)
        res = registry.invoke(req_tool, q)
        usage.tool_calls += 1
        refs = [e.id for e in res.evidence]
        log(
            "investigate" if round_num >= 1 else "observe",
            res.error or f"Retrieved {len(refs)} {TOOLS[req_tool]} records",
            tool=req_tool,
            parameters=q,
            evidence_refs=refs,
            detail={
                "tool": req_tool,
                "purpose": purpose[:200],
                "retrieved": len(refs),
                "truncated": res.truncated,
            },
        )
        if res.error:
            gaps.append(res.error)
        if res.truncated:
            gaps.append(f"Partial {TOOLS[req_tool]} sample ({q.limit} records).")
        flagged = [e.id for e in res.evidence if e.flagged]
        if flagged:
            limitations.append(
                f"Excluded {len(flagged)} flagged instruction-like record(s)."
            )
            log(
                "investigate" if round_num >= 1 else "observe",
                "Instruction-like content excluded",
                evidence_refs=flagged,
                detail={"excluded_flagged_count": len(flagged)},
            )
        return refs

    log(
        "observe",
        f"Signal received · {len(available)} source types · {provider_name} / {model_name} (multi-round)",
        detail={"mode": "model_multi_round", "available_sources": sorted(available)},
    )
    if "signal" in available:
        execute_request(
            "read_signal",
            Query(limit=min(100, 40 * run), near=incident.timestamp),
            "Read initial incident signal",
        )

    catalog = _tool_catalog(available)
    signal_ev, signal_flagged = _evidence_for_model(
        list(registry.store.values()), limits.evidence_bytes
    )
    init_context = {
        "incident": {
            "id": incident.id,
            "name": incident.name,
            "signal": incident.signal,
            "component": incident.component,
            "timestamp": incident.timestamp,
        },
        "available_tools": catalog,
        "available_sources": sorted(available),
        "evidence": signal_ev,
        "excluded_flagged_count": signal_flagged,
        "budget": {
            "hypotheses": limits.hypotheses,
            "rounds": limits.rounds,
            "calls_remaining": max(0, limits.calls - usage.tool_calls),
            "model_calls_remaining": max(0, limits.model_calls - usage.model_calls),
            "tokens_remaining": max(0, limits.tokens - used_tokens()),
        },
    }

    try:
        initial = call_model(agent_provider.generate_hypotheses, init_context)
        if not isinstance(initial, InitialInvestigation):
            initial = InitialInvestigation.model_validate(initial)
        initial.validate_limits(limits.hypotheses)
        for mh in initial.hypotheses:
            if set(mh.tools) - TOOLS.keys() or any(
                r.tool not in TOOLS for r in mh.initial_requests
            ):
                raise ValueError("Unregistered tool in hypothesis")
    except TokenBudgetError as exc:
        usage.stop_reason = str(exc)
        limitations.append(usage.stop_reason)
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            f"Inconclusive. {usage.stop_reason} before hypothesis generation.",
        )
    except (ModelTimeoutError, TimeoutError):
        usage.stop_reason = "Model timeout"
        limitations.append("Model timed out during hypothesis generation.")
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            "Inconclusive. Model timed out during hypothesis generation.",
        )
    except Exception as exc:
        if allow_initial_fallback and not isinstance(exc, ModelOutputError):
            return _investigate_deterministic(
                incident,
                records,
                run,
                publish,
                limits,
                None,
                provider_name,
                model_name,
                fallback_from_error=(
                    f"External model unavailable ({type(exc).__name__}); used deterministic fallback."
                ),
            )
        usage.stop_reason = f"Invalid hypothesis response ({type(exc).__name__})"
        limitations.append(usage.stop_reason)
        log("error", usage.stop_reason, detail={"error": type(exc).__name__})
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            "Inconclusive. Hypothesis generation failed validation.",
        )

    pending_requests: list[tuple[str, Any, str]] = []
    has_explicit_initial = any(mh.initial_requests for mh in initial.hypotheses)
    for mh in initial.hypotheses:
        h = Hypothesis(
            id=mh.id,
            domain=mh.domain,
            description=mh.description,
            mechanism=mh.mechanism,
            rationale=mh.rationale,
            evidence_needed=list(mh.evidence_needed),
            origin="model",
            status="unresolved",
            confidence=0.0,
        )
        hs.append(h)
        if has_explicit_initial:
            for req in mh.initial_requests:
                pending_requests.append((req.tool, req.query, req.purpose or f"Test {mh.id}"))
        else:
            for tool_name in mh.tools:
                pending_requests.append(
                    (
                        tool_name,
                        Query(
                            component=mh.component or None,
                            limit=min(100, 40 * run),
                            near=incident.timestamp,
                        ),
                        f"Test {mh.id}",
                    )
                )

    log(
        "investigate",
        f"Generated {len(hs)} competing hypotheses",
        hypotheses=[h.model_copy(deep=True) for h in hs],
        detail={
            "hypotheses": [
                {"id": h.id, "domain": h.domain, "description": h.description}
                for h in hs
            ],
            "planned_tools": [t for t, _, _ in pending_requests],
        },
    )

    for round_idx in range(1, limits.rounds + 1):
        round_num = round_idx
        usage.rounds = round_idx
        usage.rounds_completed = round_idx
        log(
            "investigate",
            f"Round {round_idx} · execute selected read-only tools",
            detail={"requested_tools": [t for t, _, _ in pending_requests]},
        )
        new_evidence_ids: set[str] = set()
        for tool_name, tool_query, purpose in pending_requests:
            if usage.stop_reason:
                break
            refs = execute_request(tool_name, tool_query, purpose)
            new_evidence_ids.update(refs)

        if usage.stop_reason:
            limitations.append(usage.stop_reason)
            break

        unflagged_ids = {e.id for e in registry.store.values() if not e.flagged}
        flagged_ids = {e.id for e in registry.store.values() if e.flagged}
        ev_payload, excluded_flagged = _evidence_for_model(
            list(registry.store.values()), limits.evidence_bytes, new_evidence_ids
        )
        assess_context = {
            "round": round_idx,
            "incident": {
                "id": incident.id,
                "name": incident.name,
                "signal": incident.signal,
                "component": incident.component,
                "timestamp": incident.timestamp,
            },
            "hypotheses": [_hypothesis_summary(h) for h in hs],
            "available_tools": catalog,
            "evidence": ev_payload,
            "new_evidence_ids": sorted(new_evidence_ids - flagged_ids),
            "excluded_flagged_count": excluded_flagged,
            "gaps_so_far": unique(gaps),
            "budget": {
                "rounds_remaining": limits.rounds - round_idx,
                "calls_remaining": max(0, limits.calls - usage.tool_calls),
                "model_calls_remaining": max(0, limits.model_calls - usage.model_calls),
                "tokens_remaining": max(0, limits.tokens - used_tokens()),
                "hypotheses_limit": limits.hypotheses,
            },
        }
        try:
            assessment = call_model(agent_provider.assess_evidence, assess_context)
            if not isinstance(assessment, RoundAssessment):
                assessment = RoundAssessment.model_validate(assessment)
            # Strip & audit any unregistered tools that bypassed contract parsing (defense in depth).
            sanitized_assessments = []
            for ev_a in assessment.assessments:
                valid_reqs = []
                for req in ev_a.next_requests:
                    if req.tool not in TOOLS:
                        limitations.append(f"Rejected unregistered tool request: {req.tool}")
                        log(
                            "investigate",
                            f"Rejected unregistered tool · {req.tool}",
                            detail={"rejected_tool": req.tool, "reason": "unregistered_tool"},
                        )
                    else:
                        valid_reqs.append(req)
                valid_tools = []
                for tool_name in ev_a.next_tools:
                    if tool_name not in TOOLS:
                        limitations.append(f"Rejected unregistered tool request: {tool_name}")
                        log(
                            "investigate",
                            f"Rejected unregistered tool · {tool_name}",
                            detail={"rejected_tool": tool_name, "reason": "unregistered_tool"},
                        )
                    else:
                        valid_tools.append(tool_name)
                if len(valid_reqs) != len(ev_a.next_requests) or len(valid_tools) != len(ev_a.next_tools):
                    ev_a = ev_a.model_copy(
                        update={"next_requests": valid_reqs, "next_tools": valid_tools}
                    )
                sanitized_assessments.append(ev_a)
            if sanitized_assessments != assessment.assessments:
                assessment = assessment.model_copy(update={"assessments": sanitized_assessments})
            assessment.validate_context(
                {h.id for h in hs},
                unflagged_ids,
                flagged_ids,
                max_hypotheses=None,
            )
        except TokenBudgetError as exc:
            usage.stop_reason = str(exc)
            limitations.append(usage.stop_reason)
            break
        except (ModelTimeoutError, TimeoutError):
            usage.stop_reason = "Model timeout"
            limitations.append(f"Model timed out during round {round_idx} assessment.")
            break
        except ValueError as exc:
            usage.stop_reason = "Assessment rejected"
            msg = f"Rejected round {round_idx} assessment: {exc}"
            limitations.append(msg)
            gaps.append(msg)
            log("error", msg, detail={"round": round_idx, "rejected_reason": str(exc)})
            break
        except Exception as exc:
            usage.stop_reason = f"Assessment error ({type(exc).__name__})"
            msg = f"Round {round_idx} assessment failed ({type(exc).__name__})."
            limitations.append(msg)
            log("error", msg, detail={"round": round_idx, "error": type(exc).__name__})
            break

        # Open new competing hypotheses within active budget.
        for new_h in assessment.new_hypotheses:
            active_count = sum(1 for h in hs if h.status != "abandoned")
            if active_count >= limits.hypotheses:
                limitations.append(
                    f"Skipped new hypothesis {new_h.id}: hypothesis budget reached."
                )
                break
            hs.append(
                Hypothesis(
                    id=new_h.id,
                    domain=new_h.domain,
                    description=new_h.description,
                    mechanism=new_h.mechanism,
                    rationale=new_h.rationale,
                    evidence_needed=list(new_h.evidence_needed),
                    origin="model",
                    status="unresolved",
                    confidence=0.0,
                )
            )

        by_hyp = {h.id: h for h in hs}
        by_ev = {e.id: e for e in registry.store.values() if not e.flagged}
        round_cited: list[str] = []
        round_revisions: list[str] = []
        next_reqs: list[tuple[str, Any, str]] = []
        for ev_a in assessment.assessments:
            h = by_hyp[ev_a.hypothesis_id]
            history = list(h.revision_history)
            if h.status != ev_a.status:
                note = f"Round {round_idx}: status {h.status} -> {ev_a.status}"
                history.append(note)
                round_revisions.append(f"{h.id}: {note}")
            new_desc = h.description
            if ev_a.revised_description and ev_a.revised_description != h.description:
                new_desc = ev_a.revised_description
                note = f"Round {round_idx}: revised description"
                history.append(note)
                round_revisions.append(f"{h.id}: {note}")
            new_mech = h.mechanism
            if ev_a.revised_mechanism and ev_a.revised_mechanism != h.mechanism:
                new_mech = ev_a.revised_mechanism
                note = f"Round {round_idx}: revised mechanism"
                history.append(note)
                round_revisions.append(f"{h.id}: {note}")
            sup = unique(ev_a.supporting)
            con = unique(ev_a.contradicting)
            round_cited.extend(sup + con)
            updated_h = h.model_copy(
                update={
                    "description": new_desc,
                    "mechanism": new_mech,
                    "status": ev_a.status,
                    "supporting_evidence": sup,
                    "contradicting_evidence": con,
                    "evidence_needed": list(ev_a.unresolved),
                    "reasoning_summary": ev_a.reasoning or h.reasoning_summary,
                    "revision_history": history,
                    "confidence": _heuristic_hypothesis_confidence(
                        ev_a.status, sup, con, by_ev
                    ),
                }
            )
            by_hyp[h.id] = updated_h
            for req in ev_a.next_requests:
                next_reqs.append(
                    (req.tool, req.query, req.purpose or f"Follow-up for {h.id}")
                )
            covered_tools = {req.tool for req in ev_a.next_requests}
            for tool_name in ev_a.next_tools:
                if tool_name not in covered_tools:
                    next_reqs.append(
                        (
                            tool_name,
                            Query(limit=min(100, 40 * run), near=incident.timestamp),
                            f"Follow-up for {h.id}",
                        )
                    )

        hs = [by_hyp[h.id] for h in hs]
        gaps.extend(assessment.gaps)
        log(
            "investigate",
            f"Round {round_idx} assessment · {len(assessment.assessments)} hypothesis update(s)",
            hypotheses=[h.model_copy(deep=True) for h in hs],
            evidence_refs=unique(round_cited),
            detail={
                "round": round_idx,
                "assessments": [
                    {
                        "hypothesis_id": a.hypothesis_id,
                        "status": a.status,
                        "supporting": a.supporting,
                        "contradicting": a.contradicting,
                    }
                    for a in assessment.assessments
                ],
                "gaps": list(assessment.gaps),
                "revisions": round_revisions,
                "next_tools": [t for t, _, _ in next_reqs],
                "continue_investigation": assessment.continue_investigation,
            },
        )

        # Reject unregistered follow-up tools immediately while preserving valid ones.
        filtered_reqs: list[tuple[str, Any, str]] = []
        for tool_name, tool_query, purpose in next_reqs:
            if tool_name not in TOOLS:
                limitations.append(f"Rejected unregistered tool request: {tool_name}")
                log(
                    "investigate",
                    f"Rejected unregistered tool · {tool_name}",
                    detail={"rejected_tool": tool_name, "reason": "unregistered_tool"},
                )
                continue
            try:
                q_obj = (
                    tool_query
                    if isinstance(tool_query, Query)
                    else Query.model_validate(tool_query or {})
                )
            except Exception:
                limitations.append(f"Rejected invalid query for {tool_name}")
                continue
            if (
                TOOLS[tool_name] in available
                and _request_key(tool_name, q_obj) not in executed
            ):
                filtered_reqs.append((tool_name, q_obj, purpose))

        if not assessment.continue_investigation:
            usage.stop_reason = assessment.stop_reason or "Model concluded investigation"
            break
        if not filtered_reqs:
            usage.stop_reason = (
                assessment.stop_reason or "No additional valid tool requests"
            )
            break
        stop = budget_exhausted()
        if stop:
            usage.stop_reason = stop
            limitations.append(stop)
            break
        pending_requests = filtered_reqs

    if not usage.stop_reason:
        usage.stop_reason = "Round budget reached"
        limitations.append(usage.stop_reason)

    # Step 4: Final model diagnosis synthesis.
    unflagged_ids = {e.id for e in registry.store.values() if not e.flagged}
    flagged_ids = {e.id for e in registry.store.values() if e.flagged}
    by_id = {e.id: e for e in registry.store.values() if not e.flagged}

    if usage.stop_reason in {
        "Token budget reached",
        "Model call budget reached",
        "Duration budget reached",
        "Model timeout",
        "Assessment rejected",
    }:
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            f"Inconclusive. {usage.stop_reason}.",
        )

    final_ev, final_flagged = _evidence_for_model(
        list(registry.store.values()), limits.evidence_bytes
    )
    diag_context = {
        "incident": {
            "id": incident.id,
            "name": incident.name,
            "signal": incident.signal,
            "component": incident.component,
            "timestamp": incident.timestamp,
        },
        "hypotheses": [_hypothesis_summary(h) for h in hs],
        "evidence": final_ev,
        "excluded_flagged_count": final_flagged,
        "gaps": unique(gaps),
        "limitations": unique(limitations),
        "stop_reason": usage.stop_reason,
    }
    try:
        model_diag = call_model(agent_provider.synthesize_diagnosis, diag_context)
        if not isinstance(model_diag, ModelDiagnosis):
            model_diag = ModelDiagnosis.model_validate(model_diag)
        model_diag.validate_context(unflagged_ids, flagged_ids)
    except TokenBudgetError as exc:
        usage.stop_reason = str(exc)
        limitations.append(usage.stop_reason)
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            f"Inconclusive. {usage.stop_reason} before final diagnosis.",
        )
    except (ModelTimeoutError, TimeoutError):
        usage.stop_reason = "Model timeout"
        limitations.append("Model timed out during final diagnosis synthesis.")
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            "Inconclusive. Model timed out during final diagnosis synthesis.",
        )
    except ValueError as exc:
        msg = f"Model diagnosis rejected: {exc}"
        limitations.append(msg)
        gaps.append(msg)
        log("error", msg, detail={"rejected_reason": str(exc)})
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            "Inconclusive. Model diagnosis failed grounding validation.",
        )
    except Exception as exc:
        msg = f"Model diagnosis error ({type(exc).__name__})."
        limitations.append(msg)
        log("error", msg, detail={"error": type(exc).__name__})
        return _build_safe_inconclusive_package(
            incident,
            registry,
            audit,
            usage,
            hs,
            gaps,
            limitations,
            log,
            start,
            "Inconclusive. Model diagnosis unavailable.",
        )

    # Step 5: Deterministic safety & corroboration floors (never overwrite model reasoning).
    sup_ev = [by_id[eid] for eid in unique(model_diag.supporting) if eid in by_id]
    con_ev = [by_id[eid] for eid in unique(model_diag.contradicting) if eid in by_id]
    distinct_sup_paths = {e.path for e in sup_ev}
    outcome = model_diag.status
    downgraded_from = None
    all_limitations = unique([*limitations, *model_diag.limitations])

    if outcome in {"strongly_supported", "probable"}:
        if len(distinct_sup_paths) < 2:
            downgraded_from = outcome
            outcome = "inconclusive"
            all_limitations.append(
                "Downgraded to inconclusive: fewer than 2 distinct unflagged evidence sources."
            )
        elif outcome == "strongly_supported" and con_ev and len(con_ev) >= len(sup_ev):
            downgraded_from = outcome
            outcome = "inconclusive"
            all_limitations.append(
                "Downgraded to inconclusive: contradicting evidence equals or outweighs supporting evidence."
            )
        elif outcome == "strongly_supported" and con_ev:
            downgraded_from = outcome
            outcome = "probable"
            all_limitations.append(
                "Downgraded from strongly_supported to probable due to contradicting evidence."
            )
    elif outcome == "false_alarm" and len(distinct_sup_paths) < 2:
        downgraded_from = outcome
        outcome = "inconclusive"
        all_limitations.append(
            "Downgraded to inconclusive: false_alarm requires at least 2 distinct healthy sources."
        )

    if outcome == "strongly_supported":
        confidence = min(0.92, round(0.70 + 0.05 * min(4, len(distinct_sup_paths)), 2))
        diag_status = "likely"
        det_status = "real_incident"
    elif outcome == "probable":
        confidence = min(
            0.78,
            round(
                0.55
                + 0.05 * min(4, len(distinct_sup_paths))
                - 0.05 * min(2, len(con_ev)),
                2,
            ),
        )
        diag_status = "likely"
        det_status = "real_incident"
    elif outcome == "false_alarm":
        confidence = min(0.85, round(0.60 + 0.05 * min(4, len(distinct_sup_paths)), 2))
        diag_status = "false_alarm"
        det_status = "false_alarm"
    else:
        confidence = min(0.45, round(0.15 + 0.08 * min(3, len(distinct_sup_paths)), 2))
        diag_status = "inconclusive"
        det_status = "inconclusive"

    safe_rows = sorted(by_id.values(), key=chronology)
    affected = unique(model_diag.affected_components) or (
        [incident.component] if incident.component else []
    )
    focus = affected[0] if affected else (incident.component or "unknown")
    deps = graph(safe_rows, focus)
    diag_refs = unique([e.id for e in sup_ev])
    chain_ev = sorted(sup_ev + con_ev, key=chronology)[:15]
    causal_claims = [claim(e) for e in chain_ev]
    causal_seq = list(model_diag.causal_sequence) or [
        excerpt(e) for e in chain_ev
    ]
    sev_det = (
        "unknown"
        if outcome == "inconclusive"
        else "low"
        if model_diag.severity == "none"
        else model_diag.severity
    )
    det = Detection(
        incident_status=det_status,
        failure_domain=model_diag.domain or "unknown",
        severity=sev_det,
        first_affected_component=focus if det_status != "false_alarm" else "none",
        business_impact="Assessed by model-driven investigation",
        affected_components=affected,
        related_alerts=[e.id for e in safe_rows if e.kind == "signal"],
        detection_rationale=[
            model_diag.confidence_rationale
            or f"{len(distinct_sup_paths)} distinct supporting source path(s), {len(con_ev)} contradicting record(s).",
            f"Outcome: {outcome}"
            + (f" (downgraded from {downgraded_from})" if downgraded_from else ""),
        ],
        evidence_refs=unique([e.id for e in sup_ev + con_ev]),
        confidence=confidence,
    )
    missing_all = unique([*gaps, *model_diag.missing])
    diag = Diagnosis(
        status=diag_status,
        outcome=outcome,
        severity=model_diag.severity if outcome != "inconclusive" else None,
        domain=model_diag.domain or "unknown",
        symptom=incident.signal,
        root_cause=model_diag.root_cause.strip()
        or "Inconclusive. Available evidence does not isolate a cause.",
        evidence_refs=diag_refs,
        affected_component=det.first_affected_component,
        affected_components=affected,
        causal_chain=causal_claims,
        causal_sequence=causal_seq,
        confidence=confidence,
        confidence_basis="heuristic",
        missing_evidence=missing_all,
        alternative_explanations=list(model_diag.alternative_explanations),
        limitations=all_limitations,
    )
    proposed = model_diag.recommendation
    rec = Recommendation(
        action=(
            proposed.action
            if proposed
            else (
                "Review corrective change"
                if diag_status == "likely"
                else "Verify alert conditions"
                if diag_status == "false_alarm"
                else "Collect more evidence"
            )
        ),
        target=Target(
            component=(proposed.target_component if proposed else focus) or focus,
            file=proposed.target_file if proposed else None,
        ),
        proposed_change=(
            proposed.proposed_change
            if proposed and proposed.proposed_change
            else "Collect additional observations before considering changes."
        ),
        reason=(proposed.reason if proposed and proposed.reason else diag.root_cause),
        status="proposed_not_applied",
        risk=(
            proposed.risk
            if proposed and proposed.risk
            else "Unverified change may impact downstream services."
        ),
        impact=unique(affected + deps.downstream),
        validation_plan=(
            list(proposed.validation_plan)
            if proposed and proposed.validation_plan
            else ["Verify against retrieved evidence in an isolated environment."]
        ),
        rollback_plan=(
            proposed.rollback_plan
            if proposed and proposed.rollback_plan
            else "No system change proposed."
        ),
        evidence_refs=diag_refs,
    )
    log(
        "diagnose",
        f"{det.incident_status} · {outcome} · {confidence:.0%}",
        evidence_refs=unique([e.id for e in sup_ev + con_ev]),
        detail={
            "outcome": outcome,
            "downgraded_from": downgraded_from,
            "supporting": [e.id for e in sup_ev],
            "contradicting": [e.id for e in con_ev],
            "domain": diag.domain,
            "severity": diag.severity,
        },
    )
    for lim in all_limitations:
        log("diagnose", lim)
    log("recommend", rec.action + " · proposed only", evidence_refs=rec.evidence_refs)
    inv = Investigation(
        hypotheses=hs,
        timeline=[claim(e) for e in safe_rows if e.timestamp],
        dependencies=deps,
        evidence=list(registry.store.values()),
    )
    package = Package(
        incident=incident,
        detection=det,
        diagnosis=diag,
        investigation=inv,
        recommendation=rec,
        approval=Approval(),
        audit=audit,
        usage=usage,
    )
    validate_grounding_model(package, registry.store, incident.component)
    log("approval", "Awaiting human review · no changes applied")
    usage.duration_ms = round((monotonic() - start) * 1000)
    return package


def investigate(
    incident,
    records,
    run=1,
    publish=lambda e: None,
    limits=LIMITS,
    provider=None,
    agent_provider=None,
    provider_name=None,
    model_name=None,
):
    """Run either the offline deterministic pipeline or the multi-round model-driven loop."""
    active_provider = provider_name or PROVIDER
    active_model = model_name or MODEL
    if agent_provider is not None:
        return _investigate_multi_round(
            incident,
            records,
            run,
            publish,
            limits,
            agent_provider,
            active_provider,
            active_model,
            allow_initial_fallback=False,
        )
    if provider is not None:
        return _investigate_deterministic(
            incident,
            records,
            run,
            publish,
            limits,
            provider,
            active_provider,
            active_model,
        )
    if active_provider == "openai":
        return _investigate_multi_round(
            incident,
            records,
            run,
            publish,
            limits,
            Compatible(),
            active_provider,
            active_model,
            allow_initial_fallback=True,
        )
    return _investigate_deterministic(
        incident,
        records,
        run,
        publish,
        limits,
        None,
        active_provider,
        active_model,
    )
