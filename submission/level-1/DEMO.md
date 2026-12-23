# Relay — Reproducible Demo Walkthrough

This guide walks judges through four core Relay behaviors—**supported incident**, **false alarm**, **inconclusive**, and **iterative hypothesis revision**—plus intake modes, Airflow UX, and human review persistence.

> **Mode Honesty:** Scenarios 1–3 use the offline **`deterministic`** engine (`PROVIDER=mock`, `local-rules-v1`). Scenario 4 (`h14-misleading-gateway`) uses **`scripted_test_provider`** (`scripted-test-v1`), an injected test double exercising the real multi-round `orchestrator.investigate()` loop—**not a live LLM**. See [LIVE-VERIFICATION.md](LIVE-VERIFICATION.md) for actual live Ollama `qwen3.5:4b` CPU-host attempts.

---

## Setup (Windows PowerShell 5.1)

```powershell
python start.py
```

Open **http://127.0.0.1:8000**. On an empty SQLite database with `PROVIDER=mock` and `SEED_DEMOS=true`, Relay automatically runs and stores all 7 demo investigations under `data/demo-incidents/`.

---

## Walkthrough 1 — Supported Incident (`07-ingestion`)

**Saved trace:** `traces/07-ingestion-{package.json,trace.json,report.md}` (`INC-2DA262`)  
**Approval package:** `approvals/07-ingestion-approval-package.{json,md}` (SHA-256 `716ff25618c4490ba816b40e541de4658494f1614e914de335b00e1d5e573ba3`)

1. Open **New investigation → Demo bundle → Order ingestion stalled** (`07-ingestion`).
2. Inspect the detected source kinds (`logs`, `runs`, `configuration`, `dependencies`, `changes`, `metrics`, `history`), then click **Start investigation**.
3. Open **Diagnosis**:
   - Detection: `real_incident` · Domain: `data_pipeline` · Outcome: `strongly_supported` · Confidence: **`81%` (heuristic)**
   - Tool calls: `7` · Rounds: `1` · Stop reason: `Corroborated mechanism`
   - Citations (`4`): `EV-1-012`, `EV-1-003`, `EV-1-008`, `EV-1-011`. Click any ID to inspect the exact redacted `path#record` source.
   - Root cause separates the downstream SLA breach (`fulfillment_view`) from the upstream scheduler pause (`order_ingestion`).
4. Open **Audit**: verify sequential tool invocations and `Awaiting human review · no changes applied`.
5. Open **Review**: verify **`PROPOSED — NOT APPLIED`**, target (`order_ingestion`), risk, validation plan, and rollback plan. Enter a reviewer alias and click **Request more investigation** to preserve Run 1 and start Run 2 with wider limits (`limit=min(100, 40 * run)`).
6. Click **Approve recommendation** on Run 2, reload the page to verify SQLite WAL persistence, and download **Package JSON / Markdown / Trace / Usage**. Confirm `approval.changes_applied` is `false`.

---

## Walkthrough 2 — False Alarm (`01-baseline` & `h12-planned-window`)

**Saved traces:**
- Demo: `traces/01-baseline-{package.json,trace.json,report.md}` (`INC-FC6C27`)
- Holdout ZIP upload: `traces/h12-planned-window-{package.json,trace.json,report.md}` (`INC-78EEE7`)

1. Open **Duplicate alert on route sync** (`01-baseline`).
2. Confirm result: `false_alarm` · Domain: `unknown` · Confidence: **`95%` (heuristic)** · Citations: `6` · Tool calls: `7` · Stop reason: `Available sources exhausted`.
3. In **Hypotheses**, observe `H-01` (`api_dependency`) marked `contradicted` by healthy records (`EV-1-003`, `EV-1-007`) while zero failure sources exist across 3 healthy source kinds.
4. For the independent holdout false alarm, upload a zipped copy of `data/holdout-incidents/cases/h12-planned-window/` via **New investigation → Upload ZIP**. Expected result: `false_alarm`, **`95%`**, `6` tool calls, `6` citations, `changes_applied: false`.

---

## Walkthrough 3 — Inconclusive / Abstention (`02-gap`)

**Saved trace:** `traces/02-gap-{package.json,trace.json,report.md}` (`INC-1E02EF`)

1. Open **Intermittent scan latency** (`02-gap`).
2. Confirm result: `inconclusive` · Domain: `unknown` · Confidence: **`0%` (heuristic)** · Citations: `1` · Tool calls: `7`.
3. Notice Relay **refuses to fabricate a root cause** when corroborating sources are absent—gaps and missing evidence remain explicit.
4. You can also reproduce abstention via **New investigation → Manual signal** with no attached bundle: Relay records `read_signal` only and finishes `inconclusive`.

---

## Walkthrough 4 — Multi-Round Hypothesis Revision (`h14-misleading-gateway`)

**Saved trace:** `traces/h14-misleading-gateway-{package.json,trace.json,report.md}` (`TRACE-H14-REV`)  
**Execution mode:** `model_multi_round` via **`scripted_test_provider`** (`scripted-test-v1`, **NOT a live LLM**)

Signal: *"Gateway API latency spike and timeout reported for `invoice_portal`."*

| Step | Action / Tool Invocations | Evidence IDs | Hypothesis State |
| --- | --- | --- | --- |
| **Round 0** | `read_signal` + `generate_hypotheses` | `EV-1-001` | Opens `H-01` (`api_dependency`) & `H-02` (`schema_contract`) |
| **Round 1** | `search_logs`, `get_metric_series`, `trace_dependencies`, `inspect_schema` | `EV-1-002..EV-1-009` | Healthy `HTTP 200 OK` (`EV-1-002`, `EV-1-005`) **contradicts & abandons `H-01`** (`confidence: 0.0`); contract violations (`EV-1-003`, `EV-1-004`, `EV-1-006`, `EV-1-009`) support `H-02` (`0.89`) |
| **Round 2** | `get_recent_changes`, `inspect_git_history`, `get_pipeline_runs` | `EV-1-010..EV-1-014` | Git commit `c44e119` (`EV-1-011`), change record (`EV-1-010`), and failed run (`EV-1-012`) confirm `tax_amount_cents` → `vat_amount_cents` rename; `H-02` reaches **`0.92`** |
| **Diagnosis** | `synthesize_diagnosis` + `validate_grounding_model()` | 7 supporting, 0 contradicting | **`strongly_supported`** · `schema_contract` · **`90%` (heuristic)** · `changes_applied: false` · `proposed_not_applied` |

To inspect the exact multi-round UI rendering, see `artifacts/screenshots/03-multi-round-workflow.png` (captured against a live Relay server with a persisted scripted run `INC-A1B2C3`). To regenerate `traces/h14-misleading-gateway-*`, run:

```powershell
.\.venv\Scripts\python.exe scripts/export_submission_traces.py
```

---

## Walkthrough 5 — ZIP Upload & Airflow Read-Only Tab

1. **ZIP Upload:** Run `python scripts/examples.py`, then upload `artifacts/bundles/06-schema.zip` under **New investigation → Upload ZIP**. Inspect detected sources (in-memory only, never extracted) and confirm secret/injection safety.
2. **Airflow Tab:** Open **New investigation → Airflow**. Without `AIRFLOW_BASE_URL`, the UI displays **`Not configured`** (HTTP `503` cleanly handled, zero crash) with styled `<select>` dropdowns and explicit GET-only messaging. See `artifacts/screenshots/02-intake-airflow.png`.
3. **Live Ollama Attempt Traces:** Inspect `traces/live-ollama-07-ingestion-*` and `traces/live-ollama-h14-misleading-gateway-*` to verify safe timeout handling (`inconclusive` / `Model timeout` at `120.02s`, `changes_applied: false`) on a CPU-only host.
