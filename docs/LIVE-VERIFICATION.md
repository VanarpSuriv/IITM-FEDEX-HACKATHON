# Live model verification

These two synthetic cases used Ollama with Qwen 3.5 4B through the OpenAI-compatible Chat Completions endpoint. The application recorded a validated model plan in both traces. The offline declaration in USAGE.md covers a separate seven-case benchmark.

| Deployment | Signal | Domain | Input tokens | Output tokens | Tools | Rounds | Engine time |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Windows | [Order ingestion stalled](../artifacts/verified-INC-4157EC.json) | data_pipeline | 337 | 17 | 7 | 1 | 54.904 s |
| Docker Desktop | [Parcel schema mismatch](../artifacts/verified-INC-E0B8BA.json) | schema_contract | 340 | 14 | 9 | 2 | 30.131 s |

The model ranked hypotheses and evidence sources from aggregate features. Local code retrieved evidence, scored contradictions and validated the diagnosis. Both packages stopped at pending approval. Docker returned healthy after restart and retained the schema package with changes_applied false.

## Judge walkthrough

Open the schema case. Compare the missing parcel_mass_kg field with the earlier rename to weight_kg. Open its evidence reference. Expand hypotheses to show contrary evidence from the legacy batch. In Audit, find the validated plan, nine tool calls and stop reason. Open Review to demonstrate the human gate. Use a fresh demo for recording a decision.

The default Docker configuration also passed the three Chrome workflows covering ZIP upload, exports, reviewer decisions, follow-up investigation, reload and manual signals. CPU latency varies. No hosted model or live production infrastructure was used.
