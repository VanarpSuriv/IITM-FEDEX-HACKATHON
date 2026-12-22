# Demo walkthrough

1. From the repository root run `python start.py` and open [Relay](http://127.0.0.1:8000). Use the default offline provider. On an empty database, Relay investigates the seven samples automatically. Their creation times reflect this startup.
2. Choose **New investigation**, then **Order ingestion stalled**. Inspect the detected logs, run history, configuration, dependencies and change records. Press **Start investigation**.
3. Watch the stage indicator. Local runs can finish in under a second. **Audit** preserves each event and retrieval in sequence. Check which tool read the change, how many sources were considered and why the run ended.
4. In **Diagnosis**, compare the downstream freshness alert with the upstream scheduler interruption. Open a citation to inspect its exact redacted source and record. Expand the causal chain, dependencies, timeline and hypotheses. Standby worker availability is contrary evidence.
5. In **Review**, inspect risk, validation and rollback. Enter a reviewer alias and choose **Request more investigation**. The run selector preserves the first package. Compare the wider retrieval in run 2 and its new pending gate.
6. Enter an alias and choose **Approve recommendation** on this sample. Reload to verify persistence. Download the JSON package, Markdown, trace and usage declaration. Verify `approval.changes_applied` remains false.
7. Try **Intermittent scan latency** to see an inconclusive result and **Duplicate alert on route sync** for a false alarm. Try **Parcel schema mismatch** for a different mechanism.

For ZIP intake run `python scripts/examples.py` and upload `artifacts/bundles/06-schema.zip` using **Upload ZIP**. For a manual signal, submit an observation without additional records. The expected result is inconclusive until independent evidence is supplied in a new bundle.
