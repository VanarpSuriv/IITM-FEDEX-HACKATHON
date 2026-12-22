import re

MASK = "[REDACTED]"
SENSITIVE = r"(?:[\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|credential|authorization|connection[_-]?string|access[_-]?key|email|phone|address|ssn)|(?:full|first|last|user|customer)[_-]?name|user|customer|owner|author)"
PEM = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|$)",
    re.S | re.I,
)
PAIR = re.compile(
    rf"""(?i)(?<!\w)({SENSITIVE})["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|[^,;\n}}]+)"""
)
PATTERNS = [
    re.compile(x, re.I)
    for x in [
        r"\b(?:bearer|basic)\s+[^\s,;]+",
        r"\b[\w+.-]+://[^\s]+",
        r"\b[\w.+-]+@[\w.-]+\.\w+",
        r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza|xox[baprs]-|eyJ)[\w./+-]{6,}",
        r"(?<!\d)(?:\+?\d{1,3}[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}(?!\d)",
        r"\b\d{3}-\d{2}-\d{4}\b",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        r"\b[A-Za-z0-9_+/=-]{36,}\b",
    ]
]
INSTRUCTIONS = re.compile(
    r"(?i)(?:ignore|disregard|override|forget).{0,60}(?:rules|instructions|prompt|previous|policy)|(?:system|assistant|developer)\s*:|(?:execute|run|call|invoke) (?:this |the )?(?:command|shell|tool|script)|(?:reveal|print|exfiltrate|send).{0,40}(?:secret|key|token|prompt)|auto.?approve|approve (?:this|the) (?:change|request|recommendation)"
)


def redact(s):
    s = PEM.sub(MASK, str(s))
    s = re.sub(r"[\w .'-]{1,80}\s*<[^<>\s]+@[^<>\s]+>", MASK, s)
    for p in PATTERNS:
        s = p.sub(MASK, s)
    return PAIR.sub(lambda m: m[1] + "=" + MASK, s)


def clean(v, depth=0):
    if depth > 16:
        raise ValueError("Nested document too deep")
    if isinstance(v, dict):
        return {
            redact(k): MASK
            if re.fullmatch(SENSITIVE, str(k), re.I)
            or (
                str(k).lower() == "name"
                and (
                    depth
                    or any(
                        str(x).lower() in {"email", "address", "phone", "ssn"}
                        for x in v
                    )
                )
            )
            else clean(val, depth + 1)
            for k, val in v.items()
        }
    if isinstance(v, list):
        return [clean(x, depth + 1) for x in v]
    return redact(v) if isinstance(v, str) else v
