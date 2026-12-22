import re


def escape(s):
    return re.sub(r"([\\\\`*_{}\[\]()<>#+!|])", r"\\\1", str(s)).replace("\n", " ")


def report(p):
    d = p.detection
    r = p.diagnosis
    a = p.recommendation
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
        ("Usage", p.usage),
    ]
    lines = [
        f"# {escape(p.incident.name)}",
        f"**{d.severity.upper()}** · {d.incident_status} · {escape(d.first_affected_component)}",
        f"**Symptom** {escape(r.symptom)}",
        f"**Root cause ({r.confidence:.0%})** {escape(r.root_cause)} {' '.join(r.evidence_refs)}",
        f"**Next step** {escape(a.proposed_change)}",
        f"**{p.approval.status} · PROPOSED — NOT APPLIED**",
    ]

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
