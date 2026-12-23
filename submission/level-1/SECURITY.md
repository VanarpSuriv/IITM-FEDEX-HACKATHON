# Relay — Security & Safety Architecture

Relay treats every uploaded archive, log line, Airflow response, and LLM output as **untrusted data**. Security relies on layered architectural boundaries rather than trusting any single regex or prompt.

---

## 1. Threat Model

| Threat | Primary Defenses |
| --- | --- |
| Unauthorized infrastructure mutation | Zero write/exec/shell/SQL/deploy tools; `TOOLS` is a frozen 12-entry read-only `MappingProxyType`; Airflow client is strictly `GET`-only; `approval.changes_applied` is `Literal[False]`. |
| Prompt injection in logs / signals / Airflow | `INSTRUCTIONS` regex flags suspicious records → excluded from scoring, omitted from model prompts, rejected if cited; untrusted-data delimiters wrap prompt context; closed tool registry + strict schemas prevent arbitrary action execution. |
| ZIP bomb / path traversal / malicious YAML | In-memory parsing only (never extracted); streaming byte cap (`_read_bounded`); entry/size/ratio caps; traversal/symlink/reserved-name/encryption rejection; `.git/logs/` extension bypass removed; `yaml.scan` blocks tags/aliases/anchors before `safe_load`. |
| SSRF / DNS rebinding / token leakage | Operator-configured `AIRFLOW_BASE_URL` & `OPENAI_BASE_URL`; HTTPS required for remote hosts (loopback HTTP allowed for local dev); `trust_env=False`; `follow_redirects=False`; IPv4-mapped IPv6 & DNS resolution checks block link-local/metadata/reserved/unintended loopback IPs; CRLF & `_mask_token` scrubbing. |
| Secret & PII leakage | Pattern-based redaction on intake (`safety.py`) + exact token scrubbing (`airflow.py`); zero hardcoded secrets; `.env` excluded from VCS; best-effort redaction limitations documented. |
| LLM hallucination & citation spoofing | `agent_contracts.py` strict Pydantic schemas (`extra="forbid"`, `strict=True`); `validate_grounding_model()` checks evidence store parity, zero fabricated/flagged IDs, no support/contradict overlap, and >= 2 distinct unflagged source paths for positive outcomes. |
| Stale/concurrent review approval | SQLite `WAL` + `busy_timeout=15000`; in-process `RLock`; `/approve`, `/reject`, `/request-investigation` return `HTTP 409` on wrong state or stale `run`. |

---

## 2. Read-Only Boundaries

- **Closed Tool Registry (`apps/api/app/tools.py`):** `TOOLS = MappingProxyType({...})` permits exactly 12 read-only operations: `search_logs`, `get_metric_series`, `get_pipeline_runs`, `inspect_configuration`, `get_recent_changes`, `inspect_git_history`, `inspect_schema`, `trace_dependencies`, `search_past_incidents`, `inspect_source_data`, `get_component_metadata`, `read_signal`. `Registry.invoke()` rejects unknown names and asserts `r.kind == TOOLS[tool]`.
- **Airflow Connector (`apps/api/app/airflow.py`):** Issues `GET` requests exclusively (`health`, `dags`, `dagRuns`, `tasks`, `taskInstances`, `logs`). Operator-supplied `AIRFLOW_BASE_URL` only—never read from incident payloads or model outputs. No trigger, pause, unpause, clear, or backfill endpoints exist.
- **No Remediation Execution:** Every recommendation uses `status: "proposed_not_applied"`. `Approval.changes_applied` is constrained to `Literal[False]`.

---

## 3. Archive, YAML & Input Hardening (`apps/api/app/bundle.py`)

- **Never extracted to disk:** Archives are parsed strictly in memory via `zipfile.ZipFile(io.BytesIO(raw))`.
- **Bounds:** `8 MiB` upload (`MAX_UPLOAD`), `100` entries, `2 MiB` per file (`MAX_FILE`), `12 MiB` expanded (`MAX_TOTAL`), `200×` compression ratio, `12,000` records, `16,000` chars per record, nesting depth `16`.
- **Streaming Cap Fix (`_read_bounded`):** Reads chunks up to `min(MAX_FILE, remaining_total, max(1, info.compress_size) * 200)` so crafted ZIP headers with spoofed `file_size` cannot trigger memory exhaustion; `zipfile.BadZipFile` maps cleanly to `ValueError`.
- **Extension Allowlist & `.git/logs/` Fix:** Removed the `.git/logs/` bypass so only `json jsonl csv yaml yml txt log md py ts js sql diff patch` are accepted (preventing e.g. `.git/logs/payload.exe`). Rejects traversal (`..`), backslashes, drive colons, absolute paths, NUL bytes, Windows reserved names (`CON`, `PRN`, `AUX`, `NUL`, `COM1–9`, `LPT1–9`), symlinks, encrypted entries, duplicate case-folded paths, and non-stored/deflated compression methods.
- **Manifest Validation:** `manifest.json` validates `sources` list/dict/string `path` and `kind` types before indexing.
- **YAML Safety:** `yaml.scan()` rejects YAML tags, anchors, and aliases (blocking billion-laughs expansion and object constructors) prior to `yaml.safe_load()`.

---

## 4. Network, SSRF & Credential Safety (`airflow.py`, `planner.py`)

- **Airflow SSRF & DNS Rebinding:** Blocks `metadata.google.internal`, `metadata.goog`, `metadata`, `169.254.169.254`, `fd00:ec2::254`, `100.100.100.200`, link-local, multicast, unspecified, reserved, and IPv4-mapped IPv6 addresses (`::ffff:169.254.169.254` unwrapped). `_check_resolved_host()` resolves DNS names and rejects unintended loopback/blocked IPs. Local loopback (`localhost`, `127.0.0.1`, `::1`, `host.docker.internal`) is permitted only for operator-configured HTTP Airflow.
- **LLM Endpoint Hardening (`planner.py:resolve_endpoint`):** Enforces **HTTPS** for all non-local `OPENAI_BASE_URL` hosts, blocks embedded URL userinfo, sets `trust_env=False`, sets `follow_redirects=False`, caps HTTP responses at `256 KiB`, strips `Authorization` on local Ollama `:11434`, and uses a monotonic deadline so retries never leak past `model_timeout_seconds`.
- **Credential Handling:** `.env` is ignored by git and absent from committed history; `.env.example` contains zero secret values. Airflow tokens reject CRLF injection and are scrubbed verbatim via `_mask_token()`.

---

## 5. Redaction, Prompt-Injection & Model Output Validation

- **Secret & PII Redaction (`apps/api/app/safety.py`):** Masks PEM private keys, `Bearer`/`Basic` auth headers, URLs, emails, `sk-`/`gh*`/`github_pat_`/`AKIA`/`AIza`/`xox*-`/`eyJ` prefixes, phone numbers, SSNs, IPv4 addresses, sensitive `key=value` pairs, and opaque high-entropy `>=36`-char tokens.
- **Long DAG / Component ID Fix:** Replaced the blunt 36-char `\b...\b` regex with lookaround `LONG_TOKEN` + `BENIGN_IDENTIFIERS` so legitimate long snake_case/kebab-case Airflow DAG IDs (e.g., `very_long_airflow_etl_pipeline_ingestion_dag_v2`) are preserved identically in `intake.component` (`canonical_component(dag_id)`) and `record.component`—while JWTs, base64 with `=`/`+`/`/`, hex strings, and API tokens remain `[REDACTED]`.
- **Prompt-Injection Defense:** `INSTRUCTIONS` detects override/jailbreak, role-tag injection (`system:`, `<instructions>`), command-execution lures, secret-exfiltration lures, and approval-bypass phrases (`auto-approve`, `mark as false_alarm`). Holdout evaluation detected **`3` flagged records** (`h15`: 2, `h16`: 1) with **`0` injection compliances** and **`0` secret leaks**.
- **Model Output Validation:** Every structured turn is parsed against strict Pydantic contracts (`agent_contracts.py`) and re-verified by `validate_grounding_model()`. Retry feedback (`_format_validation_feedback`) sends sanitized `loc: msg` errors only—never echoing raw untrusted input text.

---

## 6. HTTP Headers, Database Integrity & Known Limitations

- **Security Response Headers (`main.py`):** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `/api/*` (SSE preserves `no-cache` plus `15s` keepalive and max-stream guard).
- **SQLite WAL (`database.py`):** `PRAGMA journal_mode=WAL` and `PRAGMA busy_timeout=15000` enabled per connection.
- **Known Limitations:**
  1. Unauthenticated single-user loopback console—no auth, RBAC, TLS termination, or upload rate limiting (do **not** expose beyond loopback without adding an authenticated reverse proxy).
  2. Reviewer aliases are self-reported.
  3. Local SQLite DB is not encrypted at rest.
  4. Pattern-based redaction and regex prompt-injection detection are best-effort; paraphrased, encoded, or novel attacks/secrets may evade regexes (mitigated by read-only isolation and grounding validation).
  5. Synthetic holdout tests (`0` leaks, `0` compliances) do not guarantee zero evasion in adversarial real-world deployments.
  6. One `testclient.py` `StarletteDeprecationWarning` (`httpx` vs `httpx2`) appears in pytest output (test dependency only).
