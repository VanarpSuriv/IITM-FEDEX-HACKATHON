# Level 1 implementation audit

## Existing implementation inspected

The backend uses FastAPI, SQLAlchemy and SQLite. The local bundle connector normalizes input into immutable records, the registry maps fixed read operations to source kinds, and the orchestrator records hypothesis evaluations and tool invocations. Package validation recomputes findings against retrieved records. The frontend provides intake, diagnosis, evidence, audit and approval views. Approval only records a decision. ZIP limits, redaction and instruction-like content detection exist. Seven synthetic fixtures, backend and browser tests, Docker configuration and usage documentation are present.

## Gaps and risks found

- No live platform connector existed. Bundle discovery and manual signals were the only ingestion routes.
- The model ranks a fixed domain vocabulary and suggested source types once. Deterministic rules assess evidence and generate diagnosis. This is not iterative model assessment of evidence, and unknown mechanisms remain limited by the playbook rules.
- A grounded citation and multiple matching records do not prove causation or independence. The numerical confidence is a heuristic rather than a calibrated probability.
- Existing local service is unauthenticated. Redaction and prompt-injection detection are best effort. The service is intended for loopback access.
- A complete independent evaluation harness, unseen incident corpus and submission deck were absent.
- Existing tests and prior live model evidence need fresh execution before making current claims.

## Priorities

1. Add an optional configured, GET-only Airflow connector with bounded reads, explicit error handling and no user-provided URLs.
2. Test connector restrictions and preserve offline workflows.
3. Expand evaluation of unseen incidents, evidence and model decisions, and record measured outcomes.
4. Prepare judge-facing documents, audit-safe traces and a presentation.
5. Verify Windows, Docker, frontend and model paths independently. Record unavailable services and unresolved shortcomings.
