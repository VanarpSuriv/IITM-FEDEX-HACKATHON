# RELAY — Level 1 Submission Package

**Evidence-Grounded Agentic Incident Intelligence Platform**  
*IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon · Level 1*

Relay is a local, read-only incident investigation console. Given an alert signal, an evidence bundle ZIP, or a read-only Apache Airflow snapshot, Relay investigates competing hypotheses through a closed registry of 12 read-only tools, validates every citation against retrieved redacted evidence, separates symptoms from root causes, and stops at a human review gate where every recommendation is strictly **`PROPOSED — NOT APPLIED`** (`approval.changes_applied: false`).

---

## Key Features

- **Multi-Source Read-Only Intake:** Demo bundles (7 included), in-memory ZIP uploads (streaming byte caps, zero extraction), manual signals, and an operator-configured **GET-only Apache Airflow connector** (unit-tested with mocked HTTP; no live Airflow server verified yet).
- **Closed 12-Tool Registry:** `search_logs`, `get_metric_series`, `get_pipeline_runs`, `inspect_configuration`, `get_recent_changes`, `inspect_git_history`, `inspect_schema`, `trace_dependencies`, `search_past_incidents`, `inspect_source_data`, `get_component_metadata`, `read_signal`. Zero shell, arbitrary Python, SQL execution, deployment, or write tools.
- **Multi-Round Agentic Architecture (`agent_contracts.py` + `orchestrator.py`):** Strict Pydantic contracts (`extra="forbid"`, `strict=True`) govern competing hypothesis generation (`InitialInvestigation`), iterative evidence assessment & revision/abandonment (`RoundAssessment`), and cited final diagnosis (`ModelDiagnosis`), backed by deterministic corroboration and grounding validation (`validate_grounding_model`).
- **Offline Deterministic Baseline + Optional Live LLM:** Runs completely offline with `PROVIDER=mock` (`local-rules-v1`). Optionally connects to any HTTPS OpenAI-compatible Chat Completions endpoint or local Ollama (`qwen3.5:4b`).
- **Three Honest Outcomes:** `strongly_supported` / `probable` (mapped to `likely` for API compatibility), `false_alarm`, or `inconclusive` — uncorroborated or contradicted claims are downgraded instead of hallucinated.
- **Defense-in-Depth & Human Oversight:** Secret/PII redaction (preserving long benign DAG/component IDs), prompt-injection flagging and prompt exclusion, SSRF/DNS-rebinding protection, SQLite WAL persistence, security response headers, and conflict-checked human review (`/approve`, `/reject`, `/request-investigation`).

---

## Execution Mode Transparency

Every doc, report, trace, and slide clearly distinguishes three execution modes:

| Mode | Provider / Model | What It Proves |
| --- | --- | --- |
| **`deterministic`** | `mock` / `local-rules-v1` | Offline rule-based baseline across all 7 dev fixtures and 16 holdout bundles (zero LLM calls). |
| **`scripted_test_provider`** | `scripted_test_provider` / `scripted-test-v1` | Injected test double driving the **real** `orchestrator.investigate()` multi-round loop, `Registry`, contracts, and grounding validator — **not a live LLM**. |
| **`model_multi_round`** | `openai` / `qwen3.5:4b` (Ollama `0.40.11`) | Live CPU-only run (`h14-misleading-gateway`, pre-warmed, `240s` turn limit): Turn 1 succeeded (`165.75s`, `519`/`430` tok, `3` model hypotheses, `7` tools, `model_calls=1`, `rounds_completed=1`); Turn 2 failed strict `Query` extra keys (`193.56s`); Turn 3 timed out cleanly at `45.91s` (`inconclusive` / `Model timeout`). No completed live multi-round diagnosis claimed. Pre-existing `artifacts/verified-*.json` artifacts are historical single-turn `planner-1.0` plans, not multi-round. |

---

## Quick Start (Windows PowerShell 5.1)

Requires **Python 3.11–3.13**. The prebuilt Next.js static export (`apps/web/out/`) runs without Node.js.

```powershell
# 1. Optional: copy environment template (defaults work offline with PROVIDER=mock)
Copy-Item .env.example .env

# 2. Start Relay (creates .venv on first run, installs requirements.txt, serves UI + API)
python start.py
```

Open **http://127.0.0.1:8000** (console) or **http://127.0.0.1:8000/docs** (OpenAPI). Stop with `Ctrl+C`. After UI edits (with Node.js 22+ installed), run `python start.py --build`.

### Optional Live Model Setup (Ollama / OpenAI-Compatible)

```powershell
# Local Ollama (loopback HTTP allowed; Authorization header omitted on port 11434)
$env:PROVIDER='openai'
$env:OPENAI_BASE_URL='http://127.0.0.1:11434/v1'
$env:MODEL='qwen3.5:4b'
$env:PORT='8324'
$env:RELAY_STORE='artifacts/qwen'
python start.py
```

For remote endpoints, `planner.py` enforces **HTTPS**, sets `trust_env=False`, disables redirects, caps responses at `256 KiB`, tracks cumulative tokens, and enforces a remaining-deadline check before retries.

### Optional Read-Only Airflow Setup

```powershell
$env:AIRFLOW_BASE_URL='https://airflow.example.com'  # loopback HTTP allowed for local dev
$env:AIRFLOW_TOKEN='<read-only-token>'
```

Airflow uses **GET-only** requests, `follow_redirects=False`, `trust_env=False`, SSRF/DNS-rebinding checks, Airflow 2 `/api/v1/` compatibility (`-start_date` with `-execution_date` fallback), and `Accept: text/plain` log fetching. **Status:** Unit-tested with mocked HTTP only; no live Airflow server has been verified (`:8080` is occupied by Apache `httpd` PID `5976` on the test host).

---

## Testing & Verification Commands

```powershell
# Full backend test suite (125 passed, 1 warning in 9.91s; see LIVE-VERIFICATION.md)
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider apps/api/tests -v

# Frontend TypeScript check
Set-Location apps/web; npx --no-install tsc --noEmit --incremental false; Set-Location ..\..

# Playwright E2E suite (4/4 passed in 29.3s against live server on http://127.0.0.1:18765)
Set-Location apps/web; npx.cmd playwright test; Set-Location ..\..

# Rebuild editable 9-slide PPTX (uses system Python 3.13 with requirements-deck.txt)
& "C:\Users\manop\AppData\Local\Programs\Python\Python313\python.exe" scripts/build_deck.py
```

---

## Submission Package Inventory (`submission/level-1/`)

| File / Folder | Purpose |
| --- | --- |
| `README.md` | This submission overview, setup instructions, and file inventory |
| `DESIGN.md` | Concise Level 1 technical design (<= 4 printed pages) |
| `DEMO.md` | Reproducible walkthrough of supported, false-alarm, inconclusive, and multi-round revision cases |
| `USAGE.md` | Actual provider, model, prompt version, token, budget, and host constraint declaration |
| `LIVE-VERIFICATION.md` | Native startup, Playwright 4/4, Docker `29.10.1`, Airflow mocked-only, and live Ollama `qwen3.5:4b` findings |
| `SECURITY.md` | Threat model, read-only boundaries, ZIP/YAML/SSRF/redaction/injection controls, and limitations |
| `EVALUATION.md` | Combined dev (7), deterministic holdout (16), scripted multi-round holdout (16), and skipped live-model report |
| `evaluation.json` | Machine-readable 7-case dev fixture evaluation |
| `holdout-results.json` | Machine-readable 16-case synthetic holdout deterministic evaluation |
| `evaluation-results.json` | Combined machine-readable evaluation summary (`dev`, `holdout`, `scripted_test_provider`, skipped `model_multi_round`) |
| `PREFLIGHT-REPORT.md` | Automated 15-check Level 1 submission preflight report |
| `preflight-results.json` | Machine-readable 15-check preflight validation output |
| `Relay-Level1-Deck.pptx` | Editable 9-slide widescreen hackathon presentation with embedded charts, diagrams, and real UI screenshots |
| `approvals/07-ingestion-approval-package.{json,md}` | Real persisted approval package (`INC-2DA262`, `pending_approval`, `changes_applied: false`, SHA-256 `716ff256...`) |
| `traces/manifest.json` | Index of exported investigation traces and approval package |
| `traces/07-ingestion-{package.json,trace.json,report.md}` | Supported incident (`deterministic`, `data_pipeline`, `81%`) |
| `traces/01-baseline-{package.json,trace.json,report.md}` | False alarm (`deterministic`, `95%`) |
| `traces/02-gap-{package.json,trace.json,report.md}` | Inconclusive (`deterministic`, `0%`) |
| `traces/h12-planned-window-{package.json,trace.json,report.md}` | Holdout false alarm uploaded via ZIP (`deterministic`, `95%`) |
| `traces/h14-misleading-gateway-{package.json,trace.json,report.md}` | Multi-round hypothesis revision (`scripted_test_provider`, `schema_contract`, `90%`) |
| `traces/live-ollama-07-ingestion-{package.json,trace.json,report.md}` | Live Ollama `qwen3.5:4b` attempt (safe `inconclusive` / `Model timeout` at `120.02s`) |
| `traces/live-ollama-h14-misleading-gateway-{package.json,trace.json,report.md}` | Live Ollama `qwen3.5:4b` attempt (turn 1 succeeded: `model_calls=1`, `rounds_completed=1`, `7` tools, `519`/`430` tok; safe `inconclusive` / `Model timeout` on turn 3) |

> **Honesty Notice:** Synthetic evaluations (`dev` fixtures and synthetic `holdout` bundles) do not establish unrestricted real-world accuracy, production connector safety, or live LLM generalization. Pre-existing root `Relay-Hackathon.zip` and `Relay-MVP.zip` are stale archives and are not part of this Level 1 submission.
