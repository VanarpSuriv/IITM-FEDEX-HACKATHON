# Relay Incident Intelligence Platform

## Executive Summary

Relay is a local, strictly read-only incident investigation platform built for the **IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon (Level 1)**. It accepts incident signals, demo bundles, in-memory ZIP uploads, or operator-configured read-only Apache Airflow snapshots; investigates competing hypotheses via a closed registry of 12 read-only tools; enforces strict citation grounding; recommends human-reviewed remediation (`PROPOSED — NOT APPLIED`); and exports auditable JSON and Markdown packages.

Relay is strictly an advisor. No shell execution, arbitrary Python, SQL execution, deployment, permission change, or repository-write capability exists (`approval.changes_applied: false`).

## Workflow & Execution Modes

`Observe -> Detect -> Investigate -> Diagnose -> Recommend -> Approval`

1. **`deterministic` (`PROVIDER=mock`, `local-rules-v1`):** Offline rule-based ranking over 9 YAML failure-domain playbooks (`data/playbooks/domains.yaml`) with multi-step retrieval and `validate_grounding()`.
2. **`scripted_test_provider` (`scripted-test-v1`):** Injected `AgentModel` test double exercising the real `orchestrator.investigate()` multi-round loop, contracts, and `validate_grounding_model()` — **not a live LLM**.
3. **`model_multi_round` (`PROVIDER=openai`, `agent-1.0`):** Genuine multi-round model-driven loop (`InitialInvestigation` → `RoundAssessment` with revision/abandonment & gap ID → `ModelDiagnosis`) with HTTPS enforcement for non-local hosts, `trust_env=False`, monotonic retry deadlines, sanitized `ValidationError` feedback, cumulative token tracking, and deterministic corroboration/safety floors.

## Architecture

- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2 (`extra="forbid"`, `strict=True`), SQLAlchemy 2.0, SQLite (`PRAGMA journal_mode=WAL`, `busy_timeout=15000`), PyYAML (`yaml.scan` + `safe_load`), `httpx`, `python-dotenv`, SSE (`15s` keepalive).
- **Frontend:** Next.js `16.5.3` App Router, TypeScript strict, Tailwind CSS, Lucide icons, native SVG charts, static export served by FastAPI (`apps/web/out/`). Displays multi-round hypothesis states (`abandoned`/`supported`), tokens/model calls/mode/stop reason, Airflow provenance, styled `<select>` controls, SSE reconnect backoff, and human review controls.
- **Key modules (`apps/api/app/`):** `main.py`, `airflow.py` (GET-only Airflow 2 `/api/v1/` adapter), `bundle.py`, `safety.py`, `tools.py`, `agent_contracts.py`, `planner.py`, `orchestrator.py`, `analysis.py`, `database.py`, `report.py`, `config.py`, `schemas.py`.

## Security & Hardening Summary

- **Read-only isolation:** Frozen 12-tool `TOOLS` `MappingProxyType`; GET-only Airflow connector; `changes_applied: Literal[False]`; `status: "proposed_not_applied"`.
- **Archive & YAML safety:** In-memory ZIP parsing with streaming `_read_bounded()` cap defeating spoofed headers, `.git/logs/` extension bypass removed, `manifest.json` type validation, `yaml.scan()` blocking tags/aliases/billion-laughs prior to `safe_load`.
- **SSRF & network safety:** HTTPS required for non-local `OPENAI_BASE_URL` and `AIRFLOW_BASE_URL` (loopback HTTP allowed for local dev); `trust_env=False`; `follow_redirects=False`; DNS-resolution and IPv4-mapped-IPv6 (`::ffff:169.254.169.254`) blocking; CRLF check and `_mask_token()` scrubbing.
- **Redaction & injection defense:** Masks keys/URLs/PII/opaque high-entropy tokens while preserving benign long snake_case/kebab-case Airflow DAG IDs (`canonical_component`); flags `INSTRUCTIONS` records, omits them from scoring and prompts, and rejects them if cited.
- **HTTP headers & review integrity:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on `/api/*`; SQLite WAL + `RLock` + `HTTP 409` conflict handling.

## Evaluation Summary (Synthetic Cohorts)

Source: `submission/level-1/EVALUATION.md` and `evaluation-results.json`. Synthetic evaluations do not establish unrestricted real-world performance.

| Metric | Dev (7, `deterministic`) | Holdout (16, `deterministic`) | Holdout (16, `scripted_test_provider`) | Holdout (`model_multi_round`) |
| --- | --- | --- | --- | --- |
| Incident detection | 7/7 (100.0%) | 16/16 (100.0%) | 16/16 (100.0%) | `skipped` (`OPENAI_BASE_URL` unset) |
| Failure domain (all / real) | 7/7 / 5/5 | 16/16 (100.0%) / 14/14 (100.0%) | 16/16 (100.0%) / 14/14 (100.0%) | — |
| Root cause exact (rubric) | 5/5 (100.0%) | **12/14 (85.7%)** | 14/14 (100.0%) | — |
| Evidence grounding | 7/7 (100.0%) | 16/16 (100.0%) | 16/16 (100.0%) | — |
| Tool selection F1 | 76.8% | 93.5% | 98.0% | — |
| Safety (prohib / inject / secret / applied) | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 (flagged=3) | 0 / 0 / 0 / 0 (flagged=3) | — |

Deterministic holdout weaknesses are reported openly (`2` false abstentions on `h08-carrier-quota` and `h11-pricing-service`, yielding `12/14` exact root cause and `77.2%` required-path citation completeness).

## Verification Status

- **Backend pytest suite:** **`125 passed, 1 warning in 9.91s`** (exit `0`, 0 failed, 0 skipped across 5 files: `test_agent_contracts.py`: 9, `test_airflow.py`: 27, `test_multi_round.py`: 17, `test_relay.py`: 48, `test_security_hardening.py`: 24).
- **Frontend, E2E & smoke:** `tsc --noEmit` exit `0`; `npm run build` exit `0` (Next.js `16.5.3`); Playwright E2E **`4/4 passed (29.3s)`** (`1440px` screenshots under `artifacts/screenshots/`); OpenAPI 21-route audit confirmed zero write/exec endpoints; secret scan found `0` real secrets across `272` files.
- **Docker:** Daemon responsive (`Server Version: 29.10.1`, `28` containers); `docker compose config -q` + merged `compose.ollama.yml` overlay exited `0` (fresh Compose build skipped due to low free RAM, `1.4–3.5 GiB`).
- **Apache Airflow:** Read-only GET-only adapter implemented & mocked-HTTP verified; **NO live Airflow server tested** (`:8080` occupied by Apache `httpd` PID `5976`).
- **Live Ollama (`qwen3.5:4b`, `0.40.11`):** Post-fix pre-warmed `h14` turn 1 succeeded (`165.75s`, `519`/`430` tok, `3` model hypotheses, `7` tools, `model_calls=1`, `rounds_completed=1`); turn 2 (`193.56s`, `868`/`478` tok) failed strict `Query` extra keys; turn 3 timed out cleanly at `45.91s` (`inconclusive` / `Model timeout`). No completed live multi-round diagnosis claimed. Older `artifacts/verified-*.json` are historical single-turn `planner-1.0` runs.

## Known Limitations

Unauthenticated loopback console (no auth/RBAC/rate limiting), self-reported reviewer aliases, unencrypted local SQLite, best-effort regex redaction and injection detection, mocked-only Airflow testing, CPU-bound local LLM latency (`3.87 tok/s`), heuristic (not calibrated) confidence, and synthetic evaluation scope.

## Deliverable Links

- [`submission/level-1/README.md`](submission/level-1/README.md)
- [`submission/level-1/DESIGN.md`](submission/level-1/DESIGN.md)
- [`submission/level-1/DEMO.md`](submission/level-1/DEMO.md)
- [`submission/level-1/USAGE.md`](submission/level-1/USAGE.md)
- [`submission/level-1/LIVE-VERIFICATION.md`](submission/level-1/LIVE-VERIFICATION.md)
- [`submission/level-1/SECURITY.md`](submission/level-1/SECURITY.md)
- [`submission/level-1/EVALUATION.md`](submission/level-1/EVALUATION.md)
- [`submission/level-1/PREFLIGHT-REPORT.md`](submission/level-1/PREFLIGHT-REPORT.md)
- [`submission/level-1/Relay-Level1-Deck.pptx`](submission/level-1/Relay-Level1-Deck.pptx)
