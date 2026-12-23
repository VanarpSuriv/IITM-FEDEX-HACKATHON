# Relay — Level 1 Technical Design

**Evidence-Grounded Agentic Incident Intelligence Platform**  
*IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon*

---

## 1. Problem Statement

Modern operations teams face high alert volume where initial symptoms routinely point to the wrong layer—for example, a downstream API gateway latency alert triggered by an upstream schema rename. Manually correlating logs, metrics, pipeline runs, Git history, schemas, and deployment changes across silos is slow and error-prone. Naive LLM copilots introduce three worse risks: (1) **hallucinated root causes** unsupported by primary evidence, (2) **prompt injection** via attacker-influenced log strings, and (3) **unsafe auto-remediation** that mutates production systems without human verification.

## 2. Solution Overview

Relay is a local, **strictly read-only** incident investigation console built around a single-origin FastAPI backend and a static-exported Next.js App Router frontend. Rather than issuing commands or applying fixes, Relay executes bounded evidence collection, tests competing hypotheses, discards contradicted explanations, enforces strict citation grounding, and presents one auditable package for human review.

Every investigation ends in one of three explicit outcomes (mapped cleanly to `schemas.Diagnosis.status` and `.outcome`):

- **`strongly_supported` / `probable`** (`status: "likely"`): Unique mechanism corroborated across distinct unflagged sources with supporting and contradicting citations separated.
- **`false_alarm`**: Healthy telemetry across distinct source kinds with zero active failures.
- **`inconclusive`**: Sparse, uncorroborated, contradicted, or timed-out evidence—never replaced with a speculative guess.

Every proposed remediation is locked to **`status: "proposed_not_applied"`** and **`approval.changes_applied: false`**.

## 3. System Architecture

```mermaid
flowchart LR
    subgraph Intake["Read-Only Intake"]
        D["Demo Bundles (7)"]
        Z["In-Memory ZIP Upload"]
        M["Manual Signal"]
        A["Airflow Connector (GET-only)"]
    end

    subgraph Core["FastAPI + SQLite WAL (Single Origin)"]
        S["Safety & Redaction (safety.py)"]
        R["Closed 12-Tool Registry (tools.py)"]
        O["Multi-Round Orchestrator (orchestrator.py)"]
        C["Strict Contracts (agent_contracts.py)"]
        G["Grounding Validator (analysis.py)"]
        DB[("SQLite WAL + RLock")]
    end

    subgraph Providers["Pluggable Planners"]
        MK["Offline Mock (local-rules-v1)"]
        LLM["OpenAI-Compatible / Ollama (agent-1.0)"]
    end

    subgraph UI["Next.js Console + Export"]
        W["Overview / Intake / Workspace / Review"]
        SSE["SSE Event Stream (15s keepalive)"]
        E["JSON Package + Markdown Report"]
    end

    D --> S
    Z --> S
    M --> S
    A --> S
    S --> DB
    DB --> O
    O <--> C
    O <--> MK
    O <--> LLM
    O --> R
    R --> G
    G --> DB
    DB --> SSE --> W
    DB --> E
```

- **Ingestion (`bundle.py`, `airflow.py`, `safety.py`):** Archives are decoded strictly in memory with streaming byte caps (`8 MiB` upload, `100` entries, `2 MiB`/file, `12 MiB` expanded, `200×` ratio). Airflow snapshots use operator-configured `AIRFLOW_BASE_URL` with GET-only requests, `follow_redirects=False`, SSRF/DNS-rebinding guards, and `1 MiB` response caps. All records pass secret/PII redaction and prompt-injection flagging before persistence.
- **Closed Tool Registry (`tools.py`):** `TOOLS` is a `MappingProxyType` mapping 12 read-only tool names to `Kind` values (`search_logs`, `get_metric_series`, `get_pipeline_runs`, `inspect_configuration`, `get_recent_changes`, `inspect_git_history`, `inspect_schema`, `trace_dependencies`, `search_past_incidents`, `inspect_source_data`, `get_component_metadata`, `read_signal`). Each unique `(path, record)` receives a deterministic run-scoped ID (`EV-{run}-{seq:03}`). Timestamps are parsed as UTC-aware datetimes for accurate ordering across `"Z"` and `"+00:00"` offsets.
- **Persistence & Streaming (`database.py`, `main.py`):** SQLAlchemy persists incidents and versioned runs in SQLite configured with `PRAGMA journal_mode=WAL` and `PRAGMA busy_timeout=15000`. FastAPI serves the static Next.js export (`apps/web/out/`), JSON API, and SSE stream (`15s` keepalive comments and max-stream guard) from one loopback origin.

## 4. Multi-Round Agentic Workflow

`orchestrator.investigate()` supports three explicit execution paths while preserving full backward compatibility:

1. **Deterministic offline (`PROVIDER=mock`):** Uses `Mock().plan()` over 9 YAML failure-domain playbooks (`data/playbooks/domains.yaml`), executing initial probes (`logs`, `metrics`, `runs`, `dependencies`) plus up to `MAX_ROUNDS` follow-up retrievals (<= 2 new source kinds per round), deterministic contradiction evaluation, and `validate_grounding()`.
2. **Legacy single-turn (`provider=`):** Retains compatibility with `Compatible.plan()` (`planner-1.0`), which ranks playbook domains from aggregate numeric features only.
3. **Multi-round model-driven (`agent_provider=` or `PROVIDER=openai`):** Executes an iterative closed loop under hard budgets (`MAX_SECONDS`, `MAX_ROUNDS`, `MAX_CALLS`, `MAX_MODEL_CALLS`, `MAX_HYPOTHESES`, `MAX_TOKENS`, `MAX_EVIDENCE_RECORDS`, `MAX_EVIDENCE_BYTES`, `MODEL_TIMEOUT_SECONDS`):
   - **Observe:** Read the initial signal via `read_signal`.
   - **Round 0 — Hypothesis Generation:** Send redacted signal, available source kinds, and tool catalog; receive `InitialInvestigation` with 2–`MAX_HYPOTHESES` competing hypotheses and initial read-only `ToolRequest`s.
   - **Rounds 1..N — Retrieve & Assess:** Deduplicate and execute validated `TOOLS` requests via `Registry.invoke()`. Exclude `flagged` records before building the untrusted-data prompt payload (byte-capped). Receive `RoundAssessment`: per-hypothesis status (`unresolved`, `supported`, `contradicted`, `abandoned`), supporting/contradicting IDs, concise reasoning, optional revised descriptions/mechanisms or new hypotheses, explicit gaps, and next `ToolRequest`s.
   - **Synthesize & Guardrail:** Receive `ModelDiagnosis`, then apply deterministic corroboration and safety floors. If the model overclaims without corroboration (or cites forbidden/missing evidence), Relay downgrades the outcome (e.g., to `inconclusive`) and records the exact reason in `limitations` and the audit trace.
   - **Safe Timeout/Budget Termination:** On timeout or token exhaustion, the orchestrator terminates safely as `inconclusive` with an explicit `stop_reason` (never silently fabricating a diagnosis). `planner.py` tracks a monotonic deadline across JSON-validation retries so attempt 2 cannot exceed remaining budget or leak parallel slots.

In `h14-misleading-gateway` (run via `scripted_test_provider`), Round 0 opens `H-01` (`api_dependency`) and `H-02` (`schema_contract`). Round 1 retrieves `EV-1-002`/`EV-1-005` (`HTTP 200 OK`, healthy latency), contradicting `H-01`, plus `EV-1-003`/`EV-1-004`/`EV-1-006`/`EV-1-009` showing a breaking field rename (`tax_amount_cents` → `vat_amount_cents`). `H-01` is marked **`abandoned`** while Round 2 fetches `get_recent_changes`, `inspect_git_history`, and `get_pipeline_runs`, confirming `H-02` as **`strongly_supported`** (`90%`, `changes_applied: false`).

## 5. Strict Contracts & Grounding Validation

`apps/api/app/agent_contracts.py` defines Pydantic v2 strict schemas (`extra="forbid"`, `strict=True`):

| Contract | Core Guarantees |
| --- | --- |
| `ToolRequest` | Rejects any tool outside `TOOLS`; validates typed `Query` bounds. |
| `ModelHypothesis` | Regex ID, length caps, domain label, allowed `tools`, bounded `initial_requests`. |
| `InitialInvestigation` | Requires 2–8 unique hypotheses; enforces `<= limits.hypotheses`. |
| `EvidenceAssessment` | Rejects unknown hypothesis IDs, unknown or **`flagged`** evidence IDs, `supporting ∩ contradicting != ∅`, and unregistered `next_tools` / `next_requests`. |
| `RoundAssessment` | Validates batch assessments, `new_hypotheses`, explicit `gaps`, and `stop_reason`. |
| `ModelDiagnosis` | Supports `strongly_supported`, `probable`, `inconclusive`, `false_alarm`; rejects empty `root_cause`, missing support for positive outcomes, overlapping citations, and `flagged` IDs. |
| `ProposedRecommendation` | Forces `status: Literal["proposed_not_applied"]`. |

After synthesis, `analysis.validate_grounding_model()` independently verifies the persisted `Package` against `Registry.store`: exact evidence equality, `TOOLS[e.tool] == e.kind`, zero fabricated or `flagged` citations, zero support/contradict overlap, **>= 2 distinct unflagged source file paths** for `strongly_supported` / `probable` / `false_alarm`, tool-call trace parity, timestamp parity, `proposed_not_applied`, and `changes_applied is False`. Both JSON packages and Markdown reports (`report.py`) render from the exact same persisted `Package` JSON.

## 6. Provenance, Corroboration & Heuristic Confidence

Every evidence record retains `id`, `kind`, `path`, one-based logical `record`, `content_ref` (`path#record`), `tool`, `retrieved_at`, `timestamp`, `component`, and `flagged`. Confidence is **explicitly heuristic — not statistically calibrated probability**:

- Deterministic scoring adds `0.18` per distinct supporting source (up to 3), `0.18` for observed failure, `0.22` for specific mechanism match, and `0.10` for corroboration, capped at `0.96`; each contrary source subtracts `0.15` (up to `0.45`).
- Without corroboration (distinct contents, paths, source kinds, compatible components, failure, and mechanism), confidence is capped at **`0.45`**. A `likely` deterministic verdict requires `>= 0.60` and a `>= 0.08` margin over the next supported candidate.
- Model-driven packages preserve `confidence_basis="heuristic"` and apply deterministic ceilings whenever claims are downgraded. All evaluation reports label Brier-like and 3-bin ECE figures as small-sample heuristic consistency indicators only.

## 7. Read-Only Safety & Human Approval Gate

- **No Execution Surface:** Zero shell, Python eval, SQL execution, deployment, permission, or repository-write endpoints exist.
- **Data-vs-Instruction Separation:** Records matching `INSTRUCTIONS` are flagged, excluded from scoring, omitted from model prompts, and rejected if cited. Model prompts wrap evidence inside explicit untrusted-data delimiters.
- **Human Review Workflow:** `POST /approve`, `/reject`, and `/request-investigation` require `state == "pending_approval"` and exact current `run` number (`HTTP 409` on stale/concurrent decisions), serialized via an in-process `RLock`. `request-investigation` archives the prior run and starts `run + 1` with wider per-kind limits (`min(100, 40 * run)`). Approval records a reviewer decision only; `changes_applied` is structurally fixed to `Literal[False]`.

## 8. Technology Stack & Known Limitations

- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, SQLite (WAL), PyYAML (`yaml.scan` + `safe_load`), `httpx`, `python-dotenv`, `pytest`.
- **Frontend:** Next.js 16.5.3 (App Router, `output: "export"`), React, TypeScript (strict), Tailwind CSS, Lucide icons, native SVG visualization, Playwright E2E.
- **Known Limitations:** (1) Single-user loopback service without authentication, RBAC, or upload rate limiting; reviewer aliases are self-reported. (2) Local SQLite is unencrypted. (3) Regex-based redaction and prompt-injection flagging are best-effort defenses complemented by read-only isolation. (4) No live Airflow server has been tested yet (mocked HTTP only). (5) Local CPU-only `qwen3.5:4b` runs (`3.87 tok/s`) timed out at `120s` before completing multi-round synthesis; GPU or hosted HTTPS LLM evaluation remains Level 2/follow-on work. (6) Synthetic evaluations do not guarantee real-world generalization.
