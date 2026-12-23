# Relay design

For the concise Level 1 submission edition (<= 4 printed pages), see [submission/level-1/DESIGN.md](../submission/level-1/DESIGN.md).

## Execution boundary

Relay advises a human reviewer. Its only persistent writes are to the local SQLite store (`PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=15000`). The Next.js `16.5.3` App Router console exports static assets (`apps/web/out/`) served by the same FastAPI process as the JSON API, security response headers middleware, and SSE event stream (`15s` keepalive + max-stream guard). An operator-configured **GET-only** Apache Airflow 2 `/api/v1/` adapter (`apps/api/app/airflow.py`) provides optional read-only snapshot intake (unit-tested with mocked HTTP only; no live Airflow server verified). There are no deployment, shell, database-write, trigger, or repository-write capabilities anywhere in the runtime.

## Ingestion and evidence

ZIP bytes are bounded before parsing (`8 MiB` upload, `100` entries, `2 MiB`/file, `12 MiB` expanded, `200×` ratio). `_read_bounded()` stream-decompresses entries to defeat falsified ZIP headers, `.git/logs/` bypasses are removed, `manifest.json` `sources` entries are type-validated, and `yaml.scan()` rejects tags/aliases before `safe_load()`. Entries are decoded in memory, never extracted. Only the redacted snapshot is persisted.

The closed registry (`tools.py:TOOLS`, `MappingProxyType`) maps 12 read-only operations to source kinds. `Bundle.read()` parses timestamps as UTC-aware datetimes so `"Z"` and `"+00:00"` order accurately. Each unique `(path, record)` receives a run-scoped ID (`EV-{run}-{seq:03}`). One run reads at most 40 records per kind (run 2: 80; later runs: 100). Dated observations outside `[anchor - 24h, anchor + 1h]` are excluded from scoring.

## Multi-round orchestration & contracts

`orchestrator.investigate()` supports three modes:

1. **Deterministic offline (`PROVIDER=mock`):** `Mock().plan()` over 9 YAML playbooks (`data/playbooks/domains.yaml`), iterative retrieval (<= 2 new source kinds per round), deterministic contradiction evaluation, and `validate_grounding()`.
2. **Legacy single-turn (`provider=`):** `Compatible.plan()` (`planner-1.0`) ranks playbook domains from aggregate numeric features only.
3. **Multi-round model-driven (`agent_provider=` or `PROVIDER=openai`, `agent-1.0`):** Uses strict Pydantic v2 contracts in `apps/api/app/agent_contracts.py` (`extra="forbid"`, `strict=True`): `ToolRequest`, `ModelHypothesis`, `InitialInvestigation`, `EvidenceAssessment`, `RoundAssessment`, `ModelDiagnosis`, and `ProposedRecommendation` (`status: Literal["proposed_not_applied"]`).
   - Round 0 reads `signal` and requests 2–`MAX_HYPOTHESES` competing hypotheses.
   - Rounds `1..MAX_ROUNDS` execute deduplicated read-only `TOOLS` requests, drop `flagged` records before building byte-capped untrusted-data prompt context, and apply revisions, abandonments (`status="abandoned"`), new hypotheses, and gaps.
   - Synthesis produces `ModelDiagnosis`, followed by deterministic corroboration/safety floors (downgrading uncorroborated or contradicted overclaims to `inconclusive`) and `analysis.validate_grounding_model()`.
   - `planner.py` enforces **HTTPS** for non-local `OPENAI_BASE_URL`, `trust_env=False`, `follow_redirects=False`, `256 KiB` response caps, cumulative token accounting, monotonic retry deadlines (skipping attempt 2 if `remaining <= 1.0s`), and sanitized `loc: msg` Pydantic retry feedback (never echoing untrusted input values).

## Grounding and confidence

Confidence is explicitly **heuristic — not statistically calibrated probability**. Deterministic scoring adds `0.18` per distinct supporting source (up to 3), `0.18` for observed failure, `0.22` for specific mechanism, and `0.10` for corroboration (ceiling `0.96`); contrary sources subtract `0.15` (up to `0.45`). Uncorroborated findings are capped at `0.45`; `likely` requires `>= 0.60` and a `>= 0.08` margin over competitors. Model-driven `strongly_supported`, `probable`, and `false_alarm` outcomes require **>= 2 distinct unflagged source file paths**, zero fabricated or `flagged` citations, zero support/contradict overlap, and exact store/trace/timestamp parity.

## Safety and review

Uploaded evidence, Airflow payloads, and model responses are untrusted. `safety.py` masks secrets/PII while preserving benign long snake_case/kebab-case DAG/component IDs (`BENIGN_IDENTIFIERS`, matching `airflow.canonical_component`). Records matching `INSTRUCTIONS` are flagged, excluded from scoring, omitted from model prompts, and rejected if cited.

Approval records a reviewer decision only (`changes_applied: Literal[False]`). An in-process `RLock` serializes review transitions; stale runs and duplicate decisions return `HTTP 409`. Restart marks interrupted runs for explicit retry.

## Limits

Single-user loopback service without authentication, RBAC, or rate limiting. Reviewer aliases are self-reported. SQLite is unencrypted. Regex redaction and injection detection are best-effort. Airflow is mocked-HTTP verified only. Local CPU-only `qwen3.5:4b` runs (`3.87 tok/s`) timed out safely at `120s` before completing multi-round synthesis. Synthetic evaluations do not establish unrestricted real-world performance.
