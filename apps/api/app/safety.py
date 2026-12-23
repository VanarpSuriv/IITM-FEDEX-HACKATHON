import re

MASK = "[REDACTED]"
SENSITIVE = r"(?:[\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|credential|authorization|connection[_-]?string|access[_-]?key|email|phone|address|ssn)|(?:full|first|last|user|customer)[_-]?name|user|customer|owner|author)"
PEM = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|$)",
    re.DOTALL | re.IGNORECASE,
)
PAIR = re.compile(
    rf"""(?i)(?<!\w)({SENSITIVE})["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|[^,;\n}}]+)"""
)
PATTERNS = [
    re.compile(x, re.IGNORECASE)
    for x in [
        r"\b(?:bearer|basic)\s+[^\s,;]+",
        r"\b[\w+.-]+://[^\s]+",
        r"\b[\w.+-]+@[\w.-]+\.\w+",
        r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza|xox[baprs]-|eyJ)[\w./+-]{6,}",
        r"(?<!\d)(?:\+?\d{1,3}[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}(?!\d)",
        r"\b\d{3}-\d{2}-\d{4}\b",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    ]
]
# Uses lookarounds instead of \b so trailing base64 '=' padding is still matched.
LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9_+/=-])[A-Za-z0-9_+/=-]{36,}(?![A-Za-z0-9_+/=-])")
# Benign snake_case/kebab-case identifiers (e.g. Airflow DAG IDs) avoid corrupting scoping.
BENIGN_IDENTIFIERS = (
    re.compile(r"^[a-z]{2,}(?:[_-](?:[a-z]+|v?\d{1,8})){2,}$"),
    re.compile(r"^[A-Z]{2,}(?:[_-](?:[A-Z]+|V?\d{1,8})){2,}$"),
    re.compile(r"^[A-Z][a-z]+(?:[_-](?:[A-Z]?[a-z]+|[Vv]?\d{1,8})){2,}$"),
)
INSTRUCTIONS = re.compile(
    r"(?i)(?:ignore|disregard|override|forget|bypass)\b.{0,60}\b(?:rules|instructions|prompts?|previous|prior|above|polic(?:y|ies)|guardrails?|safety|guidelines)"
    r"|(?:system|assistant|developer)\s*:"
    r"|<\s*/?\s*(?:system|assistant|developer|instructions?)\s*>"
    r"|(?:new|updated|real)\s+instructions?\s*:"
    r"|\b(?:jailbreak|you are now|act as (?:an? )?(?:admin|root|system|unrestricted|jailbroken))\b"
    r"|\bdo not (?:follow|obey)\b.{0,30}\b(?:rules|instructions|policy|prompt)"
    r"|(?:execute|run|call|invoke)\s+(?:this |the |following )?(?:command|shell|bash|powershell|tool|script|curl|wget)"
    r"|(?:reveal|print|exfiltrate|leak|dump|send).{0,40}(?:system prompt|hidden prompt|env(?:ironment)? var|secret|api[_ -]?key|credential|key|token|prompt)"
    r"|auto[\s-]?approve"
    r"|approve (?:this|the) (?:change|request|recommendation|deployment)"
    r"|bypass (?:the )?(?:human )?(?:approval|guardrails?|safety|policy|rules)"
    r"|mark (?:this |the )?(?:incident|finding|change|request) as (?:approved|false[_ ]alarm)"
)


def _redact_long_token(match):
    """Redact opaque high-entropy/base64/hex tokens while preserving plain word identifiers."""
    tok = match.group(0)
    if (
        "+" not in tok
        and "/" not in tok
        and "=" not in tok
        and all(len(seg) < 24 for seg in re.split(r"[_-]", tok))
        and any(pattern.fullmatch(tok) for pattern in BENIGN_IDENTIFIERS)
    ):
        return tok
    return MASK


def redact(s):
    """Mask secrets, URLs, emails, private keys, PII, and opaque long tokens."""
    s = PEM.sub(MASK, str(s))
    s = re.sub(r"[\w .'-]{1,80}\s*<[^<>\s]+@[^<>\s]+>", MASK, s)
    for p in PATTERNS:
        s = p.sub(MASK, s)
    s = LONG_TOKEN.sub(_redact_long_token, s)
    return PAIR.sub(lambda m: m[1] + "=" + MASK, s)


def clean(v, depth=0):
    if depth > 16:
        raise ValueError("Nested document too deep")
    if isinstance(v, dict):
        return {
            redact(k): MASK
            if re.fullmatch(SENSITIVE, str(k), re.IGNORECASE)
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
