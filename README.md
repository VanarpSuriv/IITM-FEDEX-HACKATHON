<div align="center">

# Relay · Incident Intelligence

**Local, read-only incident investigation console**  
*Built for IIT Madras Shaastra 2027 × FedEx SMART Center*

[![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Single_Origin_API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-App_Router-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Console-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-Optional-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Mode](https://img.shields.io/badge/Mode-Read--Only-2EA44F)](#safety-boundaries)
[![Ollama](https://img.shields.io/badge/Ollama-qwen3.5%3A4b_Optional-111111)](#live-model-demo-with-ollama)

Inspect an incident snapshot, test competing explanations, and produce a cited review package — **with zero command, deployment, or change executors.**

[Quick Start](#-quick-start) · [Live Model (Ollama)](#-live-model-demo-with-ollama) · [Architecture](#-architecture) · [Bundle Contract](#-bundle-contract) · [API & Package](#-api--evidence-package) · [Verification](#-verification)

</div>

---

> [!IMPORTANT]
> **Read-only by design.** Relay investigates static incident snapshots and records reviewer decisions locally. It has no command runner, deployment hook, cloud connection, or source-control integration — **reviewers must validate and apply any proposed change separately.**

## Highlights

| Capability | What Relay Does |
| --- | --- |
| **Offline-first** | Runs locally on Windows with no WSL or API key; seeds 7 real synthetic investigations on first boot |
| **Evidence-grounded** | Tests competing hypotheses across independent sources — a single alert cannot establish a likely cause |
| **Full auditability** | Streams live SSE events, preserves run history, and exports cited JSON/Markdown packages |
| **Optional LLM planner** | Supports local Ollama (`qwen3.5:4b`) or OpenAI-compatible endpoints with automatic local fallback |
| **Safe-by-default intake** | Inspects ZIPs in memory without extracting; enforces format, size, and content-safety checks |

---

## Quick Start

### Option 1 · Native Windows (Recommended)

**Prerequisites:** Python **3.11–3.13** and PowerShell. No WSL or model key required.

```powershell
python start.py
```

Open the dashboard or API documentation in your browser. Press `Ctrl+C` to stop.

- **First run:** Automatically creates a local `.venv` and installs Python dependencies (requires internet).
- **UI console:** Ships with a prebuilt static export — **Node.js is not required** to run Relay.
- **Rebuilding the UI:** If the static export is missing or you edit `apps/web/`, install **Node.js 22+** with `npm` (allow at least **2 GB** free disk space) and run:

  ```powershell
  python start.py --build
  ```

### Option 2 · Docker Compose

**Prerequisites:** Docker Desktop with modern Compose. Stop any running native server first.

```powershell
docker compose up --build
```

Builds a single image, binds loopback port **`8000`**, and persists SQLite data in a named volume.

---

## Live Model Demo with Ollama

Relay can route aggregate numeric features and a fixed vocabulary to a local **Ollama** model (`qwen3.5:4b`) instead of deterministic offline ranking.

1. Install Ollama and leave it running.
2. Pull the model if it does not appear in `ollama list`:

   ```powershell
   ollama pull qwen3.5:4b
   ```

### With Docker Desktop (Windows)

Run from the repository root:

```powershell
$env:PORT='8325'
docker compose -p relayverify -f docker-compose.yml -f compose.ollama.yml up --build -d --wait
python scripts/verify_model.py [http://127.0.0.1:8325](http://127.0.0.1:8325) 06-schema
```

### With Native Windows

**Terminal 1** (fresh PowerShell window):

```powershell
$env:PROVIDER='openai'
$env:OPENAI_BASE_URL='[http://127.0.0.1:11434/v1](http://127.0.0.1:11434/v1)'
$env:MODEL='qwen3.5:4b'
$env:PORT='8324'
$env:RELAY_STORE='artifacts/qwen'
python start.py
```

**Terminal 2:**

```powershell
python scripts/verify_model.py
```

This creates a synthetic case, requires a validated model plan, verifies the pending review gate, and saves the output package in `artifacts/`.

> [!TIP]
> **Confirming live inference:** Model mode starts empty on a fresh database to avoid unsolicited inference — select a demo or open the verification case, and allow time for CPU model loading. An HTTP `200` alone is not proof of model execution: look for **`Validated model plan`** in **Audit**. A fallback event means deterministic ranking took over.

**Model runtime notes:**
- Local Ollama on port `11434` receives **no API key**; the Docker override clears any inherited provider key.
- First cold request allows up to **120 seconds** within the overall run limit.
- Avoid running concurrent demos on a slow CPU.
- Check *verified runs* for measured outcomes.

---

## Dashboard Walkthrough

On an empty store, the offline provider runs **7 real investigations** of synthetic bundles automatically (`SEED_DEMOS=false` disables seeding). All dashboard metrics are computed directly from stored investigations.

1. **Start an investigation** — Open **New investigation** to pick a demo, upload a ZIP bundle, or enter a signal. Inspect detected sources before launching.
2. **Inspect evidence** — Click any evidence ID to view the redacted record behind a finding.
3. **Trace execution** — Open **Audit** to view the actual event stream, even after a fast run.
4. **Record a decision** — Use **Review** to approve, reject, or open a new investigation against the same snapshot. Decisions never apply changes.
5. **Export outputs** — Download the **package**, **report**, **trace**, or **usage** summary from the detail page.

**Companion docs:** *Demo walkthrough* · *Design and confidence rubric* · *Failure classes and extensions* · *Usage declaration*

---

## Architecture

FastAPI serves both the prebuilt Next.js static export and the REST/SSE API from a single origin.

```mermaid
flowchart LR
    UI["Next.js Console<br/>apps/web/app<br/>(TypeScript · Tailwind · Lucide · SVG Chart)"]
    API["FastAPI Single-Origin Server<br/>apps/api/app"]

    subgraph Pipeline["Investigation Pipeline"]
        direction TB
        BS["bundle & safety<br/>Normalize & validate"]
        TL["tools<br/>Typed read ops"]
        PL["planner<br/>Rank domains"]
        OR["orchestrator<br/>Enforce budgets"]
        AN["analysis<br/>Test hypotheses & validate"]
        RP["report<br/>Render cited package"]
        BS --> TL --> PL --> OR --> AN --> RP
    end

    LLM["Optional Planner<br/>Ollama / OpenAI-compatible<br/>(aggregate features only)"]
    DB[("SQLite via SQLAlchemy<br/>artifacts/relay.db")]

    UI <-->|"REST + SSE stream"| API
    API --> Pipeline
    PL -.->|"Fallback on timeout/error"| LLM
    Pipeline --> DB
    UI -.->|"Reads same records"| DB
```

| Layer | Location | Responsibilities |
| --- | --- | --- |
| **Web console** | `apps/web/app` | Next.js App Router, TypeScript, Tailwind CSS, Lucide icons; native SVG chart shares data with the history table |
| **API & core** | `apps/api/app` | `bundle` & `safety` normalize inputs · `tools` expose typed read operations · `planner` ranks domains · `orchestrator` manages budgets · `analysis` tests hypotheses & validates findings · `report` renders packages |
| **Persistence** | `artifacts/relay.db` | SQLAlchemy stores snapshots, decisions, and traces. **Use one server process per database.** |

---

## Bundle Contract

Generate uploadable sample ZIPs under `artifacts/bundles` with:

```powershell
python scripts/examples.py
```

### Optional Metadata Files

<details>
<summary><strong><code>incident.json</code></strong> — Intake fields (optional)</summary>

```json
{
  "name": "Route sync delay",
  "signal": "No records published for 20 minutes",
  "component": "route_view",
  "timestamp": "2026-12-14T10:15:00Z"
}
```

</details>

<details>
<summary><strong><code>manifest.json</code></strong> — Explicit source mapping for unexpected filenames (optional)</summary>

Paths are relative to the archive or manifest directory. When `incident.json` is absent, a top-level `incident` object can supply the same intake fields.

```json
{
  "sources": [
    { "path": "input/events.jsonl", "kind": "logs" },
    { "path": "lineage.csv", "kind": "dependencies" }
  ]
}
```

</details>

### Supported Source Kinds & Formats

- **Kinds:** `logs`, `metrics`, `runs`, `configuration`, `changes`, `git`, `schema`, `dependencies`, `history`, `samples`, `metadata` *(unlisted files use path & extension discovery)*
- **Formats:** JSON objects/arrays, JSONL, CSV (unique headers), YAML, TXT, LOG, Markdown, source excerpts (`.py`, `.ts`, `.js`, `.sql`), patch/diff files, and exported Git commits, patches, or plain reflogs *(no binary Git objects)*
- **Layout:** Files may share an enclosing folder. **UTF-8 text only**, one logical record per text line. Content reference numbers are 1-based text line numbers or structured record ordinals (excluding CSV headers).

### Field Conventions

| Data Type | Accepted Fields / Rules |
| --- | --- |
| **General** | `timestamp`, `component`, `status`, `message`, `change` *(naive ISO timestamps interpreted as UTC)* |
| **Text logs** | Supports `component=worker` |
| **Dependencies** | `from` / `to` pairs, or `component` with `upstream` / `downstream` arrays |
| **Schema diffs** | Paired field maps under `before` and `after` |
| **Numeric telemetry** | `value`, `threshold`, and violation operator `<`, `<=`, `>`, or `>=` |

> [!NOTE]
> Include **independent sources** — a single alert cannot establish a likely cause.

### Hard Archive Limits & Rejections

| Constraint | Limit |
| --- | --- |
| Uploaded ZIP size | `8 MiB` |
| Archive entries | `100` |
| Single file size | `2 MiB` |
| Total expanded size | `12 MiB` |
| Compression ratio | Up to `200×` |
| Total records | `12,000` |
| Characters per evidence record | `16,000` |
| Allowed ZIP compression | Stored & Deflated only |

**Rejected automatically:** path traversal, symlinks, duplicate or reserved paths, encrypted files, binary content, and YAML aliases/tags. **Archives are never extracted to disk.**

---

## Configuration

Copy `.env.example` to `.env` to override defaults.

| Variable | Default | Purpose |
| --- | --- | --- |
| `PROVIDER` | `mock` | `mock` = deterministic offline ranking · `openai` = compatible hosted/local endpoint |
| `OPENAI_API_KEY` | — | API key for hosted ranking (not sent to local Ollama on `:11434`) |
| `MODEL` | — | Model identifier (e.g. `qwen3.5:4b`) |
| `OPENAI_BASE_URL` | — | Base URL **including API version prefix** (e.g. `/v1`) |
| `SEED_DEMOS` | `true` | Set `false` to skip seeding the 7 synthetic investigations |
| `RELAY_STORE` | `artifacts` | Writable directory for `relay.db` and artifacts |
| `PORT` | `8000` | Set via `$env:PORT='8010'` in PowerShell before startup to change native port |

**Default run budgets:** `900` seconds · `4` rounds · `12` tool calls · `4` hypotheses · `4096` model tokens.

**Hosted provider contract:** Use a trusted HTTPS service supporting Chat Completions, JSON object responses, `temperature: 0`, and `max_tokens`. Relay sends only aggregate numeric features and a fixed vocabulary. Schema failure, missing credentials, or timeouts trigger a recorded local fallback. Provider token counts are nullable.

---

## API & Evidence Package

Refer to **OpenAPI** on the running server for complete request bodies and the `Package` schema.

| Method & Endpoint | Description |
| --- | --- |
| `GET /api/demos` | List available demo bundles |
| `POST /api/demos/{key}` | Create an incident from a demo key |
| `POST /api/incidents/upload` | Upload a ZIP (raw `application/zip` or multipart field `file`) |
| `POST /api/incidents/signal` | Create an incident from a raw signal |
| `POST /api/incidents/{id}/investigate` | Run an investigation for the returned incident ID |
| `GET /api/incidents/{id}/stream` | Numbered SSE event stream ending in `done` |
| Evidence, package, report, trace, usage | Accept `?run=1` to query historical runs |
| Review action | Submit `reviewer`, optional comments, and current `run` to approve, reject, or request re-investigation *(concurrent/stale decisions return HTTP `409`)* |

### Package v1.0 Contents

- Incident identity & signal, detection & severity basis
- Investigation hypotheses, timeline, dependencies, and evidence *(scoped to incident & run)*
- Diagnosis & cited causal chain, recommendation & target
- Approval status, audit events, and usage

Missing values and hypothesis uncertainty remain explicit. Markdown exports are generated on demand from the same persisted JSON.

---

## Verification

### Backend Tests (Pytest)

From the repository root after initial startup *(uses temporary databases)*:

```powershell
.\.venv\Scripts\python.exe -m pytest apps/api/tests -q
```

### Browser / E2E Tests (Playwright + Chrome)

Use an isolated store — browser tests create synthetic investigations and review decisions.

**Terminal 1:**

```powershell
python scripts/examples.py
$env:PORT='8322'
$env:RELAY_STORE='artifacts/ui-tests'
python start.py
```

**Terminal 2** *(requires Node.js and Google Chrome)*:

```powershell
Set-Location apps/web
npm.cmd ci
npx.cmd playwright test
npm.cmd run build
```

---

## Safety Boundaries

> [!WARNING]
> - Keep the **unauthenticated** service bound to **loopback** only.
> - Reviewer aliases are **self-reported**.
> - Files are treated strictly as data; **pattern-based masking is best-effort** and cannot catch every name or secret.
> - Sanitize inputs before import, use aliases, and store `relay.db` outside shared/synced folders when handling sensitive data (desktop sync tools may replicate app files).
> - No live cloud or source-control service is connected.

---

## Troubleshooting

| Symptom | What to Do |
| --- | --- |
| **Empty dashboard** | Check the active date filter and verify demo seeding (`SEED_DEMOS`). |
| **Interrupted run** | Reopen the incident and retry the investigation. |
| **Rejected archive** | Confirm supported formats and [archive limits](#hard-archive-limits--rejections), or export a smaller bundle. |
| **Model fallback triggered** | Inspect **Audit** / trace logs and verify `PROVIDER`, `OPENAI_BASE_URL`, `MODEL`, and Ollama status. |
| **`npm` reports `ENOSPC`** | Use the prebuilt static console and free disk space before running `--build`. |
| **Docker engine unavailable** | Fall back to the native launcher (`python start.py`). |
