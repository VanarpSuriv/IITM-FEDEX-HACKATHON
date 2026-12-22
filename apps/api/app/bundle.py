import csv, io, json, re, stat, zipfile
from datetime import datetime, timezone
import yaml
from .schemas import Intake, Record
from .safety import clean, redact, PEM, INSTRUCTIONS, MASK

MAX_UPLOAD = 8 * 1024**2
MAX_FILE = 2 * 1024**2
MAX_TOTAL = 12 * 1024**2
TYPES = "json jsonl csv yaml yml txt log md py ts js sql diff patch".split()
RULES = [
    ("dependencies", "dependenc|lineage|edges|topology"),
    ("history", "past.incident|history/|previous.incident"),
    ("git", r"\.git/logs/|commit|repository|git[_./-]|\.diff|\.patch"),
    ("changes", "changes|deploy|release|audit"),
    ("schema", "schema|contract"),
    ("configuration", "config|settings|environment"),
    ("runs", "runs|execution|jobs"),
    ("metrics", "metric|monitor|telemetry"),
    ("samples", "sample|source.data|quality|dataset"),
    ("metadata", "metadata|catalog|components"),
    ("logs", "alert|logs?"),
]


def classify(path):
    p = path.lower()
    return next(
        (kind for kind, pattern in RULES if re.search(pattern, p)),
        {
            "csv": "samples",
            "yaml": "configuration",
            "yml": "configuration",
            "sql": "git",
            "py": "git",
            "ts": "git",
            "js": "git",
        }.get(p.split(".")[-1], "logs"),
    )


def unpack(raw):
    items = {}
    seen = set()
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist()) > 100:
            raise ValueError("Maximum 100 entries")
        for info in z.infolist():
            path = info.orig_filename
            mode = stat.S_IFMT(info.external_attr >> 16)
            if (
                len(path) > 240
                or "\\" in path
                or ":" in path
                or path.startswith("/")
                or "\x00" in path
                or any(
                    part in {"", ".", ".."}
                    or part.endswith((" ", "."))
                    or re.match(
                        r"(?i)^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]) *(?:\.|$)",
                        part,
                    )
                    for part in path.rstrip("/").split("/")
                )
                or mode not in {0, stat.S_IFREG, stat.S_IFDIR}
                or info.flag_bits & 1
                or info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                or path.casefold() in seen
            ):
                raise ValueError("Unsafe or duplicate ZIP entry")
            seen.add(path.casefold())
            if info.is_dir():
                continue
            total += info.file_size
            if (
                info.file_size > MAX_FILE
                or total > MAX_TOTAL
                or info.file_size > max(1, info.compress_size) * 200
            ):
                raise ValueError("Archive exceeds decompression limits")
            if path.split(".")[-1].lower() not in TYPES and ".git/logs/" not in path:
                raise ValueError(
                    "Unsupported file type. Include only text evidence and Git log exports."
                )
            items[path] = z.read(info).decode("utf-8-sig")
    return items


def timestamp(value):
    if not value:
        return None
    match = re.search(
        r"\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?)?",
        str(value),
    )
    if not match:
        return None
    try:
        t = datetime.fromisoformat(match[0])
    except ValueError:
        return None
    return (
        (t if t.tzinfo else t.replace(tzinfo=timezone.utc))
        .astimezone(timezone.utc)
        .isoformat()
    )


def documents(path, text):
    if "\x00" in text:
        raise ValueError("Binary data")
    ext = path.split(".")[-1].lower()
    if ext in {"json", "yaml", "yml"} and ".git/logs/" not in path:
        if ext == "json":
            doc = json.loads(text)
        else:
            if any(
                isinstance(
                    t,
                    (
                        yaml.tokens.AliasToken,
                        yaml.tokens.AnchorToken,
                        yaml.tokens.TagToken,
                    ),
                )
                for t in yaml.scan(text)
            ):
                raise ValueError("Unsupported YAML indirection")
            doc = yaml.safe_load(text)
        if isinstance(doc, dict):
            for key in (
                "records",
                "events",
                "runs",
                "alerts",
                "changes",
                "commits",
                "metrics",
                "dependencies",
                "deployments",
                "logs",
            ):
                if isinstance(doc.get(key), list):
                    doc = doc[key]
                    break
        if not isinstance(doc, (dict, list)):
            raise ValueError("Expected object or list")
        yield from enumerate(doc if isinstance(doc, list) else [doc], 1)
    elif ext == "csv":
        reader = csv.DictReader(io.StringIO(text), strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise ValueError("Invalid header")
        for i, row in enumerate(reader, 1):
            if None in row or None in row.values():
                raise ValueError("Incorrect column count")
            yield i, row
    else:
        for i, line in enumerate(PEM.sub(MASK, text).splitlines(), 1):
            if line.strip():
                yield i, json.loads(line) if ext == "jsonl" else line.strip()


def names(v):
    return tuple(str(x)[:160] for x in (v if isinstance(v, list) else [v]) if x)[:60]


def parse(files):
    if not files:
        raise ValueError("Empty bundle")

    def special(name):
        matches = [(p, t) for p, t in files.items() if p.split("/")[-1].lower() == name]
        if len(matches) > 1:
            raise ValueError("Duplicate " + name)
        if not matches:
            return "", {}
        p, t = matches[0]
        obj = json.loads(t)
        if not isinstance(obj, dict):
            raise ValueError("Expected object")
        return p, obj

    mf, manifest = special("manifest.json")
    ip, incident = special("incident.json")
    meta = clean(incident or manifest.get("incident", {}))
    if not isinstance(meta, dict):
        raise ValueError("Invalid incident metadata")
    types = {}
    for src in manifest.get("sources", []):
        path = src["path"]
        if path not in files:
            path = mf[: -len("manifest.json")] + path
        if path not in files:
            raise ValueError("Missing manifest source")
        types[path] = src["kind"]
    records = []
    seen_paths = {"intake/signal"}
    for path, body in sorted(files.items()):
        if path in {mf, ip}:
            continue
        safe_path = redact(path)
        if safe_path in seen_paths:
            raise ValueError("Conflicting source names after masking")
        seen_paths.add(safe_path)
        kind = types.get(path, classify(path))
        if kind == "signal":
            raise ValueError("Reserved kind")
        for n, raw in documents(path, body):
            if len(records) >= 12000:
                raise ValueError("Maximum 12000 records")
            if not isinstance(raw, (str, dict)):
                raise ValueError("Use text or object records")
            value = clean(raw)
            row = value if isinstance(value, dict) else {}
            content = (
                json.dumps(value, ensure_ascii=False, default=str)
                if row
                else str(value)
            )
            if len(content) > 16000:
                raise ValueError("Record too large. Split into smaller records.")

            def first(keys):
                return next((row[k] for k in keys.split() if row.get(k)), None)

            comp = first("component service task job pipeline resource table")
            if not comp:
                m = re.search(
                    r"\b(?:component|service|job|task)\s*[=:]\s*([\w.-]+)",
                    content,
                    re.I,
                )
                if m:
                    comp = m[1]
            records.append(
                Record(
                    path=safe_path,
                    record=n,
                    kind=kind,
                    content=content,
                    timestamp=timestamp(
                        first(
                            "timestamp time ts started_at deployed_at date observed_at"
                        )
                        or (content if not row else "")
                    ),
                    component=str(comp or "")[:160],
                    flagged=bool(INSTRUCTIONS.search(content)),
                    upstream=names(first("upstream depends_on from source"))
                    if kind == "dependencies"
                    else (),
                    downstream=names(first("downstream to target"))
                    if kind == "dependencies"
                    else (),
                )
            )
    sig = (
        meta.get("signal")
        or meta.get("description")
        or meta.get("alert")
        or meta.get("symptom")
    )
    if isinstance(sig, dict):
        meta = {**meta, **sig}
        sig = sig.get("message") or str(sig)
    alert = next((r for r in records if "alert" in r.path), None)
    if not records and not sig:
        raise ValueError("Missing signal and evidence")
    intake = Intake(
        name=meta.get("name") or meta.get("title") or "Imported incident",
        signal=sig
        or (
            alert.content[:1800] if alert else "Inspect bundle for abnormal conditions"
        ),
        component=meta.get("component", ""),
        timestamp=timestamp(meta.get("timestamp") or meta.get("observed_at")),
    )
    return intake, records


def signal_record(intake):
    return Record(
        path="intake/signal",
        record=1,
        kind="signal",
        content=intake.signal,
        component=intake.component,
        timestamp=intake.timestamp,
        flagged=bool(INSTRUCTIONS.search(intake.signal)),
    )
