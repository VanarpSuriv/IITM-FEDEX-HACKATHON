# Relay design

## Execution boundary

Relay advises a human reviewer. Its only persistent writes are to the local application store. The Next.js App Router console exports static assets served by the same FastAPI process as the JSON API and event stream. A single Uvicorn process runs bounded jobs on worker threads. SQLAlchemy stores incident snapshots, summary fields and versioned run records in SQLite. There are no live cloud, deployment, shell, database-query or repository capabilities in the investigation runtime.

## Ingestion and evidence

ZIP bytes are bounded before parsing. Entries are decoded in memory, never extracted. A manifest overrides path classification. Only the redacted snapshot is persisted. The reader protocol exposes available kinds and a typed read. A fixed registry maps operations to kinds. Each invocation takes a validated Query and returns a Result containing evidence, truncation and error information. The record identity is its source path and one-based logical position. Evidence IDs are scoped to the incident and include the run number.

One run reads at most 40 records per kind. On review, the second run reads up to 80 and later runs up to 100. Large dated inputs favor records near the signal. Without a signal time, recent log, metric, execution and change records take priority. Dated observations outside the window from 24 hours before to one hour after the signal are excluded from scoring. A dependency walk follows upstream and downstream edges, with cycle detection. Untimed records can contribute, but an untimed failure raises a gap.

## Diagnosis

Initial probes check available logs, metrics, runs and topology. The planner ranks candidate domains using domain matches, specific failure mechanisms and abnormal observations. The offline provider orders these features locally. An optional compatible Chat Completions provider can reorder candidates and rank subsequent source kinds. A strict schema rejects unknown domains or sources. Provider failure is recorded and deterministic ranking continues. The model never authors a finding or chooses an executable operation.

Each round retrieves up to two additional kinds, guided by the ranked playbooks. New observations can replace a weak candidate. Hypotheses retain positive and negative record references. Supporting observations must be relevant to the first failing component. Changes dated after that failure cannot explain it. Explicit before/after schema maps expose removed or changed fields. Numeric measurements need an explicit threshold and operator. Pattern matching handles the remaining status and mechanism signals.

Independent observations of failure or a corroborated hypothesis establish a real incident. Two distinct healthy source kinds without failure can support a false alarm. Everything else stays inconclusive. Critical markers, business impact, SLA evidence and observed spread determine severity. Reachable components alone do not establish impact.

## Grounding and confidence

Each distinct supporting source adds 0.18 up to three. An observed failure adds 0.18, a specific mechanism 0.22 and corroboration 0.10. The ceiling is 0.96. Each contrary source subtracts 0.15 up to 0.45. Corroboration requires distinct contents, paths and source kinds, compatible component identities, a failure and a mechanism. Without it confidence cannot exceed 0.45. A likely cause requires at least 0.60 and no supported competitor within 0.08. These are heuristic scores, not calibrated probabilities.

Claims combine trusted playbook language with excerpts from cited records. Validation checks citation membership, recomputes candidate support, timeline, detection, diagnosis and recommendation against the retrieval store and rejects discrepancies. The Markdown report is rendered from the same package. Audit events contain decisions and evidence, without private reasoning. Wall time limits stop new work. A running local read, validation and persistence can add overhead. Model calls have bounded wait time and one conservative token allowance.

## Safety and review

Uploaded evidence is untrusted. Instruction-like records are visible but excluded from scoring. Neither raw text nor redacted incident strings enter the model request. The model receives only trusted domain and source identifiers and numeric features. Pattern-based local masking covers common credential keys, private keys, bearer values, URLs, high-entropy strings, IPs, email addresses, phone numbers and labeled personal fields. It cannot guarantee removal of arbitrary names or novel secrets. Use sanitized inputs and reviewer aliases. The local database is not encrypted by Relay.

Approval records a decision only. The schema fixes changes_applied to false. A lock serializes local review and run transitions. Stale run numbers and duplicate decisions return conflict. A further investigation atomically closes the previous package and opens another run against the original snapshot. A process restart marks unfinished jobs interrupted for explicit retry.

## Limits

This is a single-user local service without authentication. Keep it on loopback. The reviewer alias is self-reported. Chronology and record vocabulary matter. Missing component tags, uncertain clocks, very large bundles, unsupported layouts and correlated copies of the same event can mislead the heuristic. Review contradictory and missing evidence before relying on a finding. Live integrations require a separate read-only adapter.
