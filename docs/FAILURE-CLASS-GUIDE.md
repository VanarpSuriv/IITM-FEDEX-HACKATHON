# Failure classes

| Playbook | Investigation |
| --- | --- |
| data_pipeline | Compare scheduling, workers and first failing run with downstream freshness. |
| schema_contract | Compare expected and actual fields, types, producer changes and consumer failures. |
| sql_transformation | Check query errors against transformation changes and execution results. |
| gcp_service | Correlate reported regional state, resource settings, quota and service errors in the bundle. |
| access_connectivity | Compare effective roles, expiry and network paths with denied operations. |
| infrastructure_configuration | Compare capacity settings, pressure and runtime failures. |
| api_dependency | Correlate endpoint responses, rate limits and caller behavior. |
| data_quality | Connect rejected rows to sample anomalies and contract checks. |
| application_code | Compare exceptions and failing paths with code or framework changes. |

Unknown signals invoke broad source discovery. Close supported candidates produce a mixed classification and inconclusive diagnosis. A missing book cannot be selected by a model. The built-in unknown strategy also works without any YAML files.

## Add a playbook

Add a list entry to a new UTF-8 file under `data/playbooks/*.yaml`. Use unique lowercase identifiers with underscores. Patterns are trusted, case-insensitive Python regular expressions. Avoid expensive nested quantifiers. Never install a playbook from an incident ZIP. A component name alone must never select the answer.

```yaml
- id: messaging
  description: A message broker stopped accepting deliveries
  match: 'broker|publish|consumer lag'
  mechanism: 'queue full|publish rejected|broker unavailable'
  counter: 'broker healthy|publish succeeded'
  sources: [metrics, logs, configuration, changes]
  change: Review queue limits and producer delivery settings against a healthy baseline.
  risk: Retrying buffered messages may duplicate deliveries.
```

Use source kinds from the README. The planner uses match for relevance, mechanism for specific support and counter for contradictory evidence. Sources are tried in order when available. Change and risk are advice for the reviewer. Restart the API to reload. Invalid patterns, duplicate IDs or unknown source kinds fail startup.

Add an unseen fixture with an actual failure, an independently recorded mechanism, a healthy counterexample and timestamps. Assert the detected component, polarity of citations and the expected loss of confidence after removing corroboration. Run the complete test suite before relying on the new class. For a new transport, implement the Reader protocol in a separate adapter and return sanitized Record instances. Keep the registry closed to mutation.
