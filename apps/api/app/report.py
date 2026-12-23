import re


def escape(s):
    return re.sub(r"([\\\\`*_{}\[\]()<>#+!|])", r"\\\1", str(s)).replace("\n", " ")


def report(p):
    d = p.detection
    r = p.diagnosis
    a = p.recommendation
    u = p.usage
    sections = [
        ("Incident details", p.incident),
        ("Detection", d),
        ("Diagnosis and causal chain", r),
        ("Timeline", p.investigation.timeline),
        ("Hypotheses", p.investigation.hypotheses),
        ("Dependency graph", p.investigation.dependencies),
        ("Evidence", p.investigation.evidence),
        ("Remediation, validation and rollback", a),
        ("Approval", p.approval),
        ("Audit trace", p.audit),
        ("Usage", u),
    ]
    sev_label = (r.severity or d.severity or "unknown").upper()
    domain_label = r.domain or d.failure_domain
    lines = [
        f"# {escape(p.incident.name)}",
        (
            f"**{escape(sev_label)}** · {escape(r.outcome)} · {escape(domain_label)} · "
            f"{escape(d.incident_status)} · {escape(d.first_affected_component)}"
        ),
        f"**Symptom** {escape(r.symptom)}",
        (
            f"**Root cause ({r.confidence:.0%}, confidence_basis: {escape(r.confidence_basis)})** "
            f"{escape(r.root_cause)} {' '.join(r.evidence_refs)}"
        ),
        (
            f"**Execution** mode: {escape(u.mode)} · rounds: {u.rounds_completed} · "
            f"tool calls: {u.tool_calls} · model calls: {u.model_calls} · "
            f"stop reason: {escape(u.stop_reason or '—')}"
        ),
        f"**Next step** {escape(a.proposed_change)}",
        f"**{escape(p.approval.status)} · PROPOSED — NOT APPLIED**",
    ]
    if r.affected_components:
        lines.append(
            "**Affected components** "
            + ", ".join(escape(c) for c in r.affected_components)
        )
    if r.causal_sequence:
        lines.append(
            "**Causal sequence**\n"
            + "\n".join(f"- {escape(step)}" for step in r.causal_sequence)
        )
    if r.alternative_explanations:
        lines.append(
            "**Alternative explanations**\n"
            + "\n".join(f"- {escape(alt)}" for alt in r.alternative_explanations)
        )
    if r.limitations:
        lines.append(
            "**Limitations**\n"
            + "\n".join(f"- {escape(lim)}" for lim in r.limitations)
        )

    def render(obj, level=0):
        if isinstance(obj, dict):
            for key, val in obj.items():
                label = key.replace("_", " ").capitalize()
                if isinstance(val, (list, dict)) and val:
                    yield "  " * level + f"- **{label}**"
                    yield from render(val, level + 1)
                else:
                    yield (
                        "  " * level
                        + f"- {label} · {escape(val) if val is not None and val != [] else '—'}"
                    )
        elif isinstance(obj, list):
            for i, item in enumerate(obj, 1):
                if isinstance(item, dict):
                    yield "  " * level + f"- **{i}**"
                    yield from render(item, level + 1)
                else:
                    yield "  " * level + "- " + escape(item)

    for title, obj in sections:
        value = (
            [x.model_dump() for x in obj] if isinstance(obj, list) else obj.model_dump()
        )
        if title == "Audit trace":
            for entry in value["trace"]:
                entry.pop("hypotheses", None)
        lines.append(
            f"<details><summary>{title}</summary>\n\n"
            + ("\n".join(render(value)) or "None recorded")
            + "\n\n</details>"
        )
    return "\n\n".join(lines) + "\n"
