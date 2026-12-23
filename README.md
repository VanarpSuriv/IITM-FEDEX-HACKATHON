# Relay · Incident intelligence

Local, read-only agentic incident investigation console for **IIT Madras Shaastra 2027 × FedEx SMART Center**. Relay inspects an incident snapshot (demo bundle, in-memory ZIP upload, manual signal, or operator-configured read-only Apache Airflow snapshot), investigates competing hypotheses through 12 registered read-only tools, validates every citation against retrieved redacted evidence, and stops at a human approval gate. No command, deployment, or change executor exists (`approval.changes_applied: false`).

## Start on Windows

Use Python 3.11–3.13. Open PowerShell 5.1 in this folder.

```powershell
python start.py
```

Open [the dashboard](http://127.0.0.1:8000) or [API documentation](http://127.0.0.1:8000/docs). Stop with `Ctrl+C`. No WSL or model key required. The launcher creates `.venv` and installs `requirements.txt` on first use. The prebuilt Next.js static export (`apps/web/out/`) runs without Node.js. After editing `apps/web/app/*`, `start.py` detects newer source mtimes and rebuilds automatically if Node.js 22+ / npm are present (or pass `python start.py --build`).

Alternatively use `docker compose up --build` with Docker Desktop (verified daemon responsive at `29.10.1`; stop the native server first). Note: a fresh Compose image rebuild was not re-run in the final Level 1 check due to low free host RAM (`1.4–3.5 GiB`).

## Execution Modes & Connectors

### 1. Offline Deterministic Baseline (`PROVIDER=mock`, default)

On an empty store with `SEED_DEMOS=true`, Relay executes seven real investigations of synthetic bundles (`data/demo-incidents/`). Use **New investigation** to pick a demo, upload a ZIP, enter a manual signal, or connect Airflow.

### 2. Multi-Round Model-Driven Mode (`PROVIDER=openai`)

`apps/api/app/agent_contracts.py`, `planner.py`, and `orchestrator.py` implement a multi-round closed loop (`agent-1.0`):

1. **Observe** (`read_signal`) → **Round 0** (`InitialInvestigation`: 2–`MAX_HYPOTHESES` competing hypotheses + initial read-only `ToolRequest`s).
2. **Rounds 1..N** (validated `TOOLS` execution → redacted, non-flagged untrusted-data prompt → `RoundAssessment`: support/contradict/revise/abandon hypotheses, add gaps, request next tools).
3. **Synthesize** (`ModelDiagnosis` → deterministic corroboration/safety floor → `validate_grounding_model()`).

For remote endpoints, `planner.py` **enforces HTTPS**, sets `trust_env=False`, disables redirects, caps responses at `256 KiB`, tracks cumulative tokens, skips retries when the remaining monotonic deadline is `<= 1.0s`, and sends sanitized `loc: msg` Pydantic validation feedback on retry.

Local Ollama example (loopback HTTP allowed; `Authorization` omitted on port `11434`):

```powershell
$env:PROVIDER='openai'
$env:OPENAI_BASE_URL='http://127.0.0.1:11434/v1'
$env:MODEL='qwen3.5:4b'
$env:PORT='8324'
$env:RELAY_STORE='artifacts/qwen'
python start.py
```

**Live Ollama status (honest):** Post-fix pre-warmed `qwen3.5:4b` on this CPU-only host (`i5-1334U`, `15.7 GiB` RAM, `~3.87 tok/s`) succeeded on HTTP turn 1 (`165.75s`, `519` prompt / `430` completion tok, `3` model hypotheses, `7` tools, `model_calls=1`, `rounds_completed=1`). Turn 2 (`193.56s`, `868`/`478` tok) failed strict `Query` extra-key validation and turn 3 timed out cleanly at `45.91s` as `inconclusive` / `Model timeout`—no completed live multi-round diagnosis is claimed. Older `artifacts/verified-*.json` artifacts are historical single-turn `planner-1.0` runs (aggregate features only).

### 3. Read-Only Apache Airflow Connector (`AIRFLOW_BASE_URL`)

Operator-configured **GET-only** Airflow 2 `/api/v1/` adapter (`apps/api/app/airflow.py`, routes `/api/connectors/airflow/{health,dags,dags/{dag_id}/runs,incidents}`):

- Enforces HTTPS for remote hosts (loopback HTTP permitted for local dev), `follow_redirects=False`, `trust_env=False`, SSRF/DNS-rebinding/IPv4-mapped-IPv6 blocking, `1 MiB` response cap, `10s` timeout, CRLF token rejection, and `_mask_token()` scrubbing.
- Fetches DAG metadata, paginated runs (`-start_date` with `-execution_date` fallback, direct `run_id` lookup outside top 20), task dependencies (`/tasks`), task instances, and `Accept: text/plain` logs. Preserves long benign DAG IDs via `canonical_component(dag_id)`.
- **Status:** Implemented & unit-tested with mocked HTTP (`27` tests in `test_airflow.py` + Playwright tab test). **No live Airflow server has been tested** (`:8080` is bound by Apache `httpd` PID `5976` on the test host).

## Level 1 Submission Package

See [`submission/level-1/`](submission/level-1/) for the complete judge-ready package:

- [`README.md`](submission/level-1/README.md) · [`DESIGN.md`](submission/level-1/DESIGN.md) · [`DEMO.md`](submission/level-1/DEMO.md) · [`USAGE.md`](submission/level-1/USAGE.md) · [`LIVE-VERIFICATION.md`](submission/level-1/LIVE-VERIFICATION.md) · [`SECURITY.md`](submission/level-1/SECURITY.md) · [`EVALUATION.md`](submission/level-1/EVALUATION.md)
- [`Relay-Level1-Deck.pptx`](submission/level-1/Relay-Level1-Deck.pptx) (editable 9-slide deck; generator: `scripts/build_deck.py`, deps: `requirements-deck.txt`)
- `evaluation.json`, `holdout-results.json`, `evaluation-results.json`
- `traces/` (exported `deterministic`, `scripted_test_provider`, and timed-out `live-ollama-*` traces + `manifest.json`)
- `approvals/07-ingestion-approval-package.{json,md}` (`pending_approval`, `changes_applied: false`)

Additional repo docs: [Demo walkthrough](docs/DEMO.md) · [Design](docs/DESIGN.md) · [Failure classes](docs/FAILURE-CLASS-GUIDE.md) · [Usage](docs/USAGE.md) · [Live verification](docs/LIVE-VERIFICATION.md) · [Final audit](docs/FINAL-IMPLEMENTATION-AUDIT.md).

## Architecture

- **`apps/api/app/`:** `main.py` (routes, security headers, SSE keepalive, Airflow endpoints), `airflow.py` (GET-only connector), `bundle.py` (in-memory streaming-capped ZIP + YAML `yaml.scan` + manifest validation), `safety.py` (secret/PII redaction with benign DAG ID preservation + injection flagging), `tools.py` (closed 12-tool `TOOLS` registry + UTC-aware timestamp ordering), `agent_contracts.py` (strict multi-round Pydantic contracts), `planner.py` (offline mock + hardened OpenAI-compatible multi-round client), `orchestrator.py` (deterministic + multi-round budgets/loop), `analysis.py` (scoring + `validate_grounding()` + `validate_grounding_model()`), `database.py` (SQLite WAL + `busy_timeout=15000`), `report.py` (Markdown export).
- **`apps/web/app/`:** Next.js `16.5.3` App Router, TypeScript strict, Tailwind CSS, Lucide icons, static export (`apps/web/out/`). Surfaces multi-round hypothesis status (`abandoned`/`supported`), tokens/calls/mode/stop reason, Airflow provenance, styled `<select>` controls, SSE reconnect backoff, and `PROPOSED — NOT APPLIED` review controls.
- **`scripts/`:** `evaluate_level1.py`, `evaluate_holdout.py` (16 isolated synthetic holdouts under `data/holdout-incidents/`), `export_submission_traces.py`, `declaration.py`, `examples.py`, `verify_model.py`, `build_deck.py`.

## Configuration

Copy `.env.example` to `.env` for overrides. Optional keys include `PROVIDER`, `MODEL`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MAX_SECONDS` (`900`), `MAX_ROUNDS` (`4`), `MAX_CALLS` (`12`), `MAX_HYPOTHESES` (`4`), `MAX_TOKENS` (`4096`), `MAX_MODEL_CALLS` (`12`), `MAX_EVIDENCE_RECORDS` (`200`), `MAX_EVIDENCE_BYTES` (`24000`), `MODEL_TIMEOUT_SECONDS` (`60.0`), `PORT` (`8000`), `RELAY_STORE` (`artifacts`), `SEED_DEMOS` (`true`), `AIRFLOW_BASE_URL`, `AIRFLOW_TOKEN`, `RELAY_URL`, and `BROWSER_CHANNEL`.

## Verification

```powershell
# Backend tests (125 passed, 1 warning in 9.91s)
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider apps/api/tests -v

# Frontend TypeScript check
Set-Location apps/web; npx --no-install tsc --noEmit --incremental false; Set-Location ..\..

# Playwright E2E (4/4 passed in 29.3s against live Relay)
Set-Location apps/web; npx.cmd playwright test; Set-Location ..\..
```

## Bundle Limits & Safety

ZIP limits: `8 MiB` uploaded, `100` entries, `2 MiB`/file, `12 MiB` expanded (streaming cap defeating spoofed headers), `200×` ratio, `12,000` records, `16,000` chars/record. Stored/deflated only; rejects traversal, symlinks, reserved names, encrypted entries, binary files, `.git/logs/*.exe` (no `.git/logs/` ext bypass), and YAML aliases/tags.

Keep this unauthenticated single-user service on loopback. Reviewer aliases are self-reported, SQLite is unencrypted, and regex redaction/injection detection are best-effort defenses complemented by read-only architectural isolation. Pre-existing root `Relay-Hackathon.zip` and `Relay-MVP.zip` are stale archives and should not be treated as the Level 1 deliverable.
