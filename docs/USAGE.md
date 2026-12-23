# Runtime usage declaration

For the complete Level 1 usage declaration covering `deterministic`, `scripted_test_provider`, and live Ollama `qwen3.5:4b` runs (plus host constraints and budgets), see [submission/level-1/USAGE.md](../submission/level-1/USAGE.md).

## Offline dev baseline (7 bundles, `docs/usage.json`)

Measured with Python `3.13.12` on Windows using `python scripts/declaration.py` (engine + validation timing, excluding UI/SQLite/network). Provider **`mock`** · model **`local-rules-v1`** · playbook version **`496074d7afef`** · prompt **`planner-1.0`**. Zero external services or LLM calls; token totals, temperature, and seed are `null`.

| Bundle | Result | Domain | Tool calls | Rounds | Time (ms) |
| --- | --- | --- | ---: | ---: | ---: |
| `01-baseline` | `false_alarm` | `unknown` | 7 | 1 | 68 |
| `02-gap` | `inconclusive` | `unknown` | 7 | 1 | 51 |
| `03-capacity` | `real_incident` | `infrastructure_configuration` | 7 | 1 | 54 |
| `04-api` | `real_incident` | `api_dependency` | 7 | 1 | 53 |
| `05-access` | `real_incident` | `access_connectivity` | 7 | 1 | 55 |
| `06-schema` | `real_incident` | `schema_contract` | 9 | 2 | 93 |
| `07-ingestion` | `real_incident` | `data_pipeline` | 7 | 1 | 50 |

Total dev tool calls: **51**.

## Current default budgets (`apps/api/app/config.py`)

`{"seconds": 900.0, "calls": 12, "hypotheses": 4, "rounds": 4, "tokens": 4096, "model_calls": 12, "evidence_records": 200, "evidence_bytes": 24000, "model_timeout_seconds": 60.0}`

## Multi-round & live model notes

- **`agent-1.0` (`PROVIDER=openai`):** Sends bounded, redacted, non-flagged evidence excerpts inside untrusted-data delimiters, requests `temperature=0` and `response_format={"type": "json_object"}` (plus `reasoning_effort="none"` on local Ollama `:11434`), enforces HTTPS for non-local hosts, and sums `input_tokens` / `output_tokens` cumulatively across turns.
- **Scripted `h14-misleading-gateway` trace (`scripted_test_provider`):** `4` model calls, `2` rounds, `8` tool calls, `null` tokens (not a live LLM).
- **Live Ollama `qwen3.5:4b` (`0.40.11`, CPU-only):** Post-fix pre-warmed `h14` turn 1 succeeded (`prompt_bytes=2176`, `519`/`430` tok, `165.75s`, 3 model hypotheses, 7 tool calls, `model_calls=1`, `rounds_completed=1`); turn 2 (`868`/`478` tok, `193.56s`) failed strict `Query` extra keys; turn 3 timed out at remaining `45.91s` (`inconclusive` / `Model timeout`). Cloud tags returned HTTP `402`. Historical single-turn `planner-1.0` runs recorded `337/17` and `340/14` tokens.
