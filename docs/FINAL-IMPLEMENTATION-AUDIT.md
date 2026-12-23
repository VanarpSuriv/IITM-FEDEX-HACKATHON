# Relay — Final Implementation Audit (Level 1)

> **Audit scope:** Strictly source-verified read-only audit of commit `c9bdc80` plus uncommitted working-tree changes in `c:\Users\manop\OneDrive\Desktop\College\IITM FedeX Hackathon`. Prior docs and status reports were checked directly against source code. No secret values are printed; `.env` is absent on disk.

---

## 1. Executive Summary

Relay is a well-structured local, read-only incident investigation console with genuine security hygiene (in-memory ZIP parsing, closed 12-tool read-only registry, strict Pydantic schemas, best-effort secret redaction, prompt-injection flagging, deterministic grounding checks, human-only approval gate with `changes_applied: Literal[False]`).

However, **four core gaps** block Level 1 completion:

1. **No genuine multi-round model-driven investigation yet.** `apps/api/app/agent_contracts.py` is unreferenced dead code (docstring explicitly notes it is not connected). Today's LLM integration (`apps/api/app/planner.py:Compatible.plan`) runs **once**, sees only aggregate numeric feature counts (no signal text or redacted evidence excerpts), and cannot select targeted tool queries, assess evidence, revise/abandon hypotheses, identify gaps, or author a final diagnosis. Furthermore, `apps/api/app/analysis.py:validate_grounding` (L443–L463) asserts exact equality against deterministic rule outputs, actively blocking any model-authored hypothesis or diagnosis.
2. **Uncommitted Airflow connector & security edge cases.** `apps/api/app/airflow.py` and four `/api/connectors/airflow/*` routes + intake tab exist uncommitted, with solid baseline guards (`GET`-only, `follow_redirects=False`, `trust_env=False`, 1 MiB cap, HTTPS for remote hosts), but have concrete bugs: `main.py:163` passes redacted `safe['dag_id']` into `intake.component` while `airflow.py:77` keeps unredacted `dag_id` in `record.component` (36+ char DAG IDs silently break scoping); no pagination; deprecated `-execution_date` ordering (Airflow 2.x only); explicit `run_id` fails if outside the 20 latest runs; `/logs/` omits `Accept: text/plain`; `airflow_health()` ignores response payload health fields; and no live Airflow server has been tested.
3. **Evaluation, submission, and PPTX gaps.** `scripts/evaluate_level1.py` only evaluates the 7 checked-in mock fixtures and overwrites a hand-edited holdout section in `submission/level-1/EVALUATION.md`. `scripts/evaluate_holdout.py` has only 3 tiny mock cases. `submission/level-1/traces/` contains 3 offline `mock` traces only (live Ollama traces live only in gitignored `artifacts/verified-*.json`). There is **no `.pptx` presentation, no deck generator, and `python-pptx` is not listed in `requirements.txt`**.
4. **Docs-vs-code drift & UI gaps.** `README.md`, `PROJECT_REPORT.md`, and `docs/DESIGN.md` still state no live connectors exist and claim HTTPS is enforced for `OPENAI_BASE_URL` (it is not). `apps/web/app/globals.css` does not style `<select>` inside forms (affecting the new Airflow tab). `apps/web/app/workspace.tsx` does not surface Airflow provenance, token usage, `returned_model`, `external_services`, or multi-round model assessment/gap events, and `EventSource.onerror` tight-loops without backoff.

---

## 2. Verified Directory Map & Git Status

### 2.1 Repository Structure

Excluding `.git`, `node_modules`, `.next`, `__pycache__`, `.venv`, `build`, `dist`, `coverage`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, and `apps/web/out` (noted separately below):

```text
.
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── PROJECT_REPORT.md                     [untracked]
├── README.md
├── Relay-Hackathon.zip                   [726,746 B, 170 entries — stale pre-edit archive]
├── Relay-MVP.zip                         [714,653 B, 165 entries — stale pre-edit archive]
├── compose.ollama.yml
├── docker-compose.yml
├── requirements.txt
├── start.py
├── .ui-craft/
│   ├── brief.md
│   └── tokens.md
├── apps/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── app/
│   │   │   ├── __init__.py
│   │   │   ├── agent_contracts.py        [untracked — not wired]
│   │   │   ├── airflow.py                [untracked — wired in main.py]
│   │   │   ├── analysis.py
│   │   │   ├── bundle.py
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── main.py                   [modified]
│   │   │   ├── orchestrator.py
│   │   │   ├── planner.py
│   │   │   ├── report.py
│   │   │   ├── safety.py
│   │   │   ├── schemas.py
│   │   │   └── tools.py
│   │   └── tests/
│   │       ├── test_agent_contracts.py   [untracked — 3 test funcs]
│   │       ├── test_airflow.py           [untracked — 5 test funcs]
│   │       └── test_relay.py             [17 test funcs, parametrized]
│   └── web/
│       ├── next-env.d.ts
│       ├── next.config.mjs               (output: "export")
│       ├── package-lock.json
│       ├── package.json
│       ├── playwright.config.ts
│       ├── postcss.config.mjs
│       ├── tsconfig.json
│       ├── tsconfig.tsbuildinfo          [gitignored]
│       ├── app/
│       │   ├── globals.css
│       │   ├── icon.svg
│       │   ├── intake.tsx                [modified — adds Airflow tab]
│       │   ├── layout.tsx
│       │   ├── page.tsx
│       │   ├── shared.tsx
│       │   └── workspace.tsx
│       ├── out/                          [tracked static export — modified/rebuilt]
│       ├── test-results/                 [gitignored Playwright PNGs]
│       └── tests/
│           └── workflow.spec.ts
├── artifacts/                            [gitignored local state & prior outputs]
│   ├── relay.db, browser/relay.db, check/relay.db, local-test/relay.db, qa/relay.db, qwen/relay.db
│   ├── bundles/01-baseline.zip .. 07-ingestion.zip
│   ├── samples/01-baseline.{json,md} .. 07-ingestion.{json,md}
│   ├── verified-INC-4157EC.json          [Windows Ollama qwen3.5:4b, single-turn plan]
│   └── verified-INC-E0B8BA.json          [Docker Ollama qwen3.5:4b, single-turn plan]
├── data/
│   ├── demo-incidents/
│   │   ├── 01-baseline/                  (route_index, 2026-12-14T10:15:00Z)
│   │   ├── 02-gap/                       (scan_view, 2026-12-14T10:15:00Z)
│   │   ├── 03-capacity/                  (manifest_index, 2026-12-14T10:15:00Z)
│   │   ├── 04-api/                       (tracking_feed, 2026-12-14T10:15:00Z)
│   │   ├── 05-access/                    (dispatch_queue, 2026-12-14T10:15:00Z)
│   │   ├── 06-schema/                    (delivery_summary, + repository/commits.jsonl, schemas/contract.json)
│   │   └── 07-ingestion/                 (fulfillment_view, + history/previous_incidents.json, logs/worker.log)
│   └── playbooks/
│       └── domains.yaml                  (9 failure-domain playbooks)
├── docs/
│   ├── DEMO.md
│   ├── DESIGN.md
│   ├── FAILURE-CLASS-GUIDE.md
│   ├── IMPLEMENTATION-AUDIT.md           [untracked]
│   ├── LIVE-VERIFICATION.md
│   ├── USAGE.md
│   └── usage.json
├── scripts/
│   ├── declaration.py
│   ├── evaluate_holdout.py               [untracked]
│   ├── evaluate_level1.py                [untracked]
│   ├── examples.py
│   ├── export_submission_traces.py       [untracked]
│   └── verify_model.py
└── submission/
    └── level-1/                          [untracked]
        ├── EVALUATION.md                 (1,580 B)
        ├── README.md                     (2,267 B)
        ├── evaluation.json               (2,974 B)
        ├── holdout-results.json          (1,805 B)
        └── traces/
            ├── 01-baseline-{package.json,report.md,trace.json}
            ├── 02-gap-{package.json,report.md,trace.json}
            └── 07-ingestion-{package.json,report.md,trace.json}
```

### 2.2 Git State & Uncommitted Work to Preserve

- **Latest commit:** `c9bdc80 Initial commit: Relay incident intelligence console`
- **Diff stat (14 tracked files changed, +86 / −18):**
  - `apps/api/app/main.py` (+56): adds `AirflowIntake` and 4 routes (`/api/connectors/airflow/health`, `/dags`, `/dags/{dag_id}/runs`, `/incidents`).
  - `apps/web/app/intake.tsx` (+20 / −3): adds 4th `"Airflow"` tab and form calling the 4 endpoints.
  - `apps/web/out/` (12 tracked files updated/deleted from rebuilding static export after `intake.tsx` change): `404.html`, `__next.__PAGE__.txt`, `__next._tree.txt`, `_not-found.html`, `_not-found.txt`, `_not-found/__next._not-found/__PAGE__.txt`, `_not-found/__next._tree.txt`, `index.html`, `index.txt`, and deleted old hashed chunks under `_next/static/PWm_kVM5eFpcy9w66fWrt/` and `chunks/app/page-7425817a25519536.js`.
- **Untracked files to preserve:**
  - `PROJECT_REPORT.md`
  - `apps/api/app/agent_contracts.py`
  - `apps/api/app/airflow.py`
  - `apps/api/tests/test_agent_contracts.py`
  - `apps/api/tests/test_airflow.py`
  - `apps/web/out/_next/static/TYgLhMMG8ru-ZR4K7OUb0/`
  - `apps/web/out/_next/static/chunks/app/page-9626aff5d34a9eaa.js`
  - `docs/IMPLEMENTATION-AUDIT.md`
  - `scripts/evaluate_holdout.py`
  - `scripts/evaluate_level1.py`
  - `scripts/export_submission_traces.py`
  - `submission/` (all 13 files)
- **Environment file status:** `.env` does **not** exist in repo root. `.env.example` defines key names: `PROVIDER`, `MODEL`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MAX_SECONDS`, `MAX_ROUNDS`, `MAX_CALLS`, `MAX_HYPOTHESES`, `MAX_TOKENS`, `SEED_DEMOS`. Additional runtime env vars referenced in code (missing from `.env.example`): `RELAY_STORE`, `PORT`, `AIRFLOW_BASE_URL`, `AIRFLOW_TOKEN`, `RELAY_URL`, `BROWSER_CHANNEL`.

---

## 3. Verified Backend Execution Flow

| Step | File & Function (Line Range) | Verified Behavior |
| --- | --- | --- |
| Config loading | `apps/api/app/config.py:1-31` | Loads `.env` via `load_dotenv(ROOT / ".env")`. `PROVIDER` restricted to `{"mock", "openai"}`. `MODEL` defaults to `"local-rules-v1"` (mock) or `OPENAI_MODEL`/`"gpt-4o-mini"` (reads `MODEL`). `PROMPT_VERSION = "planner-1.0"`. `Limits` defaults: `seconds=900, calls=12, hypotheses=4, rounds=4, tokens=4096`. |
| API startup & seeding | `apps/api/app/main.py:67-79` | Calls `db.initialize()` (marks any `"running"` rows `"interrupted"`). Seeds 7 demo investigations **only** when `SEED_DEMOS=="true"`, `PROVIDER=="mock"`, and DB is empty. |
| Intake — ZIP upload | `main.py:182-227` → `bundle.py:unpack` (L35–L81), `parse` (L149–L278), `signal_record` (L281–L294) | Streams up to `MAX_UPLOAD + 65536` (8 MiB + 64 KiB). Parses ZIP in memory; checks entry count (100), path traversal/Windows reserved names/symlinks/encryption/compression method, `file_size` (2 MiB), `total` (12 MiB), ratio (200), UTF-8, YAML anchors/aliases/tags, CSV strict headers/columns, record cap (12,000), record size (16,000 chars). Applies `safety.clean` and sets `flagged=bool(INSTRUCTIONS.search(content))`. |
| Intake — Demo / Signal | `main.py:24-35`, `167-180` | Demo loads files from `data/demo-incidents/<key>` (skipping symlinks) via `bundle.parse`. Manual signal runs `clean()` and parses ISO timestamp. |
| Intake — Airflow | `main.py:115-166` → `airflow.py:settings/read/snapshot` (L18–L107) | Operator-configured `AIRFLOW_BASE_URL` + optional `AIRFLOW_TOKEN`. GET-only, `follow_redirects=False`, `trust_env=False`, 10s timeout, 1 MiB/response cap. Fetches DAG metadata, 20 DAG runs, up to 50 task instances for first 3 runs, logs (100 lines x 4000 chars) for up to 3 failed tasks per run. Calls `safety.clean` and flags `INSTRUCTIONS`. |
| Persistence | `database.py:1-142` | SQLite at `STORE/relay.db` (`check_same_thread=False`, `timeout=15`). Two tables: `incidents` and `runs`. `lock = RLock()` serializes transitions in-process only. `progress()` rewrites full `trace` JSON list on every event. |
| Job launch & SSE | `main.py:44-64`, `273-318` | `POST /api/incidents/{id}/investigate` spawns FastAPI `BackgroundTasks` running `worker(id, run)`. `GET .../stream?run=N` polls `db.lookup` every `0.1s` and emits `data: <Event>\n\n` then `event: done`. |
| Orchestration | `orchestrator.py:investigate` (L29–L234) | Uses `Registry(Bundle(records), run)`. Fetches `signal`, then `logs`, `runs`, `metrics`, `dependencies`. Computes `features(current())`. Calls `Mock().plan(...)` then optionally `Compatible().plan(...)` once via `ThreadPoolExecutor(max_workers=3)` with timeout. Opens up to `limits.hypotheses` playbook hypotheses. Loops up to `limits.rounds`, fetching ≤2 remaining source kinds per round, optionally retiring weakest hypothesis if an outsider playbook has mechanism match and strictly higher score, calling deterministic `evaluate(h, rows)`. Stops on budget exhaustion, no remaining sources, or single supported hypothesis ≥0.80 with all its playbook sources read (`run == 1`). |
| Tools & Registry | `tools.py:1-108` | `TOOLS` is a `MappingProxyType` of 12 read-only operations mapped to `Kind`. `Bundle.read()` filters by `component`, `start`, `end`, `keywords`, sorts by `near` or recency. `Registry.invoke()` validates membership in `TOOLS`, verifies `r.kind == TOOLS[tool]`, deduplicates by `(path, record)`, assigns `EV-{run}-{seq:03}`, and traps exceptions into `Result.error`. |
| AI Providers | `planner.py:55-134` | `Mock`: orders domains by `features[k]["score"]`. `Compatible`: POSTs `/chat/completions` with `PROMPT` + JSON `{"domains": features, "sources": available}` (no raw text/evidence/signal). `temperature=0`, `max_tokens=min(512, tokens - bytes - 128)`, `response_format={"type": "json_object"}`. Strips `Authorization` and adds `reasoning_effort="none"` for `localhost`/`127.0.0.1`/`host.docker.internal` on port `11434`. Validates `Plan` JSON against supplied domains/sources; overwrites `input_tokens`/`output_tokens` instead of summing. |
| Analysis & Grounding | `analysis.py:1-463` | `scope()` drops `flagged` records, keeps dated `OBS|CONTEXT` in `[anchor-24h, anchor+1h]`, keeps components reachable in dependency graph. `evaluate()` uses playbook regexes (`match`, `mechanism`, `counter`), numeric `threshold_breach()`, `schema_delta()`. `summarize()` derives `Detection`, `Dependencies`, `Diagnosis`, `Recommendation` with heuristic confidence (cap `0.45` if uncorroborated, `0.96` ceiling, `0.60` likely bar, `0.08` tie gap). `validate_grounding()` recomputes **exact equality** for hypotheses, descriptions, detection, deps, diagnosis, recommendation, and timeline. |
| Package validation | `schemas.py:214-252` | `Package.check_refs` verifies unique evidence IDs, all citation refs exist in `investigation.evidence`, and `status=="likely"` has ≥2 distinct unflagged `path`s. `Approval.changes_applied` is `Literal[False]`. |
| Reports & Review | `report.py:1-66`, `main.py:320-386` | Markdown derived on demand from persisted `Package` JSON via `report()`. Review endpoints (`/approve`, `/reject`, `/request-investigation`) enforce `state=="pending_approval"` and `data.run == row["run"]` (409 on conflict). `request-investigation` atomically stores prior package and starts `run+1` (higher per-kind `limit=min(100, 40*run)`). No execution endpoints exist. |

---

## 4. Fact-Checked Matrix & Docs-vs-Code Mismatches

### 4.1 Feature Verification Matrix

| Feature | Source Exists | Wired in Runtime | Tested | Verified Gaps / Notes |
| --- | :---: | :---: | :---: | --- |
| FastAPI single-origin API + static UI | Yes (`main.py`) | Yes | Yes (`test_relay.py`, Playwright) | No auth, no rate limits, no security headers; `RLock` single-process only. |
| In-memory ZIP ingestion & strict parsing | Yes (`bundle.py`) | Yes | Yes (`test_relay.py`) | Relies on ZIP header `file_size`/`compress_size` before `z.read`; `.git/logs/` bypasses ext check; manifest `sources` entry types unchecked. |
| 12 read-only registered tools (`TOOLS`) | Yes (`tools.py`) | Yes | Yes (`test_relay.py`) | `Bundle.read()` compares ISO timestamps as strings (`"+00:00"` vs `"Z"` mismatch risk). |
| Secret redaction & prompt-injection flagging | Yes (`safety.py`) | Yes | Yes (`test_relay.py`) | Best-effort regex; 36-char token rule mutates long component/DAG IDs into `[REDACTED]`; `INSTRUCTIONS` misses paraphrased/encoded injections. |
| 9 YAML failure-domain playbooks | Yes (`data/playbooks/domains.yaml`) | Yes (`planner.py`) | Yes (`test_relay.py`) | Covers 9 fixed domains + `unknown`; deterministic regex rules only. |
| Single-turn LLM planner (`Compatible.plan`) | Yes (`planner.py`) | Yes (`orchestrator.py`) | Yes (mocked HTTP in `test_relay.py` + 2 prior Ollama runs in `artifacts/verified-*.json`) | Sends aggregate counts only; no HTTPS enforcement; `trust_env=True`; overwrites token counts; `pool` thread leak on timeout; no response-size limit. |
| Multi-round model-driven contracts | Yes (`agent_contracts.py`, untracked) | **No** | Partial (`test_agent_contracts.py`, 3 tests) | Unconnected dead code; incompatible with `schemas.Hypothesis`/`Diagnosis`/`Usage` and blocked by `analysis.validate_grounding()`. |
| Deterministic grounding & heuristic confidence | Yes (`analysis.py`, `schemas.py`) | Yes | Yes (`test_relay.py`) | Blocks model-authored hypotheses/diagnosis; `distinct(pos)` requires ≤1 component (misses cross-component root cause); `schema_delta()` ignores added keys. |
| Human approval gate (`changes_applied: False`) | Yes (`main.py`, `schemas.py`) | Yes | Yes (`test_relay.py`, Playwright) | Self-reported reviewer alias; no authentication. |
| SSE live trace + historical run exports | Yes (`main.py`, `report.py`) | Yes | Yes (`test_relay.py`, Playwright) | `workspace.tsx` `onerror` tight-loops; no `Last-Event-ID` resume or heartbeat; `progress()` rewrites full trace JSON each event. |
| Airflow read-only connector (API + UI) | Yes (`airflow.py`, `main.py`, `intake.tsx`, uncommitted) | Yes | Unit-only (`test_airflow.py`, 5 mocked tests) | No live Airflow test; redacted `dag_id` mismatch bug; no pagination; `-execution_date` Airflow v2-only; `health` payload unchecked; `Accept: text/plain` missing on logs; unstyled `<select>` in `globals.css`. |
| Frontend console (`apps/web/`) | Yes (`apps/web/app/*`) | Yes (`apps/web/out/` built) | Yes (`workflow.spec.ts`, 3 specs; no Airflow spec) | Missing `<select>` CSS; missing token/`returned_model`/`external_services`/`limits` display; missing Airflow provenance UI; missing multi-round assessment/gap UI. |
| Docker & Ollama Compose | Yes (`Dockerfile`, `docker-compose.yml`, `compose.ollama.yml`) | Yes | Prior runs cited in docs (needs fresh check by `env-check`) | `compose.ollama.yml` hardcodes `qwen3.5:4b`; `Dockerfile` omits `scripts/`, `docs/`, `submission/`, `tests/`. |
| Evaluation harness & holdouts | Yes (`scripts/evaluate_level1.py`, `evaluate_holdout.py`, untracked) | CLI only | No automated test | Only 7 dev fixtures + 3 tiny mock holdouts; no semantic root-cause, FPR/FNR, citation completeness, calibration, adversarial, Airflow, or live-model metrics. |
| Submission traces & package | Yes (`submission/level-1/`, untracked) | Static files | No | Only 3 offline `mock` traces; no live-model trace inside `submission/level-1/`; stale root `Relay-*.zip`. |
| Presentation deck (`.pptx`) | **No** | No | No | Zero `.pptx`, zero generator script, `python-pptx` not in `requirements.txt`. |

### 4.2 Verified Docs-vs-Code Mismatches

1. **`PROJECT_REPORT.md` vs runtime:** States *"Live production connectors are not included"* and *"48 backend tests"* — predates uncommitted `airflow.py`, `test_airflow.py` (5 test funcs), and `test_agent_contracts.py` (3 test funcs), alongside `test_relay.py` (17 test funcs, parametrized).
2. **`README.md` vs runtime:** States *"No live cloud or source-control service is connected"* and omits Airflow connector, `agent_contracts.py`, `evaluate_level1.py`, `evaluate_holdout.py`, `export_submission_traces.py`, and `submission/level-1/`.
3. **`docs/DESIGN.md` vs runtime:** States *"Live integrations require a separate read-only adapter"* and does not mention `airflow.py` or `agent_contracts.py`.
4. **`README.md` / `PROJECT_REPORT.md` vs `planner.py`:** Docs require *"a trusted HTTPS service"* for `PROVIDER=openai`, but `planner.py:90-108` never enforces `https://` for non-local `OPENAI_BASE_URL`.
5. **`scripts/evaluate_level1.py` vs `submission/level-1/EVALUATION.md`:** `EVALUATION.md` lines 9–11 contain a hand-edited `## Small synthetic holdout` section that `evaluate_level1.py:45-48` does **not** emit — re-running the script silently erases that section.
6. **`docs/LIVE-VERIFICATION.md` vs multi-round target:** Verified Qwen 3.5 4B artifacts (`artifacts/verified-INC-4157EC.json`, `artifacts/verified-INC-E0B8BA.json`) are genuinely valid single-turn `planner-1.0` runs (`input_tokens: 337/340`, `output_tokens: 17/14`, `Validated model plan`), **not** iterative multi-round model-driven evidence assessments.
7. **`docs/USAGE.md` / `docs/usage.json`:** Measure offline `mock` runs only (`playbook_version: 496074d7afef`) and predate uncommitted modules.
8. **`airflow.py` vs Airflow versions:** Docstring and `submission/level-1/README.md` target Airflow 2 (`/api/v1/`); Airflow 3 uses `/api/v2/`.
9. **`apps/web/out/` tracking vs edits:** `apps/web/out/` is tracked in git and currently dirty (`M`/`D`/`??`) from rebuilding `intake.tsx`; `start.py:49` only triggers rebuild if `out/index.html` is missing or `--build` is passed (does **not** check `apps/web/app/*.{tsx,css}` mtimes!).

---

## 5. `agent_contracts.py` Analysis & Multi-Round Integration Design

### 5.1 Current Contracts & Exact Deficiencies

File: `apps/api/app/agent_contracts.py` (72 lines; docstring notes unconnected).

| Contract | Fields & Constraints | Validators / Rejection | Exact Gaps vs Runtime & Multi-Round Goals |
| --- | --- | --- | --- |
| `ModelHypothesis(Strict)` (L10–L24) | `id` (1..40), `description` (1..500), `mechanism` (1..500), `component` (max 160), `evidence_needed` (1..8 strs), `tools` (1..8 strs), `rationale` (1..500) | `allowed_tools`: rejects any tool not in `TOOLS.keys()`. | No `domain` (optional/custom needed for `schemas.Hypothesis`), no inner string max-lengths on lists, no `id` regex, no budget check against `limits.hypotheses`. |
| `InitialInvestigation(Strict)` (L27–L34) | `hypotheses` (2..8 `ModelHypothesis`) | `unique_ids`: rejects duplicate `h.id`. | Does not validate `len(hypotheses) <= limits.hypotheses` or handle single-signal sparse cases gracefully (or still require ≥2 competing hypotheses). |
| `EvidenceAssessment(Strict)` (L37–L54) | `hypothesis_id` (1..40), `supporting` (≤100), `contradicting` (≤100), `unresolved` (≤8), `next_tools` (≤8), `continue_investigation: bool` | `validate_context(hypothesis_ids, evidence_ids)`: rejects unknown `hypothesis_id`, unknown evidence IDs, `supporting ∩ contradicting`, unregistered `next_tools`. | Cannot express **revision**, **abandonment**, **new competing hypothesis**, **status**, **confidence**, or **reasoning summary**; `next_tools` lacks typed `Query` parameters; does **not** reject `flagged` (prompt-injection) evidence IDs; models only 1 hypothesis instead of a round-level batch. |
| `ModelDiagnosis(Strict)` (L57–L72) | `status: Literal["strongly_supported", "probable", "inconclusive"]`, `root_cause` (max 1000), `supporting` (≤100), `contradicting` (≤100), `missing` (≤20) | `validate_context(evidence_ids)`: rejects unknown evidence IDs, `supporting ∩ contradicting`, non-inconclusive with empty `supporting`. | Status vocabulary mismatches `schemas.Diagnosis.status` (`"likely" \| "inconclusive" \| "false_alarm"` — missing `false_alarm`); lacks `causal_chain`, `affected_component`, `alternative_explanations`, `confidence_basis`, `recommendation`; does **not** enforce ≥2 distinct unflagged paths for non-inconclusive, non-empty `root_cause`, or exclusion of `flagged` evidence IDs. |

`apps/api/tests/test_agent_contracts.py` (24 lines, 3 tests) tests only: unregistered tool, fabricated evidence ID in `EvidenceAssessment`, and empty supporting evidence in `ModelDiagnosis`. Missing tests: `InitialInvestigation` min length / duplicate IDs, overlapping supporting/contradicting, unknown `hypothesis_id`, unregistered `next_tools`, `extra="forbid"`, `strict=True`, `strongly_supported` with empty supporting, conflicting `ModelDiagnosis` evidence, and `flagged` evidence rejection.

### 5.2 Blockers in Existing Orchestrator & Grounding

1. **`analysis.py:validate_grounding` (L443–L463):** Re-runs deterministic `evaluate()` and `summarize()` and requires exact equality (`==`) for hypotheses, descriptions (`BOOKS[h.domain].description`), detection, deps, diagnosis, recommendation, and timeline. Must be split into:
   - `validate_grounding_deterministic(...)` (current behavior for `mock` / fallback mode), and
   - `validate_grounding_model(...)` (for model-driven packages: verifies `evidence` matches `Registry.store`, `TOOLS[e.tool] == e.kind`, every cited ID exists, **zero `flagged` IDs cited in diagnosis/hypotheses/causal_chain/recommendation**, no evidence ID both supports and contradicts the same hypothesis, `likely` / `strongly_supported` / `probable` requires ≥2 distinct unflagged paths/sources — optionally verified cross-kind — and deterministic `dependencies` + `timeline` derived directly from `scope()`).
2. **`schemas.py`:**
   - `Hypothesis` (L75–L84): needs optional/extended fields (`origin: Literal["playbook", "model"] = "playbook"`, `mechanism: str | None = None`, `rationale: str | None = None`, `status` adding `"abandoned"` or keeping `"unresolved" | "supported" | "contradicted" | "abandoned"` with default-safe frontend display).
   - `Usage` (L193–L211): needs cumulative token counting (`input_tokens` and `output_tokens` summed across turns rather than overwritten), deduplicated `external_services`, `mode` (e.g. `"deterministic" | "model_multi_round" | "model_fallback"`), `model_calls: int = 0`, `fallback_count: int = 0`.
   - `Event` (L178–L190): `stage` already supports `"observe" | "detect" | "investigate" | "diagnose" | "recommend" | "approval" | "error"`. Optional structured `assessments` or concise safe `detail` keeps SSE/audit clean without leaking raw model chain-of-thought.
3. **`planner.py`:**
   - `Compatible.plan()` sends aggregate counts only. To perform genuine hypothesis generation, evidence assessment, gap identification, and final diagnosis, **new turn methods** must receive a bounded, redacted, non-flagged evidence window delimited as untrusted data (explicit privacy boundary update — opt-in via `PROVIDER=openai`, zero raw secrets, `flagged` records omitted before prompt construction).
   - `Compatible` needs: cumulative token budget accounting against `limits.tokens`, HTTPS enforcement for non-local `OPENAI_BASE_URL` (supporting `::1` too), `trust_env=False`, response-size cap, per-call timeout bounded by remaining deadline, JSON extraction/validation without swallowing error context, and a fresh `httpx.Client` or explicit cancellation/daemon thread behavior so hung sockets don't starve a 3-worker global pool.
4. **`orchestrator.py`:**
   - Hardcodes module globals `PROVIDER`/`MODEL` inside `Usage(...)` (L34–L35) instead of accepting explicit provider config.
   - Needs clean mode switch:
     - `PROVIDER=mock` (or fallback when model unavailable): existing deterministic pipeline (preserving all existing 7 demo & offline test guarantees).
     - `PROVIDER=openai` (or injected multi-round provider): genuine **multi-round model-driven loop**:
       1. **Observe & Initial Snapshot**: fetch `signal` + initial available telemetry (`logs`, `runs`, `metrics`, `dependencies` — bounded by `limits.calls`).
       2. **Hypothesis Generation (`InitialInvestigation`)**: model reads redacted signal + compact redacted initial snapshot summary + available read-only tool catalog (`TOOLS` + available kinds) → returns 2..`limits.hypotheses` competing hypotheses with mechanism, component, `evidence_needed`, `tools`, `rationale`. Validate schema + registered tools + `limits.hypotheses`. Log to audit trace.
       3. **Iterative Investigation Loop (up to `limits.rounds`)**:
          - Execute validated read-only `ToolRequest`s (`tool` in `TOOLS`, validated `Query` with normalized ISO bounds) via `Registry.invoke()` within `limits.calls` and `limits.seconds`.
          - Redact/flag check; drop `flagged` records before building model prompt context.
          - **Evidence Assessment & Gap ID (`RoundAssessment`)**: model returns per-hypothesis `EvidenceAssessment` (supporting, contradicting, unresolved, status including `abandoned`/`revised`, reasoning summary, `next_requests` with typed `Query` or `next_tools`, `continue_investigation`), optional `revised_hypotheses` / `new_hypotheses`, and explicit `gaps`. Validate every ID against `registry.store` minus `flagged`, reject overlapping support/contradict, reject unregistered tools, enforce `limits.hypotheses` & `limits.tokens`.
          - Stop when model sets `continue_investigation=False`, no remaining gaps/tools, or budget exhausted (`calls`, `rounds`, `seconds`, `tokens`).
       4. **Final Diagnosis (`ModelDiagnosis` + recommendation mapping)**: model produces `status` (`strongly_supported | probable | inconclusive | false_alarm`), `root_cause`, `supporting`, `contradicting`, `missing`, `causal_chain`, `affected_component`, `alternative_explanations`, and optional recommendation fields (`proposed_change`, `risk`, `validation_plan`, `rollback_plan` — always forced to `status="proposed_not_applied"`).
       5. **Deterministic Validation & Guardrails**: validate all IDs exist & are unflagged, enforce corroboration floor (≥2 distinct unflagged sources for non-inconclusive; downgrade to `inconclusive` + explicit gap if uncorroborated rather than trusting model overclaim!), compute transparent confidence ceiling consistent with corroboration/contradictions (or map `strongly_supported`/`probable`/`inconclusive` deterministically so confidence cannot exceed uncorroborated cap), force `approval = Approval()` (`pending_approval`, `changes_applied=False`), record `stop_reason` and cumulative `Usage`.
       6. **Graceful Bounded Fallback**: if a model turn fails schema validation/timeout/budget, retry at most once on malformed JSON (within token/time budget) or fall back explicitly to deterministic mode with an audit event and `gaps` entry (never silently hiding fallback).

---

## 6. Categorized Gap Lists

### 6.1 Security & Safety Gaps

- **`apps/api/app/safety.py:23`** — Generic 36-char regex `\b[A-Za-z0-9_+/=-]{36,}\b` matches long benign identifiers (e.g., Airflow DAG IDs, component names, UUID-like slugs without separators or long snake_case names) and replaces them with `[REDACTED]`. In `main.py:163`, this corrupts `intake.component` while `airflow.py:77` keeps the raw `dag_id` in `record.component`, breaking scoping.
- **`apps/api/app/safety.py:25-27`** — `INSTRUCTIONS` regex detects only limited English phrases; misses indirect/paraphrased/encoded prompt injections. Defense-in-depth relies on closed read-only tools, strict schemas, data delimiters, and grounding validators.
- **`apps/api/app/bundle.py:67`** — `".git/logs/" not in path` bypasses the `TYPES` extension allowlist (e.g., `.git/logs/payload.exe`).
- **`apps/api/app/bundle.py:74-80`** — Checks `info.file_size` / `info.compress_size` from ZIP headers before calling `z.read(info)`; crafted ZIPs with falsified header sizes can bypass decompression limits unless read incrementally with a byte cap.
- **`apps/api/app/bundle.py:179-185`** — `manifest.json` `sources` list/entry types are not validated before indexing `src["path"]` / `src["kind"]`.
- **`apps/api/app/planner.py:90-108`** — Missing HTTPS enforcement for non-local `OPENAI_BASE_URL` (contradicts docs); missing IPv6 loopback `::1` handling; `trust_env=True` default (unlike `airflow.py`); no response body byte cap; `ThreadPoolExecutor(max_workers=3)` in `orchestrator.py:26` leaks worker threads when timed-out `httpx.post` calls continue waiting.
- **`apps/api/app/tools.py:49-52`** — String comparison `r.timestamp < q.start` / `> q.end` can misorder `"Z"` vs `"+00:00"`.
- **`apps/api/app/main.py`** — Unauthenticated loopback service (documented), no security headers (`X-Content-Type-Options`, `X-Frame-Options`/CSP), no upload/investigate rate limits, no explicit `413`/stream timeout guard on SSE.

### 6.2 Airflow Integration Gaps

- **`apps/api/app/main.py:163` vs `airflow.py:77`** — Redaction mismatch between `intake.component` (`safe['dag_id']`) and `record.component` (`dag_id`).
- **`apps/api/app/main.py:124-126`** — `airflow_health()` discards JSON payload; does not verify `metadatabase`/`scheduler` health statuses.
- **`apps/api/app/main.py:131-154`** — No pagination (`offset`) for `dags` (hard cap 100) or `dagRuns` (hard cap 20). `airflow_runs()` omits `quote(dag_id, safe='')` (minor consistency gap; regex restricts chars) and uses deprecated `-execution_date` (Airflow 2.x; Airflow 3 uses `/api/v2`).
- **`apps/api/app/main.py:157-166`** — Maps all `AirflowError`s to HTTP `503`, even invalid `dag_id` (`422`) or missing `run_id` (`404`/`422`).
- **`apps/api/app/airflow.py:66-70`** — Explicit `run_id` fails if not among the 20 most recent DAG runs instead of fetching `dags/{dag}/dagRuns/{quote(run_id)}` directly.
- **`apps/api/app/airflow.py:101`** — Log fetch omits `Accept: text/plain` header; Airflow v1 may return JSON-wrapped content instead of plain text lines.
- **`apps/api/app/airflow.py:73-74`** — Any single redacted record >16,000 chars aborts the entire `snapshot()` instead of truncating with a gap notice.
- **`apps/api/app/airflow.py:25`** — Allows HTTP only for `localhost`/`127.0.0.1`/`host.docker.internal` (omits `::1`).
- **`apps/api/app/airflow.py` (testing)** — Zero live Airflow verification; only 5 mocked unit tests in `test_airflow.py`. No Airflow connector Playwright test.
- **`apps/api/app/airflow.py` (records)** — Emits `metadata`, `runs`, and `logs` only; no upstream/downstream task dependency edges extracted from DAG task definitions (Airflow `/tasks` endpoint would give real `dependencies`!).

### 6.3 Evaluation & Benchmarks Gaps

- **`scripts/evaluate_level1.py`** — Covers only the 7 checked-in fixtures, `mock` only; **overwrites** `submission/level-1/EVALUATION.md`, deleting the hand-edited `## Small synthetic holdout` section.
- **`scripts/evaluate_holdout.py`** — Only 3 tiny synthetic cases, hardcoded `PROVIDER='mock'`.
- **Missing evaluation dimensions:**
  - Larger independent unseen corpus covering all 9 failure domains + mixed/ambiguous + false alarms + inconclusive + cross-component root cause + late-change confounders + untimed logs + schema additions/changes + Airflow snapshots.
  - Adversarial prompt-injection & secret-leakage evaluation cases.
  - Semantic root-cause scoring (beyond single token match), false-positive/false-negative rates, citation precision/completeness, tool-selection relevance, confidence calibration (e.g., Brier score / ECE / reliability bins).
  - Live-model (`PROVIDER=openai` / Ollama) vs `mock` comparison runner (gracefully recording skipped when no live provider is configured).

### 6.4 Frontend (`apps/web/`) Gaps

- **`apps/web/app/globals.css:739`, `1173`** — `form input, textarea` omits `select`; Airflow `<select>` dropdowns in `intake.tsx` lack form borders/padding/width and mobile 16px font sizing.
- **`apps/web/app/intake.tsx:156-164`** — Airflow tab lacks clear empty/error handling when DAG load fails or DAG has no runs; does not clear selected `dag` when re-checking connection fails; no visual indicator when Airflow is simply unconfigured vs unreachable.
- **`apps/web/app/workspace.tsx:195-198`** — `source.onerror` calls `again((v) => v + 1)` immediately with zero backoff/max retries (tight reconnect loop on transient server error).
- **`apps/web/app/workspace.tsx` & `shared.tsx`** — `Report["usage"]` drops `returned_model`, `input_tokens`, `output_tokens`, `external_services`, `limits`, `mode`, `model_calls`, `fallback_count`. UI does not render model-driven multi-round metadata (hypothesis revision/abandonment, per-round gap ID, fallback badges, token usage) or an Airflow provenance summary (`origin === "airflow"`, DAG/run IDs).
- **`apps/web/app/page.tsx:419-424`** — Header status text says `"OpenAI compatible"` without displaying model name visibly or distinguishing multi-round vs single-turn vs fallback.
- **`apps/web/out/`** — Tracked static build must be regenerated via `npm run build` after any `apps/web/app/*` edit (and `start.py:49` should check source mtimes or docs must instruct `--build`).
- **`apps/web/tests/workflow.spec.ts`** — No test covering the Airflow tab (unconfigured error path + mocked happy path) or model metadata display.

### 6.5 Docker, Startup & Database Gaps

- **`Dockerfile`** — Builds frontend cleanly in multi-stage image and runs non-root (`10001:10001`), but omits `scripts/`, `docs/`, `submission/`, `apps/api/tests/`.
- **`compose.ollama.yml`** — Hardcodes `MODEL: qwen3.5:4b` and `OPENAI_BASE_URL: http://host.docker.internal:11434/v1` (non-configurable via env defaults).
- **`start.py:49`** — Only rebuilds `apps/web/out/` when missing or `--build` is passed; misses edits to `apps/web/app/*`.
- **`apps/api/app/database.py`** — No SQLite WAL mode (`PRAGMA journal_mode=WAL`), `progress()` rewrites entire `trace` array on every event (`O(n^2)` writes on long multi-round runs).
- **`.env.example`** — Missing optional keys `RELAY_STORE`, `PORT`, `AIRFLOW_BASE_URL`, `AIRFLOW_TOKEN`.

### 6.6 Submission & PPTX Gaps

- **PPTX deck:** Missing completely (no `.pptx`, no outline, no script, `python-pptx` missing from `requirements.txt`).
- **Submission traces:** `submission/level-1/traces/` contains 3 offline `mock` investigations only (`01-baseline`, `02-gap`, `07-ingestion`). Missing live-model trace exports (when live model is reachable) and Airflow mocked/live trace note.
- **Submission docs:** `submission/level-1/README.md` explicitly states it is incomplete; `README.md`, `PROJECT_REPORT.md`, `docs/DESIGN.md`, `docs/USAGE.md`, and `docs/LIVE-VERIFICATION.md` need honest alignment with the final code and fresh test/eval measurements.
- **Stale root ZIPs:** `Relay-Hackathon.zip` and `Relay-MVP.zip` predate all uncommitted changes and should not be cited as final packages.

---

## 7. Recommended Non-Overlapping Worker Split

To parallelize final implementation with zero file-edit conflicts, assign exclusive file ownership:

| Worker | Exclusively Owned Files | Deliverable |
| --- | --- | --- |
| **1. `agent-engine`** | `apps/api/app/agent_contracts.py`, `apps/api/app/schemas.py`, `apps/api/app/planner.py`, `apps/api/app/orchestrator.py`, `apps/api/app/analysis.py`, `apps/api/app/config.py`, `apps/api/tests/test_agent_contracts.py`, `apps/api/tests/test_multi_round.py` (new) | Complete multi-round contracts (`RoundAssessment`, typed `Query` requests, `false_alarm`/`abandoned` support, flagged-ID rejection), cumulative token/usage tracking, HTTPS/privacy/timeout/pool hardening in `planner.py`, multi-round model-driven loop in `orchestrator.py` (with `mock` preserved and deterministic fallback), `validate_grounding_model()` in `analysis.py`, and thorough contract + mocked multi-round tests. |
| **2. `airflow-security`** | `apps/api/app/airflow.py`, `apps/api/app/safety.py`, `apps/api/app/bundle.py`, `apps/api/app/tools.py`, `apps/api/app/database.py`, `apps/api/app/main.py`, `apps/api/tests/test_airflow.py`, `apps/api/tests/test_security_hardening.py` (new) | Fix `safety.py` 36-char redaction vs DAG/component IDs, ZIP byte-capped streaming read & `.git/logs/` ext check & manifest validation in `bundle.py`, ISO datetime comparison in `tools.py`, SQLite WAL in `database.py`, Airflow health payload/pagination/`quote(dag_id)`/direct `run_id` fetch/`Accept: text/plain`/record-truncation/task-dependency extraction/422-vs-503 status codes in `airflow.py` + `main.py`, plus security headers & tests. *(Coordinate `main.py` if `agent-engine` needs `health()` to report new mode field — keep `health()` dict extension minimal.)* |
| **3. `frontend`** | `apps/web/app/globals.css`, `apps/web/app/shared.tsx`, `apps/web/app/intake.tsx`, `apps/web/app/workspace.tsx`, `apps/web/app/page.tsx`, `apps/web/tests/workflow.spec.ts`, `apps/web/out/` (rebuilt via `npm run build`) | Style `<select>` in forms & mobile, improve Airflow intake UX, add SSE backoff in `workspace.tsx`, display Airflow provenance + token usage/`returned_model`/`external_services`/`limits`/`mode`/multi-round hypothesis status+gaps, add Playwright test for Airflow error/mock flow, rebuild `apps/web/out/`. |
| **4. `eval-harness`** | `scripts/evaluate_level1.py`, `scripts/evaluate_holdout.py`, `scripts/export_submission_traces.py`, `data/holdout-incidents/` (new, if separate from demos), `submission/level-1/evaluation.json`, `submission/level-1/holdout-results.json`, `submission/level-1/EVALUATION.md`, `submission/level-1/traces/` | Expanded independent holdout corpus (all 9 domains, mixed/ambiguous, false alarms, inconclusive, prompt injection, secret masking, cross-component cause, Airflow snapshot), stop overwriting holdout section in `EVALUATION.md`, add precision/recall/FPR/FNR/citation/calibration/tool-relevance/mock-vs-model metrics, export fresh traces. *(Run after `agent-engine` + `airflow-security` freeze schemas.)* |
| **5. `docs-deck`** | `README.md`, `PROJECT_REPORT.md`, `docs/DESIGN.md`, `docs/DEMO.md`, `docs/LIVE-VERIFICATION.md`, `docs/USAGE.md`, `.env.example`, `submission/level-1/README.md`, `scripts/build_deck.py` (new), `submission/level-1/Relay-Level1-Deck.pptx` (new) | Reconcile all docs-vs-code mismatches honestly, update `.env.example`, generate clean judge-ready PPTX deck covering architecture, safety, multi-round workflow, Airflow connector, measured eval results (citing exact final numbers only), live-vs-mock status, and limitations. *(Run final numbers pass after `eval-harness` finishes.)* |
| **6. `verifier`** | Read-only across repo (no code edits) | Independent final pytest, `tsc --noEmit`, `npm run build`, Playwright E2E, live Ollama test (if running), Docker build/compose check (if available), secret-leak check, and PPTX visual/content verification. |
