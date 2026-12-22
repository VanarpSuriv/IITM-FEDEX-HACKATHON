# Relay · Incident intelligence

Local, read-only investigation console for IIT Madras Shaastra 2027 × FedEx SMART Center. Relay inspects an incident snapshot, tests competing explanations and builds a cited report for a reviewer. No command, deployment or change executor exists.

## Start on Windows

Use Python 3.11–3.13. Open PowerShell in this folder.

```powershell
python start.py
```

Open [the dashboard](http://127.0.0.1:8000) or [API documentation](http://127.0.0.1:8000/docs). Stop with Ctrl+C. No WSL or model key required. The launcher creates a project virtual environment and installs requirements on first use. Initial dependency downloads need internet. The included static console runs without Node. If the export is missing, or after editing the UI, install Node.js 22+ with npm and run `python start.py --build`. Allow at least 2 GB of free space for frontend development.

Alternatively use `docker compose up --build` with Docker Desktop and modern Compose. It builds one image, binds loopback port 8000 and keeps SQLite in a named volume. Stop the native server first.

## Investigate

### Live model demo with Ollama

Install Ollama and load the model with `ollama pull qwen3.5:4b` if it is missing from `ollama list`. Leave Ollama running. For Docker Desktop on Windows, run the following in the repository root.

```powershell
$env:PORT='8325'
docker compose -p relayverify -f docker-compose.yml -f compose.ollama.yml up --build -d --wait
python scripts/verify_model.py http://127.0.0.1:8325 06-schema
```

See [verified runs](docs/LIVE-VERIFICATION.md) for measured outcomes. For native Windows, run the following in a fresh PowerShell window.

```powershell
$env:PROVIDER='openai'
$env:OPENAI_BASE_URL='http://127.0.0.1:11434/v1'
$env:MODEL='qwen3.5:4b'
$env:PORT='8324'
$env:RELAY_STORE='artifacts/qwen'
python start.py
```

In another terminal run `python scripts/verify_model.py`. This creates a synthetic case, requires a validated model plan, verifies the pending review gate and saves the package in artifacts. Open the dashboard on the selected port. Model mode starts empty on a fresh database to avoid unsolicited inference. Select a demo or open the verification case. Allow time for CPU model loading. A successful HTTP response alone is insufficient. Look for **Validated model plan** in Audit. A fallback event means deterministic ranking took over.

The compatible provider routes only aggregate features to the planner. Local Ollama on port 11434 receives no API key. The Docker override clears any inherited provider key. For the first cold request, the local timeout is up to 120 seconds within the overall run limit. Avoid concurrent demo runs on a slow CPU.

### Dashboard

On an empty store the offline provider runs seven real investigations of synthetic bundles. Disable this with `SEED_DEMOS=false`. All dashboard figures are calculated from stored investigations. Use **New investigation** to select a demo, upload a ZIP or enter a signal. Inspect detected sources before starting. Click evidence IDs for redacted records. **Audit** shows the actual event stream even after a fast run. **Review** records approval or rejection, or opens a new investigation of the same snapshot. Decisions never apply a change. Export the package, report, trace or usage from the detail page.

- [Demo walkthrough](docs/DEMO.md)
- [Design and confidence rubric](docs/DESIGN.md)
- [Failure classes and extensions](docs/FAILURE-CLASS-GUIDE.md)
- [Usage declaration](docs/USAGE.md)

## Architecture

`apps/web/app` contains the Next.js App Router, TypeScript, Tailwind and Lucide console. The native SVG chart reads the same records as the history table. FastAPI serves the static build and API from a single origin. Under `apps/api/app`, bundle and safety modules normalize inputs, tools expose typed read operations, planner ranks domains, orchestrator controls budgets, analysis tests hypotheses and validates findings, and report renders the package. SQLAlchemy persists snapshots, decisions and traces in `artifacts/relay.db`. Use one server process per database.

## Bundle contract

Run `python scripts/examples.py` to create uploadable ZIPs under `artifacts/bundles`. Files may share an enclosing folder. UTF-8 text only. Include an optional `incident.json` like this.

```json
{"name":"Route sync delay","signal":"No records published for 20 minutes","component":"route_view","timestamp":"2026-12-14T10:15:00Z"}
```

Use an optional `manifest.json` for unexpected filenames. Paths are relative to the archive or manifest directory. A top-level incident object can supply the same intake fields when incident.json is absent.

```json
{"sources":[{"path":"input/events.jsonl","kind":"logs"},{"path":"lineage.csv","kind":"dependencies"}]}
```

Supported kinds are logs, metrics, runs, configuration, changes, git, schema, dependencies, history, samples and metadata. Unlisted files use path and extension discovery. Include JSON objects or arrays, JSONL, CSV with unique headers, YAML, TXT, LOG, Markdown, source excerpts (.py, .ts, .js, .sql), patch or diff files. Use exported Git commits, patches or plain reflogs. Omit binary Git objects. Use one logical record per line for text. Numbers in content references are one-based text line numbers or structured record ordinals, excluding CSV headers.

Use `timestamp`, `component`, `status`, `message` and `change` fields when available. Naive ISO timestamps are interpreted as UTC. Text logs support `component=worker`. Dependencies accept pairs `from` and `to`, or `component` with `upstream` and `downstream` arrays. Schema comparisons accept paired field maps under `before` and `after`. Numeric telemetry accepts `value`, `threshold` and a violation `operator` of <, <=, > or >=. Include independent sources. A single alert cannot establish a likely cause.

Limits are 8 MiB uploaded, 100 archive entries, 2 MiB per file, 12 MiB expanded, compression ratio up to 200, 12,000 records and 16,000 characters per evidence record. Stored and deflated ZIP entries only. Reject traversal, links, duplicate or reserved paths, encrypted files, binary content and YAML aliases or tags. Archives are never extracted.

## Configuration

Copy `.env.example` to `.env` for overrides. Defaults are 900 seconds, 4 rounds, 12 tool calls, 4 hypotheses and 4096 model tokens. `PROVIDER=mock` selects deterministic offline ranking. For hosted ranking set `PROVIDER=openai`, `OPENAI_API_KEY`, `MODEL` and `OPENAI_BASE_URL` including the API version prefix. Use a trusted HTTPS service supporting Chat Completions, JSON object responses, temperature zero and max_tokens. The provider receives only aggregate numeric features and a fixed vocabulary. Schema failure, missing credentials or timeout trigger a recorded local fallback. Provider token counts are nullable. Set `RELAY_STORE` to choose a writable data folder. Set `$env:PORT='8010'` in PowerShell before startup to change the native port.

## API and package

See [OpenAPI](http://127.0.0.1:8000/openapi.json) for request bodies and the full Package schema. Start with POST /api/incidents/upload (raw application/zip or multipart field file), POST /api/incidents/signal or POST /api/demos/{key}. List demos via GET /api/demos. Use the returned id with POST /api/incidents/{id}/investigate. GET /api/incidents/{id}/stream delivers numbered SSE events followed by done. The evidence, package, report, trace and usage endpoints accept ?run=1 for historical runs. Submit reviewer, optional comments and current run to approve, reject or request-investigation. Concurrent or stale decisions return HTTP 409.

Version 1.0 contains incident identity and signal, detection and severity basis, investigation hypotheses, timeline, dependencies and evidence, diagnosis and its cited causal chain, recommendation and target, approval, audit events and usage. Evidence is scoped to the incident and run. Missing values and hypothesis uncertainty remain explicit. Markdown is derived on request from the same persisted JSON.

## Verification

From the root after first startup, run `.\.venv\Scripts\python.exe -m pytest apps/api/tests -q`. Tests use temporary databases. For Chrome testing, use a separate test store. Browser tests create synthetic investigations and review decisions.

```powershell
python scripts/examples.py
$env:PORT='8322'
$env:RELAY_STORE='artifacts/ui-tests'
python start.py
```

In a second terminal run the following with Node.js and Google Chrome installed.

```powershell
Set-Location apps/web
npm.cmd ci
npx.cmd playwright test
npm.cmd run build
```

## Safety and troubleshooting

Keep the unauthenticated service on loopback. Reviewer aliases are self-reported. Files are treated as data. Pattern-based masking is best effort and cannot recognize every name or secret. Sanitize inputs before import, use aliases, and keep the database out of shared folders if working with sensitive data. A synced desktop may replicate application files. No live cloud or source-control service is connected. Reviewers must validate any proposed change separately.

If the dashboard is empty, check the date filter and demo seeding. For an interrupted run, reopen it and retry. For a rejected archive, check supported formats and limits, or export a smaller bundle. For a model fallback, inspect the trace and confirm provider settings. If npm reports ENOSPC, use the prebuilt console and free disk space before rebuilding. If the Docker engine is unavailable, use the native launcher.
