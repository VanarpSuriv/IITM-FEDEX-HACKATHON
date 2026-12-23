import json
import math
import re
from datetime import datetime, timedelta

from .planner import BOOKS
from .schemas import (
    Claim,
    Dependencies,
    Detection,
    Diagnosis,
    Hypothesis,
    Recommendation,
    Target,
)
from .tools import TOOLS

FAIL = r"\b(fail(?:ed|ing|ure|ures)?|fatal|error|critical|blocked|breached|stale|missed|outage|degraded|stopped|denied|refused|unauthorized|forbidden|unavailable|timeout|expired|exception|invalid|throttled|crashed|panic|429|50[0234]|403|401|broken|violation|aborted|rejected)\b"
OK = r"\b(ok|(?<!\b0\s)(?<!\bno\s)(?<!\bzero\s)healthy|normal|success|succeeded|passed|completed|within threshold|operational|no errors)\b"
OBS = {"logs", "metrics", "runs", "samples"}
CONTEXT = {"changes", "git", "configuration", "schema"}


def has(pattern, e):
    content = e.content
    if e.component:
        content = re.sub(r"(?<!\w)" + re.escape(e.component) + r"(?!\w)", " ", content)
    if e.kind == "schema":
        content += " " + schema_delta(e)
    return bool(re.search(pattern, content.replace("_", " "), re.IGNORECASE))


def schema_delta(e):
    """Only compare pairs on the same source record. Keep original evidence intact."""
    if not e.content.startswith("{"):
        return ""
    try:
        obj = json.loads(e.content)
    except ValueError:
        return ""
    for left, right in (("before", "after"), ("expected", "actual"), ("old", "new")):
        a, b = obj.get(left), obj.get(right)
        if not isinstance(a, dict) or not isinstance(b, dict):
            continue
        removed = sorted(a.keys() - b.keys())
        added = sorted(b.keys() - a.keys())
        changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
        parts = []
        if removed:
            parts.append("Schema fields removed · " + ", ".join(removed))
        if added:
            parts.append("Schema fields added · " + ", ".join(added))
        if changed:
            parts.append("Schema field definitions changed · " + ", ".join(changed))
        if parts:
            return ". ".join(parts)[:260]
        if a == b:
            return "Schema unchanged"
    return ""


def excerpt(e):
    if e.kind == "schema" and (delta := schema_delta(e)):
        return delta
    if e.content.startswith("{"):
        try:
            obj = json.loads(e.content)
            for k in (
                "change",
                "message",
                "description",
                "reason",
                "observation",
                "status",
            ):
                if obj.get(k):
                    return str(obj[k])[:260]
        except (ValueError, AttributeError):
            pass
    return e.content[:260]


def threshold_breach(e):
    if e.kind != "metrics" or not e.content.startswith("{"):
        return None
    try:
        row = json.loads(e.content)
        value = float(row["value"])
        bound = float(row["threshold"])
        if not math.isfinite(value) or not math.isfinite(bound):
            return None
        return {
            ">": value > bound,
            ">=": value >= bound,
            "<": value < bound,
            "<=": value <= bound,
        }.get(row["operator"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def failed(e):
    breach = threshold_breach(e)
    if breach is not None:
        return breach
    target = e
    if e.kind == "metrics" and e.content.startswith("{"):
        # Exclude metric identifier field names (e.g. metric="http_503_pct") so baseline value=0 rows don't look failed.
        try:
            obj = json.loads(e.content)
            if isinstance(obj, dict) and "metric" in obj:
                scrubbed = {k: v for k, v in obj.items() if k != "metric"}
                target = e.model_copy(
                    update={"content": json.dumps(scrubbed, ensure_ascii=True)}
                )
        except ValueError:
            pass
    return has(FAIL, target) and not has(
        r'\b(no|zero) (failures?|errors?)\b|"(?:error|failed)"\s*:\s*(null|false|""|0)\s*[,}]',
        target,
    )


def healthy(e):
    return (threshold_breach(e) is False or has(OK, e)) and not failed(e)


def ids(rows):
    return [e.id for e in rows]


def unique(items):
    return list(dict.fromkeys(items))


def chronology(e):
    return (e.timestamp or "9999", e.id)


def distinct(rows):
    return min(len({r.path for r in rows}), len({r.content for r in rows}))


def graph(rows, focus):
    edges = []
    for r in rows:
        if r.kind != "dependencies":
            continue
        if r.component:
            edges.extend((x, r.component, r) for x in r.upstream)
            edges.extend((r.component, x, r) for x in r.downstream)
        else:
            edges.extend((a, b, r) for a in r.upstream for b in r.downstream)
    refs = []

    def visit(reverse):
        seen = {focus}
        queue = [focus]
        for node in queue:
            for a, b, e in edges:
                if reverse:
                    a, b = b, a
                if a == node and b not in seen:
                    queue.append(b)
                    seen.add(b)
                    refs.append(e.id)
                if len(seen) >= 100:
                    return queue[1:]
        return queue[1:]

    return Dependencies(
        upstream=visit(True), downstream=visit(False), evidence_refs=unique(refs)
    )


def scope(evidence, component):
    rows = sorted([e for e in evidence if not e.flagged], key=chronology)
    anchor = next(
        (
            datetime.fromisoformat(e.timestamp)
            for e in rows
            if e.kind == "signal" and e.timestamp
        ),
        None,
    )
    if anchor:
        rows = [
            e
            for e in rows
            if not e.timestamp
            or e.kind not in OBS | CONTEXT
            or anchor - timedelta(hours=24)
            <= datetime.fromisoformat(e.timestamp)
            <= anchor + timedelta(hours=1)
        ]
    deps = graph(rows, component)
    related = {component, *deps.upstream, *deps.downstream}
    return [
        e for e in rows if not component or not e.component or e.component in related
    ]


def features(rows):
    result = {}
    for d, b in BOOKS.items():
        hits = [
            e
            for e in rows
            if e.kind not in {"dependencies", "history"} and has(b.match, e)
        ]
        strong = [e for e in hits if has(b.mechanism, e) and not healthy(e)]
        result[d] = {
            "score": len(hits) + 4 * len(strong) + sum(failed(e) for e in hits),
            "matches": len(hits),
            "mechanisms": len(strong),
        }
    return result


def evaluate(h, rows):
    b = BOOKS[h.domain]
    bad = [e for e in rows if e.kind in OBS and failed(e)]
    first = bad[0] if bad else None
    focus = next((e.component for e in bad if e.component), "")
    direct = [
        e
        for e in rows
        if e.kind in OBS | CONTEXT
        and (not focus or not e.component or focus == e.component)
    ]
    neg = [
        e
        for e in direct
        if not failed(e)
        and (
            has(b.counter, e)
            or (
                healthy(e)
                and has(b.match, e)
                and (
                    not first
                    or not first.timestamp
                    or not e.timestamp
                    or e.timestamp >= first.timestamp
                )
            )
        )
    ]
    pos = [
        e
        for e in direct
        if e not in neg
        and not healthy(e)
        and has(b.match, e)
        and (failed(e) or has(b.mechanism, e))
        and not (
            e.kind in CONTEXT
            and first
            and first.timestamp
            and e.timestamp
            and e.timestamp > first.timestamp
        )
    ]
    specific = [e for e in pos if has(b.mechanism, e)]
    observed = [e for e in pos if e in bad]
    corroborated = bool(
        observed
        and specific
        and distinct(pos) >= 2
        and len({e.kind for e in pos}) >= 2
        and len({e.component for e in pos if e.component}) <= 1
    )
    n = distinct(pos)
    score = min(
        0.96,
        0.18 * min(3, n)
        + 0.18 * bool(observed)
        + 0.22 * bool(specific)
        + 0.1 * corroborated,
    ) - min(0.45, 0.15 * distinct(neg))
    confidence = round(max(0, min(score, 1 if corroborated else 0.45)), 2)
    status = (
        "supported"
        if corroborated and confidence >= 0.6
        else (
            "contradicted"
            if neg and (not specific or len(neg) >= len(pos))
            else "unresolved"
        )
    )
    return Hypothesis(
        id=h.id,
        domain=h.domain,
        description=h.description,
        status=status,
        supporting_evidence=ids(specific + [e for e in pos if e not in specific]),
        contradicting_evidence=ids(neg),
        reasoning_summary=f"{n} distinct supporting sources, {len(specific)} mechanism matches, {len(observed)} observed failures, {distinct(neg)} contrary sources.",
        confidence=confidence,
        origin="playbook",
    )


def claim(e):
    text = excerpt(e)
    if e.component and e.component not in text:
        text = e.component + " · " + text
    return Claim(description=text, timestamp=e.timestamp, evidence_refs=[e.id])


def summarize(incident, rows, hs, gaps):
    bad = [e for e in rows if e.kind in OBS and failed(e)]
    good = [e for e in rows if e.kind in OBS and healthy(e)]
    real = (distinct(bad) >= 2 and len({e.kind for e in bad}) >= 2) or bool(
        bad and any(h.status == "supported" for h in hs)
    )
    false = not bad and distinct(good) >= 2 and len({e.kind for e in good}) >= 2
    status = "real_incident" if real else "false_alarm" if false else "inconclusive"
    first = next(
        (e.component for e in bad if e.component), incident.component or "unknown"
    )
    deps = graph(rows, first)
    spread = unique([e.component for e in bad if e.component])
    sla = [e for e in bad if has("sla|breach|deadline|freshness", e)]
    impact = [
        e
        for e in bad
        if has("customer|business|order|shipment|billing|payment|production|revenue", e)
    ]
    severe = any(
        has("data loss|global outage|all customers|total outage", e) for e in bad
    )
    severity = (
        (
            "critical"
            if severe or (len(spread) >= 4 and sla and impact)
            else "high"
            if sla or impact or len(spread) > 1
            else "medium"
        )
        if real
        else "low"
        if false
        else "unknown"
    )
    ranked = sorted(hs, key=lambda h: -h.confidence)
    top = ranked[0]
    tie = (
        len(ranked) > 1
        and ranked[1].status == "supported"
        and top.confidence - ranked[1].confidence < 0.08
    )
    likely = real and top.status == "supported" and not tie
    domain = "mixed" if tie else top.domain if top.confidence >= 0.35 else "unknown"
    basis = f"{distinct(bad)} failure sources, {distinct(good)} healthy sources. {len(spread)} observed components, {len(sla)} SLA or freshness signals, {len(impact)} business signals."
    detection = Detection(
        incident_status=status,
        failure_domain=domain,
        severity=severity,
        first_affected_component=first if not false else "none",
        affected_components=spread,
        related_alerts=ids(
            [e for e in rows if e.kind == "signal" or "alert" in e.path]
        ),
        detection_rationale=[
            basis,
            "Critical impact marker detected."
            if severe
            else f"{len(deps.downstream)} downstream dependencies mapped. Spread requires observed failure.",
        ],
        evidence_refs=ids(bad + good),
        confidence=round(min(0.96, 0.65 + 0.1 * distinct(bad if real else good)), 2)
        if real or false
        else 0.3,
        business_impact=(impact or sla)[0].content
        if impact or sla
        else "No verified business impact",
    )
    supporting = [e for e in rows if e.id in top.supporting_evidence] if likely else []
    specific = [e for e in supporting if has(BOOKS[top.domain].mechanism, e)]
    if not likely and not false:
        gaps.append(
            "Need independent evidence of a failure mechanism on the affected component."
        )
    if tie:
        gaps.append(
            "Competing explanations have similar support. Compare change times and component-level metrics."
        )
    if not bad and not good:
        gaps.append("No execution status or health telemetry.")
    if not deps.evidence_refs:
        gaps.append("No dependency edges for the affected component.")
    if any(not e.timestamp for e in bad):
        gaps.append("Some failures lack timestamps. Ordering is provisional.")
    chain = (
        sorted(supporting + [e for e in bad if e not in supporting], key=chronology)
        if likely
        else good
        if false
        else bad
    )
    if likely:
        cause = f"{top.description}. {excerpt(specific[0])}"
    elif false:
        cause = "Independent health checks show no corroborating failure."
    else:
        cause = "Inconclusive. Available evidence does not isolate a cause."
    refs = ids(supporting if likely else chain)
    missing_ev = unique(gaps)
    outcome = (
        "strongly_supported"
        if likely and top.confidence >= 0.8
        else "probable"
        if likely
        else "false_alarm"
        if false
        else "inconclusive"
    )
    causal_claims = [claim(e) for e in chain[:15]]
    diag_severity = None if severity == "unknown" else severity
    diag = Diagnosis(
        status="likely" if likely else "false_alarm" if false else "inconclusive",
        symptom=incident.signal,
        root_cause=cause,
        evidence_refs=refs,
        affected_component=detection.first_affected_component,
        causal_chain=causal_claims,
        confidence=top.confidence
        if likely
        else detection.confidence
        if false
        else min(0.45, top.confidence),
        confidence_basis=(
            "heuristic · "
            + (
                top.reasoning_summary
                if likely
                else basis
                if false
                else "No unique corroborated mechanism. Confidence capped at 45%."
            )
        ),
        missing_evidence=missing_ev,
        alternative_explanations=[
            h.description for h in ranked if not likely or h != top
        ],
        outcome=outcome,
        severity=diag_severity,
        domain=domain,
        affected_components=list(spread),
        causal_sequence=[c.description for c in causal_claims],
        limitations=list(missing_ev),
    )
    book = BOOKS[top.domain if likely else "unknown"]
    target = next(
        (e.path for e in supporting if e.kind in {"configuration", "schema"}),
        None,
    )
    recommendation = Recommendation(
        action="Review corrective change"
        if likely
        else "Verify alert conditions"
        if false
        else "Collect more evidence",
        target=Target(component=detection.first_affected_component, file=target),
        proposed_change=book.change
        if not false
        else "Compare the alert threshold with current health checks before changing anything.",
        reason=cause,
        risk=book.risk,
        impact=unique(spread + deps.downstream),
        validation_plan=[
            "Reproduce the signal in an isolated environment.",
            "Compare against the last healthy observation.",
            "Check downstream outputs and SLA compliance with the service owner.",
        ],
        rollback_plan="If a human later makes a change, restore the last verified revision and reconcile affected outputs."
        if likely
        else "No system change proposed.",
        evidence_refs=refs,
    )
    return detection, deps, diag, recommendation


def validate_grounding(package, store, component):
    evidence = package.investigation.evidence
    if list(store.values()) != evidence or any(
        TOOLS[e.tool] != e.kind for e in evidence
    ):
        raise ValueError("Evidence does not match retrieval")
    rows = scope(evidence, component)
    hs = [evaluate(h, rows) for h in package.investigation.hypotheses]
    if hs != package.investigation.hypotheses or any(
        h.description != BOOKS[h.domain].description for h in hs
    ):
        raise ValueError("Unsupported hypothesis")
    det, deps, diag, rec = summarize(
        package.incident, rows, hs, list(package.diagnosis.missing_evidence)
    )
    if (det, deps, diag, rec) != (
        package.detection,
        package.investigation.dependencies,
        package.diagnosis,
        package.recommendation,
    ):
        raise ValueError("Unsupported finding")
    if package.investigation.timeline != [claim(e) for e in rows if e.timestamp]:
        raise ValueError("Unsupported timeline")


def validate_grounding_model(package, store, component=None):
    """Validate provenance, prompt-injection exclusion, and corroboration floors for model-driven runs."""
    evidence = package.investigation.evidence
    if list(store.values()) != evidence:
        raise ValueError("Evidence does not match retrieval")
    if any(e.tool not in TOOLS or TOOLS[e.tool] != e.kind for e in evidence):
        raise ValueError("Evidence tool does not match source kind")
    by_id = {e.id: e for e in evidence}
    if len(by_id) != len(evidence):
        raise ValueError("Duplicate evidence ID")
    flagged = {e.id for e in evidence if e.flagged}

    cited = (
        list(package.detection.related_alerts)
        + list(package.detection.evidence_refs)
        + list(package.diagnosis.evidence_refs)
        + list(package.recommendation.evidence_refs)
        + list(package.investigation.dependencies.evidence_refs)
    )
    for item in [*package.investigation.timeline, *package.diagnosis.causal_chain]:
        cited.extend(item.evidence_refs)
    all_hypotheses = list(package.investigation.hypotheses) + [
        h for event in package.audit.trace for h in (event.hypotheses or [])
    ]
    for h in all_hypotheses:
        if set(h.supporting_evidence) & set(h.contradicting_evidence):
            raise ValueError("Evidence cannot support and contradict the same hypothesis")
        cited.extend(h.supporting_evidence)
        cited.extend(h.contradicting_evidence)

    cited_set = set(cited)
    if cited_set - by_id.keys():
        raise ValueError("Fabricated evidence citation")
    if cited_set & flagged:
        raise ValueError("Flagged prompt-injection evidence cited")

    for event in package.audit.trace:
        if event.tool is not None and event.tool not in TOOLS:
            raise ValueError("Unregistered tool in audit trace")
        if set(event.evidence_refs) - by_id.keys():
            raise ValueError("Unknown evidence citation in audit trace")

    if package.usage.tool_calls != sum(1 for e in package.audit.trace if e.tool is not None):
        raise ValueError("Tool call count mismatch")

    for item in package.investigation.timeline:
        if not item.timestamp:
            raise ValueError("Timeline claim missing timestamp")
        for ref in item.evidence_refs:
            if by_id[ref].timestamp != item.timestamp:
                raise ValueError("Timeline timestamp mismatch")

    diag = package.diagnosis
    if diag.outcome in {"strongly_supported", "probable"} or diag.status == "likely":
        if not diag.root_cause.strip():
            raise ValueError("Diagnosis requires non-empty root_cause")
        sup_paths = {by_id[ref].path for ref in diag.evidence_refs if ref not in flagged}
        if len(sup_paths) < 2:
            raise ValueError("Uncorroborated diagnosis")
    if diag.outcome == "false_alarm" or diag.status == "false_alarm":
        ref_paths = {by_id[ref].path for ref in diag.evidence_refs if ref not in flagged}
        if len(ref_paths) < 2:
            raise ValueError("Uncorroborated false alarm")

    if package.approval.changes_applied is not False:
        raise ValueError("Changes must never be applied")
    if package.recommendation.status != "proposed_not_applied":
        raise ValueError("Recommendation must remain proposed_not_applied")
