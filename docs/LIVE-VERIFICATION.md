# Live verification

For the full Level 1 verification report (Playwright 4/4, Docker `29.10.1`, Airflow mocked-only, Ollama `qwen3.5:4b` cold/warm runs, and post-run `planner.py` retry fix), see [submission/level-1/LIVE-VERIFICATION.md](../submission/level-1/LIVE-VERIFICATION.md).

## Current verified status

- **Native Windows startup + Next.js static export + Playwright E2E:** Verified live (`4/4 passed` in `29.3s`, `PLAYWRIGHT_EXIT=0`, zero stray server processes). Screenshots saved in `artifacts/screenshots/01..04-*.png`.
- **Docker:** Daemon responsive (`Server Version: 29.10.1`, `28` containers: `2` running, `26` stopped, `24` images). `docker compose config -q` and merged `compose.ollama.yml` overlay exited `0`; fresh `docker compose up --build` was not re-run due to low free RAM (`1.4–3.5 GiB`).
- **Apache Airflow:** GET-only adapter implemented and verified via `httpx.MockTransport` (`27` tests in `test_airflow.py`). **No live Airflow server has been tested** (`:8080` is occupied by Apache `httpd`, PID `5976`).
- **Live Ollama (`qwen3.5:4b`, `0.40.11`, CPU-only `i5-1334U`):**
  - Post-fix pre-warmed `h14-misleading-gateway` (`model_timeout_seconds=240`): Turn 1 (`generate_hypotheses`) succeeded (`prompt_bytes=2176`, `519`/`430` tok, `165.75s`, 3 model hypotheses, 7 tool calls, `model_calls=1`, `rounds_completed=1`, `returned_model="qwen3.5:4b"`). Turn 2 (`assess_evidence`, `193.56s`, `868`/`478` tok) failed strict `Query` (`extra="forbid"`) due to unknown keys (`metric`, `window`, `timeframe`); Turn 3 fired with remaining `45.91s` and timed out cleanly (`outcome="inconclusive"`, `stop_reason="Model timeout"`, `validation_passed: true`, `changes_applied: false`). No completed live multi-round diagnosis is claimed.
  - Cloud tags (`deepseek-v4.1-flash:cloud`, `gemma4:31b-cloud`) returned HTTP `402` (credits required); `AZURE_OPENAI_API_KEY` had no endpoint configured.
  - Post-run hardening added explicit `Query` keys to prompts and a `1.0s` inner HTTP watchdog margin (unit-tested in `125 passed`; not re-run live on CPU).
- **Backend suite:** **`125 passed, 1 warning in 9.91s`** (exit `0`, 0 failed, 0 skipped across `test_agent_contracts.py`: 9, `test_airflow.py`: 27, `test_multi_round.py`: 17, `test_relay.py`: 48, `test_security_hardening.py`: 24).
- **Static & security checks:** `ruff check apps/api scripts` exited `1` (`19` findings: `13` `BLE001`, `5` `TRY004`, `1` `LOG015`; `ruff check --select F,E9,B,S apps/api/app` passed cleanly); secret scan found `0` real secrets; 21-route OpenAPI audit confirmed zero write/exec endpoints.

## Historical single-turn `planner-1.0` artifacts

Two pre-existing artifacts under `artifacts/` are **historical single-turn `planner-1.0` runs** (aggregate numeric feature ranking only—**not** multi-round model-driven investigations):

| Deployment | Signal | Domain | Input tokens | Output tokens | Tools | Rounds | Engine time |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Windows | [Order ingestion stalled](../artifacts/verified-INC-4157EC.json) | `data_pipeline` | 337 | 17 | 7 | 1 | 54.904 s |
| Docker Desktop | [Parcel schema mismatch](../artifacts/verified-INC-E0B8BA.json) | `schema_contract` | 340 | 14 | 9 | 2 | 30.131 s |
