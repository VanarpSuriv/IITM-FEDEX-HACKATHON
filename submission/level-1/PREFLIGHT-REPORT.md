# Relay Level 1 — Submission Preflight Report

> Generated: `2026-12-23T17:23:36Z` · **Result:** `15/15` checks passed (`all_passed=true`).
> Unavailable live external services (Airflow server, GPU/hosted live LLM) are never marked live-verified.

| # | Check | Status | Details |
| ---: | --- | :---: | --- |
| 1 | Required source files | **PASS** | All 28 core source/build files present. |
| 2 | README & one-command startup | **PASS** | Root README.md and submission README.md document `python start.py`. |
| 3 | Design document <= 4 pages | **PASS** | 3 page(s), 1382 words (Rendered to A4 PDF via msedge.exe). |
| 4 | Demo guide | **PASS** | submission/level-1/DEMO.md present. |
| 5 | Usage declaration | **PASS** | submission/level-1/USAGE.md present. |
| 6 | Evaluation reports | **PASS** | EVALUATION.md, evaluation-results.json, and holdout-results.json present. |
| 7 | Required trace categories | **PASS** | Statuses=['false_alarm', 'inconclusive', 'likely'], modes=['deterministic', 'model_multi_round'], count=7. |
| 8 | Trace manifest references | **PASS** | All 7 indexed trace triples exist and validate cleanly. |
| 9 | Trace SHA-256 parity | **PASS** | 7/7 package SHA-256 digests match exact file bytes. |
| 10 | Approval JSON/Markdown parity | **PASS** | Matches 07-ingestion package (716ff25618c4...), changes_applied=False, proposed_not_applied. |
| 11 | 9-slide PPTX | **PASS** | Valid 9-slide PPTX (1473158 B), all slides have text and speaker notes. |
| 12 | Documentation links | **PASS** | Checked 31 relative links; 0 missing. |
| 13 | No exposed secrets | **PASS** | Scanned 269 text files; 0 exposed secrets in submission or runtime code. |
| 14 | Honest model reporting | **PASS** | No false real-model completion claims (live h14 outcome=inconclusive, holdout live=skipped). |
| 15 | Read-only & no remediation execution | **PASS** | All 12 tools read-only; 21 OpenAPI routes have 0 execution endpoints; Approval.changes_applied=False. |
