# Relay — Runtime Usage Declaration

This declaration documents actual providers, models, prompt versions, token counts, tool calls, external services, budgets, and host constraints observed during Level 1 verification and evaluation. Development-time coding tools are excluded.

---

## Providers, Models & Prompt Versions

| Execution Mode | Provider | Configured / Returned Model | Prompt Version | External Services |
| --- | --- | --- | --- | --- |
| **`deterministic`** | `mock` | `local-rules-v1` / `null` | `planner-1.0` | None (100% offline) |
| **`scripted_test_provider`** | `scripted_test_provider` | `scripted-test-v1` / `null` | `agent-1.0` (test double) | None (injected in-process `AgentModel`; **not** a live LLM) |
| **`model_multi_round`** (live attempt) | `openai` | `qwen3.5:4b` / `qwen3.5:4b` (turn 1) | `agent-1.0` | `http://127.0.0.1:11434/v1` (local Ollama `0.40.11`, loopback) |
| Historical single-turn baseline (`artifacts/verified-*.json`) | `openai` | `qwen3.5:4b` / `qwen3.5:4b` | `planner-1.0` | `http://127.0.0.1:11434/v1` (local Ollama, single-turn plan only) |

Additional models present in local Ollama manifests (`deepseek-v4.1-flash:cloud`, `gemma4:31b-cloud`) returned HTTP `402` (usage credits required) when probed. `AZURE_OPENAI_API_KEY` was present in environment without an endpoint URL (not guessed).

---

## Measured Offline Dev Baseline (7 Bundles, `deterministic`)

Source: `docs/usage.json` (`playbook_version: 496074d7afef`, Python `3.13.12` on Windows, engine + validation timing):

| Bundle | Classification | Domain | Tool Calls | Rounds | Engine Time (ms) | Tokens |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `01-baseline` | `false_alarm` | `unknown` | 7 | 1 | 68 | `null` |
| `02-gap` | `inconclusive` | `unknown` | 7 | 1 | 51 | `null` |
| `03-capacity` | `real_incident` | `infrastructure_configuration` | 7 | 1 | 54 | `null` |
| `04-api` | `real_incident` | `api_dependency` | 7 | 1 | 53 | `null` |
| `05-access` | `real_incident` | `access_connectivity` | 7 | 1 | 55 | `null` |
| `06-schema` | `real_incident` | `schema_contract` | 9 | 2 | 93 | `null` |
| `07-ingestion` | `real_incident` | `data_pipeline` | 7 | 1 | 50 | `null` |

Total dev tool calls: **51** · Total model calls: **0** · Temperature / seed: `null` · External services: `[]`.

---

## Measured Scripted Multi-Round Trace (`h14-misleading-gateway`)

Source: `submission/level-1/traces/h14-misleading-gateway-package.json` (`scripted_test_provider`, **not** a live LLM):

- `mode`: `model_multi_round` · `provider`: `scripted_test_provider` · `model`: `scripted-test-v1`
- `model_calls`: **4** · `rounds_completed`: **2** · `tool_calls`: **8**
- `input_tokens` / `output_tokens`: `null` / `null` (no tokenizer/LLM used)
- `stop_reason`: `Evidence assessment stabilized across retrieved sources`

---

## Measured Live Ollama Tokens & Latency (`qwen3.5:4b`, `0.40.11`)

Source: `artifacts/live-verification-result.json` (post-fix run timestamp `2026-12-23T16:09:19Z` + earlier runs under `prior_runs_summary`):

| Run Type | Case | HTTP Turn | `prompt_tokens` | `completion_tokens` | Total Tokens | Latency | Result |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Post-fix pre-warmed `model_multi_round` | `h14-misleading-gateway` (`LIVE-H14-QWEN`) | Turn 1 (`generate_hypotheses`, `prompt_bytes=2176`) | **519** | **430** | **949** | **165.75 s** | Valid JSON; 3 model hypotheses, 7 tool calls (`model_calls=1`, `rounds_completed=1`) |
| Post-fix pre-warmed `model_multi_round` | `h14-misleading-gateway` (`LIVE-H14-QWEN`) | Turn 2 (`assess_evidence`, `prompt_bytes=3923`) | **868** | **478** | **1346** | **193.56 s** | Valid JSON rejected by strict `Query` (`extra="forbid"`: `metric`/`window`/`timeframe`) |
| Post-fix pre-warmed `model_multi_round` | `h14-misleading-gateway` (`LIVE-H14-QWEN`) | Turn 3 (retry) | `null` | `null` | `null` | `45.91 s` | Hit remaining deadline (`outcome="inconclusive"`, `stop_reason="Model timeout"`) |
| Earlier warm `model_multi_round` (pre-fix) | `h14-misleading-gateway` | Turn 1 (`reasoning_effort="none"`, `thinking=0`) | **700** | **273** | **973** | **103.24 s** | Clean `1173`-char JSON; retry timed out at `120.70 s` |
| Earlier warm `model_multi_round` (pre-fix) | `07-ingestion` | Turn 1 | `null` | `null` | `null` | `120.93 s` | `ReadTimeout` (queued behind single Ollama slot; stopped at `120.02 s`) |
| Historical single-turn `planner-1.0` (Windows) | `07-ingestion` (`INC-4157EC`) | 1 plan call | **337** | **17** | **354** | `54.904 s` | Validated single-turn plan (`7` tools, `1` round) |
| Historical single-turn `planner-1.0` (Docker) | `06-schema` (`INC-E0B8BA`) | 1 plan call | **340** | **14** | **354** | `30.131 s` | Validated single-turn plan (`9` tools, `2` rounds) |

Note: On the post-fix run, Relay's persisted package accurately recorded `model_calls: 1`, `rounds_completed: 1`, `input_tokens: 519`, `output_tokens: 430`, `tool_calls: 7`, `returned_model: "qwen3.5:4b"`, `outcome: "inconclusive"`, `stop_reason: "Model timeout"`. Turn 2's raw `868`/`478` tokens were not merged because the watchdog cancelled Turn 3 right at the `240s` boundary; a `1.0s` inner HTTP margin was added afterward.

---

## Default vs Verification Budgets (`apps/api/app/config.py`)

| Limit Key | Env Var | App Default | Live Ollama Verify Override |
| --- | --- | ---: | ---: |
| `seconds` | `MAX_SECONDS` | `900.0` | `300.0` |
| `calls` (tool calls) | `MAX_CALLS` | `12` | `10` |
| `hypotheses` | `MAX_HYPOTHESES` | `4` | `4` |
| `rounds` | `MAX_ROUNDS` | `4` | `4` |
| `tokens` | `MAX_TOKENS` | `4096` | `16384` |
| `model_calls` | `MAX_MODEL_CALLS` | `12` | `8` |
| `evidence_records` | `MAX_EVIDENCE_RECORDS` | `200` | `200` |
| `evidence_bytes` | `MAX_EVIDENCE_BYTES` | `24000` | `24000` |
| `model_timeout_seconds` | `MODEL_TIMEOUT_SECONDS` | `60.0` | `120.0` |

## External Services & Host Constraints

- **External network calls during offline eval/demo:** Zero (`PROVIDER=mock`).
- **Host hardware:** Intel Core `i5-1334U` CPU-only (iGPU disabled), `15.7 GiB` RAM (`1.4–3.5 GiB` free during live runs), `OLLAMA_CONTEXT_LENGTH=8192`, `OLLAMA_NUM_PARALLEL=1`.
- **Ollama throughput constraint:** Cold `qwen3.5:4b` + vision `mmproj` load took `107.65–116.78s` (with an initial OOM retry to `--no-mmproj-offload`); warm CPU generation ran at **`~3.87 tok/s`**. Completing a full 2–4 round `qwen3.5:4b` run on CPU alone would require ~5–15 minutes.
- **Sampling parameters:** `Compatible` requests `temperature=0`, `response_format={"type": "json_object"}`, no seed, and `reasoning_effort="none"` on local Ollama `:11434`.
- **Airflow:** Mocked `httpx.MockTransport` only; zero live Airflow requests made.
