from time import monotonic
from concurrent.futures import ThreadPoolExecutor
from .config import LIMITS, PROVIDER, MODEL, PROMPT_VERSION
from .planner import BOOKS, Mock, Compatible, VERSION
from .schemas import (
    Audit,
    Usage,
    Event,
    Query,
    Hypothesis,
    Investigation,
    Package,
    Approval,
)
from .tools import Bundle, Registry, TOOLS, now
from .analysis import (
    features,
    scope,
    claim,
    summarize,
    evaluate,
    validate_grounding,
    unique,
)

pool = ThreadPoolExecutor(max_workers=3)


def investigate(
    incident, records, run=1, publish=lambda e: None, limits=LIMITS, provider=None
):
    start = monotonic()
    deadline = start + limits.seconds
    usage = Usage(
        provider=PROVIDER,
        model=MODEL,
        prompt_version=PROMPT_VERSION,
        limits=limits,
        playbook_version=VERSION,
    )
    audit = Audit(incident_id=incident.id, run=run, trace=[])
    registry = Registry(Bundle(records), run)
    available = registry.connector.available()
    remaining = set(available)
    gaps = []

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
        f"Signal received · {len(available)} source types · {PROVIDER} / {MODEL}",
    )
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
    if (PROVIDER == "openai" or provider) and not exhausted():
        try:
            remaining_time = max(0.001, deadline - monotonic())
            job = pool.submit(
                (provider or Compatible()).plan, info, sources, usage, remaining_time
            )
            plan = job.result(timeout=remaining_time)
            log("detect", "Validated model plan · " + ", ".join(plan.domains))
        except Exception as e:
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
                id=f"H-{len(hs) + 1:02}", domain=d, description=BOOKS[d].description
            )
        )
        log(
            "investigate",
            f"Opened {hs[-1].id} · {hs[-1].description}",
            hypotheses=list(hs),
        )
    for i in range(limits.rounds):
        usage.rounds = i + 1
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
