"""Configured Airflow v2 read-only snapshot. No user-supplied URLs."""
import ipaddress
import json
import os
import re
import socket
from urllib.parse import quote, urlsplit

import httpx

from .bundle import timestamp
from .safety import INSTRUCTIONS, MASK, clean, redact
from .schemas import Record

MAX_BYTES = 1024 * 1024
MAX_RECORD_CHARS = 16000
MAX_DAGS_LIMIT = 100
MAX_RUNS_LIMIT = 100
MAX_TASKS_LIMIT = 100
MAX_OFFSET = 10000
IDENTIFIER = re.compile(r"^[A-Za-z0-9_.-]{1,200}$")
ALLOWED_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "metadata",
    "169.254.169.254",
    "fd00:ec2::254",
    "100.100.100.200",
}


class AirflowError(Exception):
    """Typed Airflow connector error preserving safe HTTP status mapping."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(redact(message))
        self.status_code = status_code


def _is_blocked_ip(raw_ip: str, allow_loopback: bool = False) -> bool:
    try:
        addr = ipaddress.ip_address(raw_ip)
    except ValueError:
        return False
    # Unwrap IPv4-mapped IPv6 addresses so ::ffff:169.254.169.254 cannot bypass link-local checks.
    target = getattr(addr, "ipv4_mapped", None) or addr
    if target.is_link_local or target.is_multicast or target.is_unspecified:
        return True
    # Python 3.13 classifies ::1 as reserved; permit loopback only for explicitly local hosts.
    if target.is_loopback:
        return not allow_loopback
    return target.is_reserved


def _check_resolved_host(host: str, port: int | None) -> None:
    """Block DNS names that resolve to link-local, metadata, reserved, or unintended loopback IPs."""
    try:
        infos = socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)
    except OSError:
        # Mock transports and offline test environments may use synthetic hostnames.
        return
    allow_loopback = host in ALLOWED_LOCAL_HOSTS
    for info in infos:
        sockaddr = info[4]
        if sockaddr and _is_blocked_ip(sockaddr[0], allow_loopback=allow_loopback):
            raise AirflowError("Airflow host resolves to a blocked address", 503)


def _validate_identifier(value: str, label: str = "DAG") -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value) or value in {".", ".."}:
        raise AirflowError(f"Invalid {label} identifier", 422)
    return value


def _validate_run_id(run_id: str) -> str:
    if (
        not isinstance(run_id, str)
        or not run_id
        or len(run_id) > 200
        or run_id in {".", ".."}
        or any(c in run_id for c in "/\\%\x00")
        or any(ord(c) < 32 for c in run_id)
    ):
        raise AirflowError("Invalid DAG run identifier", 422)
    return run_id


def _validate_pagination(limit: int, offset: int, max_limit: int) -> tuple[int, int]:
    if type(limit) is not int or not 1 <= limit <= max_limit:
        raise AirflowError(f"Invalid limit; expected 1..{max_limit}", 422)
    if type(offset) is not int or not 0 <= offset <= MAX_OFFSET:
        raise AirflowError(f"Invalid offset; expected 0..{MAX_OFFSET}", 422)
    return limit, offset


def canonical_component(dag_id: str) -> str:
    """Return the shared component key matching Intake.component max length."""
    return dag_id[:100]


def settings():
    """Validate and return the operator-configured Airflow base URL."""
    url = os.getenv("AIRFLOW_BASE_URL", "").strip().rstrip("/")
    if not url:
        raise AirflowError("Airflow is not configured", 503)
    parsed = urlsplit(url)
    try:
        # Touch parsed.port so malformed port values (e.g. :99999 or :abc) fail fast.
        _ = parsed.port
    except ValueError:
        raise AirflowError("Invalid configured Airflow URL", 503) from None
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme not in ("http", "https")
        or not host
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise AirflowError("Invalid configured Airflow URL", 503)
    if (
        host in METADATA_HOSTS
        or host.isdigit()
        or host.startswith("0x")
        or _is_blocked_ip(host, allow_loopback=host in ALLOWED_LOCAL_HOSTS)
    ):
        raise AirflowError("Airflow URL targets a blocked host", 503)
    if parsed.scheme != "https" and host not in ALLOWED_LOCAL_HOSTS:
        raise AirflowError("Remote Airflow requires HTTPS", 503)
    return url


def is_configured() -> bool:
    """Return True when AIRFLOW_BASE_URL is present and passes URL policy."""
    try:
        settings()
        return True
    except AirflowError:
        return False


def _unwrap_log_body(raw_text: str, content_type: str) -> str:
    """Unwrap JSON-formatted Airflow log payloads into plain text lines."""
    stripped = raw_text.lstrip()
    if "application/json" not in content_type.lower() and not stripped.startswith("{"):
        return raw_text
    try:
        payload = json.loads(raw_text)
    except ValueError:
        return raw_text
    if not isinstance(payload, dict) or "content" not in payload:
        return raw_text
    content = payload.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                parts.append(str(item[1]))
            elif isinstance(item, dict) and "event" in item:
                parts.append(str(item["event"]))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content)


def read(path, params=None, text=False, not_found_status=404):
    """Execute a bounded GET-only request against the configured Airflow v1 API."""
    if (
        not isinstance(path, str)
        or not path
        or path.startswith("/")
        or ".." in path
        or "\\" in path
        or "?" in path
        or "#" in path
    ):
        raise AirflowError("Invalid Airflow API path", 422)
    base = settings()
    parsed = urlsplit(base)
    _check_resolved_host((parsed.hostname or "").lower(), parsed.port)
    token = os.getenv("AIRFLOW_TOKEN", "")
    if any(c in token for c in "\r\n\x00"):
        raise AirflowError("Invalid Airflow token configuration", 503)
    headers = {"Accept": "text/plain" if text else "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        with (
            httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client,
            client.stream(
                "GET", base + "/api/v1/" + path, params=params, headers=headers
            ) as response,
        ):
                if 300 <= response.status_code < 400:
                    raise AirflowError("Airflow redirect rejected", 503)
                if response.status_code in (401, 403):
                    raise AirflowError("Airflow authentication or permission denied", 503)
                if response.status_code == 404:
                    raise AirflowError(
                        "Airflow resource not found (if using Airflow 3, /api/v1 was replaced by /api/v2)",
                        not_found_status,
                    )
                if response.status_code != 200:
                    raise AirflowError("Airflow returned HTTP " + str(response.status_code), 503)
                content_type = response.headers.get("content-type", "")
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise AirflowError("Airflow response exceeds size limit", 503)
        if text:
            return _unwrap_log_body(body.decode("utf-8", errors="replace"), content_type)
        result = json.loads(body)
        if not isinstance(result, dict):
            raise AirflowError("Airflow returned an invalid object", 503)
        return result
    except AirflowError:
        raise
    except (httpx.HTTPError, ValueError):
        raise AirflowError("Airflow unavailable or invalid response", 503) from None


def _fetch_runs_page(dag: str, limit: int, offset: int) -> dict:
    """Order by -start_date (Airflow 2.2+) with fallback to -execution_date for older 2.x."""
    try:
        return read(
            f"dags/{dag}/dagRuns",
            {"limit": limit, "offset": offset, "order_by": "-start_date"},
        )
    except AirflowError as exc:
        if "HTTP 400" not in str(exc):
            raise
        return read(
            f"dags/{dag}/dagRuns",
            {"limit": limit, "offset": offset, "order_by": "-execution_date"},
        )


def health() -> dict:
    """Inspect Airflow metadatabase/scheduler health statuses from /api/v1/health."""
    payload = read("health", not_found_status=503)
    components = {}
    for key in ("metadatabase", "scheduler", "triggerer", "dag_processor"):
        entry = payload.get(key)
        if isinstance(entry, dict) and entry.get("status") is not None:
            components[key] = redact(str(entry["status"]))
    metadatabase = components.get("metadatabase", "unknown")
    scheduler = components.get("scheduler", "unknown")
    healthy = bool(components) and all(
        status.lower() == "healthy" for status in components.values()
    )
    if "metadatabase" not in components or "scheduler" not in components:
        healthy = False
    return {
        "status": "ok" if healthy else "degraded",
        "metadatabase": metadatabase,
        "scheduler": scheduler,
        "components": components,
    }


def list_dags(limit: int = MAX_DAGS_LIMIT, offset: int = 0) -> list[dict]:
    """Return a bounded page of validated Airflow DAG identifiers."""
    limit, offset = _validate_pagination(limit, offset, MAX_DAGS_LIMIT)
    items = read("dags", {"limit": limit, "offset": offset}).get("dags", [])
    if not isinstance(items, list):
        raise AirflowError("Invalid DAG list", 503)
    return [
        {"dag_id": item["dag_id"]}
        for item in items[:limit]
        if isinstance(item, dict)
        and isinstance(item.get("dag_id"), str)
        and IDENTIFIER.fullmatch(item["dag_id"])
        and item["dag_id"] not in {".", ".."}
    ]


def list_runs(dag_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Return a bounded page of runs for a validated Airflow DAG identifier."""
    _validate_identifier(dag_id)
    limit, offset = _validate_pagination(limit, offset, MAX_RUNS_LIMIT)
    dag = quote(dag_id, safe="")
    runs = _fetch_runs_page(dag, limit, offset).get("dag_runs", [])
    if not isinstance(runs, list):
        raise AirflowError("Invalid DAG runs", 503)
    return [
        {"dag_run_id": row["dag_run_id"], "state": row.get("state")}
        for row in runs[:limit]
        if isinstance(row, dict)
        and isinstance(row.get("dag_run_id"), str)
        and len(row["dag_run_id"]) <= 200
    ]


def _mask_token(value: str) -> str:
    """Scrub exact configured Airflow token values even if echoed without a prefix."""
    token = os.getenv("AIRFLOW_TOKEN", "")
    if token and len(token) >= 6:
        value = value.replace(token, MASK)
    return redact(value)


def _serialize_bounded(value) -> str:
    """Serialize redacted record data, truncating oversized records with an explicit marker."""
    content = _mask_token(json.dumps(value, ensure_ascii=False, default=str))
    if len(content) <= MAX_RECORD_CHARS:
        return content
    marker = " ... [TRUNCATED]"
    budget = MAX_RECORD_CHARS - 200
    preview = content[:budget] + marker
    wrapped = json.dumps(
        {
            "truncated": True,
            "original_length": len(content),
            "preview": preview,
        },
        ensure_ascii=False,
    )
    if len(wrapped) <= MAX_RECORD_CHARS:
        return wrapped
    overflow = len(wrapped) - MAX_RECORD_CHARS
    return json.dumps(
        {
            "truncated": True,
            "original_length": len(content),
            "preview": content[: max(0, budget - overflow)] + marker,
        },
        ensure_ascii=False,
    )


def _clean_task_ids(raw) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return ()
    return tuple(redact(str(x))[:160] for x in raw if isinstance(x, str) and x)[:60]


def snapshot(dag_id: str, run_id: str | None = None, limit: int = 20, offset: int = 0):
    """Collect a bounded, redacted, read-only Airflow snapshot with task dependencies."""
    _validate_identifier(dag_id)
    limit, offset = _validate_pagination(limit, offset, MAX_RUNS_LIMIT)
    if run_id is not None:
        _validate_run_id(run_id)
    dag = quote(dag_id, safe="")
    component = canonical_component(dag_id)
    metadata = read("dags/" + dag)
    dag_ts = timestamp(metadata.get("last_parsed_time"))

    rows = []

    def add(kind, path, row, n, fallback_ts=None, upstream=(), downstream=()):
        value = clean(row)
        content = _serialize_bounded(value)
        ts = (
            timestamp(row.get("start_date") or row.get("execution_date") or row.get("logical_date"))
            if isinstance(row, dict)
            else None
        ) or fallback_ts
        rows.append(
            Record(
                path=path,
                record=n,
                kind=kind,
                content=content,
                component=component,
                timestamp=ts,
                flagged=bool(INSTRUCTIONS.search(content)),
                upstream=upstream,
                downstream=downstream,
            )
        )

    add("metadata", f"airflow/dags/{dag}", metadata, 1, fallback_ts=dag_ts)

    # Extract DAG task upstream/downstream edges; skip gracefully with an explicit gap note on 403/404.
    try:
        tasks_payload = read(f"dags/{dag}/tasks")
        task_defs = tasks_payload.get("tasks", [])
        if isinstance(task_defs, list):
            for n, task_def in enumerate(task_defs[:MAX_TASKS_LIMIT], 1):
                if not isinstance(task_def, dict):
                    continue
                up = _clean_task_ids(task_def.get("upstream_task_ids"))
                down = _clean_task_ids(task_def.get("downstream_task_ids"))
                add(
                    "dependencies",
                    f"airflow/dags/{dag}/tasks",
                    {
                        "task_id": task_def.get("task_id"),
                        "operator_name": task_def.get("operator_name"),
                        "upstream_task_ids": list(up),
                        "downstream_task_ids": list(down),
                    },
                    n,
                    fallback_ts=dag_ts,
                    upstream=up,
                    downstream=down,
                )
    except AirflowError as exc:
        if "permission denied" in str(exc).lower() or exc.status_code == 404:
            add(
                "metadata",
                f"airflow/dags/{dag}/tasks",
                {
                    "gap": "Task dependency definitions unavailable",
                    "status_code": exc.status_code,
                    "reason": str(exc),
                },
                1,
                fallback_ts=dag_ts,
            )
        else:
            raise

    if run_id is not None:
        encoded_explicit = quote(run_id, safe="")
        run_obj = read(f"dags/{dag}/dagRuns/{encoded_explicit}")
        runs = [run_obj]
    else:
        runs = _fetch_runs_page(dag, limit, offset).get("dag_runs", [])
        if not isinstance(runs, list) or any(not isinstance(row, dict) for row in runs):
            raise AirflowError("Airflow returned invalid DAG runs", 503)

    for i, row in enumerate(runs[:limit], 1):
        add("runs", f"airflow/dags/{dag}/dagRuns", row, i)

    # Bound the number of additional calls independently of server pagination.
    for run in runs[:3]:
        rid = run.get("dag_run_id")
        try:
            _validate_run_id(rid)
        except AirflowError:
            continue
        run_ts = timestamp(
            run.get("start_date") or run.get("execution_date") or run.get("logical_date")
        )
        encoded_run = quote(rid, safe="")
        base = f"dags/{dag}/dagRuns/{encoded_run}/taskInstances"
        tasks = read(base, {"limit": 50}).get("task_instances", [])
        if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
            raise AirflowError("Airflow returned invalid task instances", 503)
        for n, task in enumerate(tasks[:50], 1):
            add("runs", "airflow/" + base, task, n, fallback_ts=run_ts)
        for task in [t for t in tasks[:50] if t.get("state") == "failed"][:3]:
            task_id = task.get("task_id")
            attempt = task.get("try_number")
            if (
                not isinstance(task_id, str)
                or not IDENTIFIER.fullmatch(task_id)
                or task_id in {".", ".."}
                or type(attempt) is not int
                or not 1 <= attempt <= 1000
            ):
                continue
            path = base + "/" + quote(task_id, safe="") + "/logs/" + str(attempt)
            try:
                log = read(path, {"full_content": "true"}, text=True)
            except AirflowError:
                continue
            task_ts = timestamp(task.get("start_date") or task.get("end_date")) or run_ts
            for n, line in enumerate(log.splitlines()[:100], 1):
                add(
                    "logs",
                    "airflow/" + path,
                    {"message": line[:4000], "task_id": task_id},
                    n,
                    fallback_ts=task_ts,
                )
    return rows
