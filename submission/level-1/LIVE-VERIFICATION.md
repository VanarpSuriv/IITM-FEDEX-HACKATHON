# Relay — Live Verification Report

Every check below distinguishes what was **actually executed live** from what was **mocked, skipped, or historical**. Zero live completions are fabricated.

---

## Summary Status Matrix

| Component | Status | Measured Evidence |
| --- | --- | --- |
| Windows native FastAPI + Next.js static export | **Verified live** | Served single-origin UI + API; `apps/web/out/` rebuilt with Next.js `16.5.3` (`tsc --noEmit` exit `0`) |
| Playwright E2E workflows | **Verified live (`4/4 passed`)** | `29.3s` against live Relay on `http://127.0.0.1:18765` (`PLAYWRIGHT_EXIT=0`, zero stray server processes) |
| Docker Desktop daemon | **Responsive (`29.10.1`)** | `Server Version: 29.10.1`, `28` containers (`2` running, `26` stopped, `24` images); `docker compose config -q` and merged `compose.ollama.yml` overlay exited `0` (image rebuild NOT claimed due to `1.4–3.5 GiB` free host RAM) |
| Apache Airflow connector | **Mocked HTTP only** | GET-only adapter implemented & tested via `httpx.MockTransport` (`27` tests in `test_airflow.py`); **NO live Airflow server tested** (`:8080` occupied by Apache `httpd`, PID `5976`) |
| Live Ollama `qwen3.5:4b` multi-round | **Partial real turn 1; full run timed out safely** | Post-fix pre-warmed `h14` turn 1 succeeded (`165.75s`, `519`/`430` tok, 3 model hypotheses, 7 tool calls, `model_calls=1`, `rounds_completed=1`); turn 2 hit `Query` extra-key error (`193.56s`, `868`/`478` tok); turn 3 timed out at remaining `45.91s` (`inconclusive` / `Model timeout`). Cloud tags HTTP `402`. |
| Backend unit/integration suite | **Verified (`125 passed`, `9.91s`)** | `125 passed, 1 warning in 9.91s` (exit `0`, 0 failed, 0 skipped; `StarletteDeprecationWarning` in `fastapi/testclient.py`). Tests: `test_agent_contracts.py` (9), `test_airflow.py` (27), `test_multi_round.py` (17), `test_relay.py` (48), `test_security_hardening.py` (24). |
| Secret isolation scan | **Verified (`0` real secrets)** | Scanned `272` repo files (excluding `.venv`, `node_modules`, `.next`, `out`, `artifacts`, `.git`); `19` regex hits were all synthetic test/holdout fixtures or pytest nodeids. |
| Static lint (`ruff`) | **19 boundary/logging hits (`0` `F`/`E9`/`B`/`S` in `apps/api/app`)** | `ruff check apps/api scripts` exited `1` (`13` `BLE001`, `5` `TRY004`, `1` `LOG015` — intentional error boundaries & HTTP 422 handlers); `ruff check --select F,E9,B,S apps/api/app` passed (`All checks passed!`). |
| Native startup smoke (`uvicorn :18766`) | **Verified live** | `GET /api/health` (`agent_mode: "deterministic"`, `airflow_configured: false`), `GET /` (`10370 B`), `GET /api/connectors/airflow/health` (clean `503`), `GET /api/incidents/{id}/report` (Markdown), SSE `data:` frame, `POST /api/incidents/signal` (`422` invalid / `201` valid), 21-route OpenAPI audit confirms zero write/exec endpoints. |

---

## 1. Playwright End-to-End Verification (Live App)

Executed against `RELAY_URL=http://127.0.0.1:18765` (`PROVIDER=mock`, `SEED_DEMOS=true`, plus persisted scripted multi-round case `INC-A1B2C3` produced by `orchestrator.investigate()`):

```text
Running 4 tests using 1 worker

  ok 1 tests\workflow.spec.ts:4:1 › ZIP intake, downloads and rejection (8.4s)
  ok 2 tests\workflow.spec.ts:39:1 › overview, mobile and review workflow (11.1s)
  ok 3 tests\workflow.spec.ts:85:1 › manual signal (2.2s)
  ok 4 tests\workflow.spec.ts:95:1 › Airflow tab UI, select styling, mocked happy path and provenance (2.6s)

  4 passed (29.3s)
PLAYWRIGHT_EXIT=0
PORT_18765_REMAINING=0
```

Four 1440px UI screenshots were captured and visually inspected under `artifacts/screenshots/`:
- `01-console-overview.png` (`1440×900`) — Overview queue, severity, confidence, and classification ring.
- `02-intake-airflow.png` (`1440×900`) — Airflow tab displaying honest `Not configured` badge (expected HTTP `503` on unconfigured `/api/connectors/airflow/health`) and styled `<select>` controls.
- `03-multi-round-workflow.png` (`1440×2239`) — Scripted multi-round diagnosis (`INC-A1B2C3`, `scripted_test_provider`) showing abandoned `H-01` vs supported `H-02` with revision history and cited IDs.
- `04-diagnosis-approval.png` (`1440×1400`) — Review tab with `PROPOSED — NOT APPLIED` and human approval controls.

---

## 2. Live Ollama `qwen3.5:4b` Multi-Round Attempts (`0.40.11`)

Source: `artifacts/live-verification-result.json`.  
Models listed on local Ollama: `qwen3.5:4b`, `gemma4:31b-cloud` (HTTP `402` credits required), `deepseek-v4.1-flash:cloud` (HTTP `402` credits required). `AZURE_OPENAI_API_KEY` is present in environment without `AZURE_OPENAI_ENDPOINT` / `OPENAI_BASE_URL` (not guessed).

### Post-Fix Pre-Warmed Run (`h14-misleading-gateway`, `LIVE-H14-QWEN`)

Executed on the already-running Ollama daemon (`warmup_seconds: 26.09s`, `keep_alive=15m`, `model_timeout_seconds=240.0`, `seconds=900.0`, `hypotheses=3`, `rounds=3`, `calls=8`, `tokens=16384`, `model_calls=8`, `evidence_bytes=12000`):

- **Turn 1 (`generate_hypotheses`) — SUCCEEDED:** `prompt_bytes=2176` (−38% vs `3495`), `prompt_tokens=519`, `completion_tokens=430`, `elapsed=165.75s`, `finish_reason="stop"`, `returned_model="qwen3.5:4b"`. Generated 3 model-authored hypotheses (`H-01` infrastructure, `H-02` deployment, `H-03` configuration) and selected/executed 6 registered read-only tools (`7` total with `read_signal`: `read_signal`, `get_metric_series`, `trace_dependencies`, `get_recent_changes`, `inspect_git_history`, `inspect_configuration`, `get_metric_series`).
- **Turn 2 (`assess_evidence`) — VALIDATION REJECTED:** `prompt_bytes=3923`, `prompt_tokens=868`, `completion_tokens=478`, `elapsed=193.56s`, `finish_reason="stop"`. Rejected by strict Pydantic `Query` (`extra="forbid"`) because the model emitted unknown keys (`metric`, `window`, `timeframe`).
- **Turn 3 (retry) — DEADLINE ENFORCED:** Fired with remaining `timeout=45.91s` and aborted cleanly at the `240s` turn deadline.
- **Persisted package (`live-ollama-h14-misleading-gateway-*`):** `mode="model_multi_round"`, `model_calls=1`, `rounds_completed=1`, `tool_calls=7`, `input_tokens=519`, `output_tokens=430`, `duration_ms=405821`, `outcome="inconclusive"`, `stop_reason="Model timeout"`, `confidence=0.25 (heuristic)`, `changes_applied=false`, `validation_passed=true`.
- **Follow-up hardening (not re-run live on CPU):** Added explicit `Query` key allowlist (`component, keywords, start, end, near, limit`) to `HYPOTHESIS_PROMPT` / `ASSESSMENT_PROMPT`, plus a `1.0s` inner HTTP margin before the orchestrator watchdog fires so partial `turn_usage` survives timeout cancellation. Verified in `125 passed`.

### Earlier Pre-Fix Runs (Preserved in `prior_runs_summary`)

Budgets: `seconds=300, calls=10, hypotheses=4, rounds=4, tokens=16384, model_calls=8, model_timeout_seconds=120`.

| Pass | Case | `mode` | `model_calls` | `rounds` | `tool_calls` | `in/out_tok` | Elapsed | Outcome / `stop_reason` | Grounding Valid |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | :---: |
| Cold | `h14-misleading-gateway` | `model_multi_round` | 0 | 0 | 1 | `null/null` | `120.05s` | `inconclusive` / `Model timeout` | `true` |
| Cold | `07-ingestion` | `model_multi_round` | 0 | 0 | 1 | `null/null` | `120.11s` | `inconclusive` / `Model timeout` | `true` |
| Warm | `h14-misleading-gateway` | `model_multi_round` | 0 | 0 | 1 | `null/null` | `120.02s` | `inconclusive` / `Model timeout` | `true` |
| Warm | `07-ingestion` | `model_multi_round` | 0 | 0 | 1 | `null/null` | `120.02s` | `inconclusive` / `Model timeout` | `true` |

All 4 earlier runs recorded `domain=unknown`, `confidence=0.25 (heuristic)`, `supporting=[]`, `contradicting=[]`, `approval_status="pending_approval"`, `changes_applied=false`, `recommendation_status="proposed_not_applied"`, and passed both `validate_grounding_model()` and `Package.model_validate_json()`.

### Root Cause of Earlier `model_calls=0` & CPU Bottleneck

- **Lost usage on retry/timeout:** `orchestrator.call_model()` passed a deep copy (`snapshot`) of `usage` and only merged `turn_usage` on normal return; when attempt 1 succeeded (`700`/`273` tok, `103.24s`) and attempt 2 timed out, those tokens and `model_calls` were discarded. **Fixed:** `turn_usage` is attached to `ModelTimeoutError` / `TokenBudgetError` / `ModelOutputError` and merged on catch (regression-tested in `test_partial_turn_usage_preserved_when_retry_times_out`).
- **Host Bottleneck:** CPU-only `i5-1334U` with `15.7 GiB` RAM (`1.4–3.5 GiB` free; `1.5 GiB` free during post-fix run) runs `qwen3.5:4b` at `~2.5–3.9 tok/s`, making a 3–4 turn multi-round investigation take ~10–15 min. Use a GPU or hosted HTTPS OpenAI-compatible endpoint for practical live multi-round completion.
- **Retry deadline & feedback fixes:** Monotonic `deadline` enforces remaining seconds on retry (skipping attempt 2 if `<= 1.0s`), `planner.py` no longer clamps configured `model_timeout_seconds` down to `120s`, and `_format_validation_feedback(exc)` returns sanitized `loc: msg` hints (<= 300 chars, never echoing untrusted `input`).

---

## 3. Distinction from Historical Single-Turn Artifacts

Two older pre-existing files in gitignored `artifacts/` are **historical single-turn `planner-1.0` runs** (aggregate numeric feature ranking only—**not** multi-round hypothesis generation, evidence assessment, or model-authored diagnosis):

| File | Case | Prompt | Input / Output Tokens | Tools / Rounds | Engine Time | `changes_applied` |
| --- | --- | --- | --- | --- | ---: | :---: |
| `artifacts/verified-INC-4157EC.json` | `07-ingestion` (Windows) | `planner-1.0` | `337` / `17` | `7` / `1` | `54.904 s` | `false` |
| `artifacts/verified-INC-E0B8BA.json` | `06-schema` (Docker) | `planner-1.0` | `340` / `14` | `9` / `2` | `30.131 s` | `false` |

---

## 4. Docker & Airflow Status

- **Docker:** Initially unresponsive at baseline (`docker info >5s`), later confirmed responsive at `Server Version: 29.10.1` (`28` containers: `2` running, `26` stopped, `24` images). Fresh `docker compose up --build` was **not** re-executed in this final pass to avoid exhausting low free host RAM.
- **Airflow:** Port `:8080` on the test host is bound by Apache `httpd` (PID `5976`), returning `404` on `/api/v1/health` and `/api/v2/monitor/health`. No live Airflow instance exists locally; all Airflow adapter behavior is verified solely by mocked `httpx.MockTransport` unit tests (`test_airflow.py`).
