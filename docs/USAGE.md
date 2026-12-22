# Runtime usage declaration

Measured with Python 3.13.12 on Windows using the seven synthetic bundles. Run `python scripts/declaration.py` to regenerate [the machine-readable declaration](usage.json) and the sample packages and reports under `artifacts/samples`. These are investigation runtime measurements. They exclude development tools and builds.

Provider **mock** · model **local-rules-v1** · playbook version **496074d7afef** · prompt configuration **planner-1.0**.

The offline planner uses deterministic feature ordering. No external services or language model prompts were used in these runs. Token totals, temperature and seed are unavailable. The configured compatible provider uses the trusted PROMPT constant in apps/api/app/planner.py and numeric features. It requests temperature zero without a seed. Sampling and token accounting depend on provider support. Runtime model calls are documented in each package under usage.

Configured limits in seconds, calls, hypotheses, rounds and tokens are recorded below.

`{"seconds": 900.0, "calls": 12, "hypotheses": 4, "rounds": 4, "tokens": 4096}`

| Bundle | Result | Domain | Tool calls | Rounds | Time (ms) |
| --- | --- | --- | ---: | ---: | ---: |
| 01-baseline | false_alarm | unknown | 7 | 1 | 68 |
| 02-gap | inconclusive | unknown | 7 | 1 | 51 |
| 03-capacity | real_incident | infrastructure_configuration | 7 | 1 | 54 |
| 04-api | real_incident | api_dependency | 7 | 1 | 53 |
| 05-access | real_incident | access_connectivity | 7 | 1 | 55 |
| 06-schema | real_incident | schema_contract | 9 | 2 | 93 |
| 07-ingestion | real_incident | data_pipeline | 7 | 1 | 50 |

Total tool calls across the sample runs **51**. Timings cover the engine including validation. This script does not include the dashboard, SQLite event writes or network latency.
