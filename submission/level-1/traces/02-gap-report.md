# Intermittent scan latency

**UNKNOWN** · inconclusive · unknown · inconclusive · scan\_router

**Symptom** Scan completion briefly exceeded target

**Root cause (0%, confidence_basis: heuristic · No unique corroborated mechanism. Confidence capped at 45%.)** Inconclusive. Available evidence does not isolate a cause. EV-1-003

**Execution** mode: deterministic · rounds: 1 · tool calls: 7 · model calls: 0 · stop reason: Available sources exhausted

**Next step** Collect additional observations before considering changes.

**pending\_approval · PROPOSED — NOT APPLIED**

**Affected components** scan\_router

**Causal sequence**
- 2026-12-14T10:02:00Z component=scan\_router WARN sample unavailable for span 265

**Alternative explanations**
- An unclassified failure affected the observed service
- An upstream execution or scheduling interruption stopped delivery
- Producer and consumer data contracts diverged
- A query or transformation failed during compilation or execution

**Limitations**
- Need independent evidence of a failure mechanism on the affected component.

<details><summary>Incident details</summary>

- Name · Intermittent scan latency
- Signal · Scan completion briefly exceeded target
- Component · scan\_view
- Timestamp · 2026-12-14T10:15:00\+00:00
- Id · INC-5EC039
- Origin · demo/02-gap
- Created at · 2026-12-23T17:22:42.339870\+00:00

</details>

<details><summary>Detection</summary>

- Incident status · inconclusive
- Failure domain · unknown
- Severity · unknown
- First affected component · scan\_router
- Business impact · No verified business impact
- **Affected components**
  - scan\_router
- **Related alerts**
  - EV-1-001
- **Detection rationale**
  - 1 failure sources, 2 healthy sources. 1 observed components, 0 SLA or freshness signals, 0 business signals.
  - 2 downstream dependencies mapped. Spread requires observed failure.
- **Evidence refs**
  - EV-1-003
  - EV-1-006
  - EV-1-002
- Confidence · 0.3

</details>

<details><summary>Diagnosis and causal chain</summary>

- Status · inconclusive
- Symptom · Scan completion briefly exceeded target
- Root cause · Inconclusive. Available evidence does not isolate a cause.
- **Evidence refs**
  - EV-1-003
- Affected component · scan\_router
- **Causal chain**
  - **1**
    - Description · 2026-12-14T10:02:00Z component=scan\_router WARN sample unavailable for span 265
    - **Evidence refs**
      - EV-1-003
    - Timestamp · 2026-12-14T10:02:00\+00:00
- Confidence · 0.0
- Confidence basis · heuristic · No unique corroborated mechanism. Confidence capped at 45%.
- **Missing evidence**
  - Need independent evidence of a failure mechanism on the affected component.
- **Alternative explanations**
  - An unclassified failure affected the observed service
  - An upstream execution or scheduling interruption stopped delivery
  - Producer and consumer data contracts diverged
  - A query or transformation failed during compilation or execution
- Outcome · inconclusive
- Severity · —
- Domain · unknown
- **Affected components**
  - scan\_router
- **Causal sequence**
  - 2026-12-14T10:02:00Z component=scan\_router WARN sample unavailable for span 265
- **Limitations**
  - Need independent evidence of a failure mechanism on the affected component.

</details>

<details><summary>Timeline</summary>

- **1**
  - Description · scan\_router · baseline normal
  - **Evidence refs**
    - EV-1-006
  - Timestamp · 2026-12-14T09:54:00\+00:00
- **2**
  - Description · 2026-12-14T09:55:00Z component=scan\_router INFO previous cycle completed
  - **Evidence refs**
    - EV-1-002
  - Timestamp · 2026-12-14T09:55:00\+00:00
- **3**
  - Description · scan\_router · Dashboard annotation updated
  - **Evidence refs**
    - EV-1-010
  - Timestamp · 2026-12-14T09:59:00\+00:00
- **4**
  - Description · 2026-12-14T10:02:00Z component=scan\_router WARN sample unavailable for span 265
  - **Evidence refs**
    - EV-1-003
  - Timestamp · 2026-12-14T10:02:00\+00:00
- **5**
  - Description · scan\_router · unconfirmed
  - **Evidence refs**
    - EV-1-004
  - Timestamp · 2026-12-14T10:03:00\+00:00
- **6**
  - Description · scan\_router · insufficient samples
  - **Evidence refs**
    - EV-1-007
  - Timestamp · 2026-12-14T10:04:00\+00:00
- **7**
  - Description · scan\_view · unconfirmed
  - **Evidence refs**
    - EV-1-005
  - Timestamp · 2026-12-14T10:12:00\+00:00
- **8**
  - Description · scan\_view · Scan completion briefly exceeded target
  - **Evidence refs**
    - EV-1-001
  - Timestamp · 2026-12-14T10:15:00\+00:00

</details>

<details><summary>Hypotheses</summary>

- **1**
  - Id · H-01
  - Domain · unknown
  - Description · An unclassified failure affected the observed service
  - Status · contradicted
  - Supporting evidence · —
  - **Contradicting evidence**
    - EV-1-006
  - Reasoning summary · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 1 contrary sources.
  - Confidence · 0.0
  - Origin · playbook
  - Mechanism · —
  - Rationale · —
  - Evidence needed · —
  - Revision history · —
- **2**
  - Id · H-02
  - Domain · data\_pipeline
  - Description · An upstream execution or scheduling interruption stopped delivery
  - Status · unresolved
  - Supporting evidence · —
  - Contradicting evidence · —
  - Reasoning summary · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
  - Confidence · 0.0
  - Origin · playbook
  - Mechanism · —
  - Rationale · —
  - Evidence needed · —
  - Revision history · —
- **3**
  - Id · H-03
  - Domain · schema\_contract
  - Description · Producer and consumer data contracts diverged
  - Status · unresolved
  - Supporting evidence · —
  - Contradicting evidence · —
  - Reasoning summary · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
  - Confidence · 0.0
  - Origin · playbook
  - Mechanism · —
  - Rationale · —
  - Evidence needed · —
  - Revision history · —
- **4**
  - Id · H-04
  - Domain · sql\_transformation
  - Description · A query or transformation failed during compilation or execution
  - Status · unresolved
  - Supporting evidence · —
  - Contradicting evidence · —
  - Reasoning summary · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
  - Confidence · 0.0
  - Origin · playbook
  - Mechanism · —
  - Rationale · —
  - Evidence needed · —
  - Revision history · —

</details>

<details><summary>Dependency graph</summary>

- Upstream · —
- **Downstream**
  - scan\_view
  - operations\_portal
- **Evidence refs**
  - EV-1-008
  - EV-1-009

</details>

<details><summary>Evidence</summary>

- **1**
  - Path · intake/signal
  - Record · 1
  - Kind · signal
  - Content · Scan completion briefly exceeded target
  - Component · scan\_view
  - Timestamp · 2026-12-14T10:15:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-001
  - Retrieved at · 2026-12-23T17:22:42.360379\+00:00
  - Tool · read\_signal
  - Content ref · intake/signal\#1
- **2**
  - Path · logs/service.log
  - Record · 1
  - Kind · logs
  - Content · 2026-12-14T09:55:00Z component=scan\_router INFO previous cycle completed
  - Component · scan\_router
  - Timestamp · 2026-12-14T09:55:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-002
  - Retrieved at · 2026-12-23T17:22:42.364036\+00:00
  - Tool · search\_logs
  - Content ref · logs/service.log\#1
- **3**
  - Path · logs/service.log
  - Record · 2
  - Kind · logs
  - Content · 2026-12-14T10:02:00Z component=scan\_router WARN sample unavailable for span 265
  - Component · scan\_router
  - Timestamp · 2026-12-14T10:02:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-003
  - Retrieved at · 2026-12-23T17:22:42.364107\+00:00
  - Tool · search\_logs
  - Content ref · logs/service.log\#2
- **4**
  - Path · metadata/pipeline\_runs.json
  - Record · 1
  - Kind · runs
  - Content · \{"timestamp": "2026-12-14T10:03:00Z", "component": "scan\_router", "status": "unconfirmed"\}
  - Component · scan\_router
  - Timestamp · 2026-12-14T10:03:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-004
  - Retrieved at · 2026-12-23T17:22:42.365997\+00:00
  - Tool · get\_pipeline\_runs
  - Content ref · metadata/pipeline\_runs.json\#1
- **5**
  - Path · metadata/pipeline\_runs.json
  - Record · 2
  - Kind · runs
  - Content · \{"timestamp": "2026-12-14T10:12:00Z", "component": "scan\_view", "status": "unconfirmed"\}
  - Component · scan\_view
  - Timestamp · 2026-12-14T10:12:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-005
  - Retrieved at · 2026-12-23T17:22:42.366057\+00:00
  - Tool · get\_pipeline\_runs
  - Content ref · metadata/pipeline\_runs.json\#2
- **6**
  - Path · metrics/health.csv
  - Record · 1
  - Kind · metrics
  - Content · \{"timestamp": "2026-12-14T09:54:00Z", "component": "scan\_router", "observation": "baseline normal"\}
  - Component · scan\_router
  - Timestamp · 2026-12-14T09:54:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-006
  - Retrieved at · 2026-12-23T17:22:42.368062\+00:00
  - Tool · get\_metric\_series
  - Content ref · metrics/health.csv\#1
- **7**
  - Path · metrics/health.csv
  - Record · 2
  - Kind · metrics
  - Content · \{"timestamp": "2026-12-14T10:04:00Z", "component": "scan\_router", "observation": "insufficient samples"\}
  - Component · scan\_router
  - Timestamp · 2026-12-14T10:04:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-007
  - Retrieved at · 2026-12-23T17:22:42.368124\+00:00
  - Tool · get\_metric\_series
  - Content ref · metrics/health.csv\#2
- **8**
  - Path · metadata/dependencies.json
  - Record · 1
  - Kind · dependencies
  - Content · \{"from": "scan\_router", "to": "scan\_view"\}
  - Component · 
  - Timestamp · —
  - Flagged · False
  - Upstream · \('scan\_router',\)
  - Downstream · \('scan\_view',\)
  - Id · EV-1-008
  - Retrieved at · 2026-12-23T17:22:42.370394\+00:00
  - Tool · trace\_dependencies
  - Content ref · metadata/dependencies.json\#1
- **9**
  - Path · metadata/dependencies.json
  - Record · 2
  - Kind · dependencies
  - Content · \{"from": "scan\_view", "to": "operations\_portal"\}
  - Component · 
  - Timestamp · —
  - Flagged · False
  - Upstream · \('scan\_view',\)
  - Downstream · \('operations\_portal',\)
  - Id · EV-1-009
  - Retrieved at · 2026-12-23T17:22:42.370469\+00:00
  - Tool · trace\_dependencies
  - Content ref · metadata/dependencies.json\#2
- **10**
  - Path · changes/deployments.json
  - Record · 1
  - Kind · changes
  - Content · \{"timestamp": "2026-12-14T09:59:00Z", "component": "scan\_router", "change": "Dashboard annotation updated"\}
  - Component · scan\_router
  - Timestamp · 2026-12-14T09:59:00\+00:00
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-010
  - Retrieved at · 2026-12-23T17:22:42.387331\+00:00
  - Tool · get\_recent\_changes
  - Content ref · changes/deployments.json\#1
- **11**
  - Path · configuration/current.yaml
  - Record · 1
  - Kind · configuration
  - Content · \{"component": "scan\_router", "setting": "samples 1"\}
  - Component · scan\_router
  - Timestamp · —
  - Flagged · False
  - Upstream · \(\)
  - Downstream · \(\)
  - Id · EV-1-011
  - Retrieved at · 2026-12-23T17:22:42.389363\+00:00
  - Tool · inspect\_configuration
  - Content ref · configuration/current.yaml\#1

</details>

<details><summary>Remediation, validation and rollback</summary>

- Action · Collect more evidence
- **Target**
  - Component · scan\_router
  - File · —
- Proposed change · Collect additional observations before considering changes.
- Reason · Inconclusive. Available evidence does not isolate a cause.
- Status · proposed\_not\_applied
- Risk · Acting on incomplete evidence may worsen the incident.
- **Impact**
  - scan\_router
  - scan\_view
  - operations\_portal
- **Validation plan**
  - Reproduce the signal in an isolated environment.
  - Compare against the last healthy observation.
  - Check downstream outputs and SLA compliance with the service owner.
- Rollback plan · No system change proposed.
- **Evidence refs**
  - EV-1-003

</details>

<details><summary>Approval</summary>

- Status · pending\_approval
- Reviewer · —
- Decision · —
- Comments · —
- Decided at · —
- Changes applied · False

</details>

<details><summary>Audit trace</summary>

- Incident id · INC-5EC039
- Run · 1
- **Trace**
  - **1**
    - Sequence · 1
    - Stage · observe
    - Event · Signal received · 7 source types · mock / local-rules-v1
    - Timestamp · 2026-12-23T17:22:42.358445\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **2**
    - Sequence · 2
    - Stage · observe
    - Event · Retrieved 1 signal records
    - Timestamp · 2026-12-23T17:22:42.360447\+00:00
    - Tool · read\_signal
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-001
    - Round · 0
    - Detail · —
  - **3**
    - Sequence · 3
    - Stage · detect
    - Event · Checking for independent failure and health signals
    - Timestamp · 2026-12-23T17:22:42.361984\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **4**
    - Sequence · 4
    - Stage · detect
    - Event · Retrieved 2 logs records
    - Timestamp · 2026-12-23T17:22:42.364158\+00:00
    - Tool · search\_logs
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-002
      - EV-1-003
    - Round · 0
    - Detail · —
  - **5**
    - Sequence · 5
    - Stage · detect
    - Event · Retrieved 2 runs records
    - Timestamp · 2026-12-23T17:22:42.366105\+00:00
    - Tool · get\_pipeline\_runs
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-004
      - EV-1-005
    - Round · 0
    - Detail · —
  - **6**
    - Sequence · 6
    - Stage · detect
    - Event · Retrieved 2 metrics records
    - Timestamp · 2026-12-23T17:22:42.368173\+00:00
    - Tool · get\_metric\_series
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-006
      - EV-1-007
    - Round · 0
    - Detail · —
  - **7**
    - Sequence · 7
    - Stage · detect
    - Event · Retrieved 2 dependencies records
    - Timestamp · 2026-12-23T17:22:42.370522\+00:00
    - Tool · trace\_dependencies
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-008
      - EV-1-009
    - Round · 0
    - Detail · —
  - **8**
    - Sequence · 8
    - Stage · detect
    - Event · Scoring dated observations from 24 hours before through one hour after the signal
    - Timestamp · 2026-12-23T17:22:42.375333\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **9**
    - Sequence · 9
    - Stage · investigate
    - Event · Opened H-01 · An unclassified failure affected the observed service
    - Timestamp · 2026-12-23T17:22:42.377381\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **10**
    - Sequence · 10
    - Stage · investigate
    - Event · Opened H-02 · An upstream execution or scheduling interruption stopped delivery
    - Timestamp · 2026-12-23T17:22:42.379435\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **11**
    - Sequence · 11
    - Stage · investigate
    - Event · Opened H-03 · Producer and consumer data contracts diverged
    - Timestamp · 2026-12-23T17:22:42.381243\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **12**
    - Sequence · 12
    - Stage · investigate
    - Event · Opened H-04 · A query or transformation failed during compilation or execution
    - Timestamp · 2026-12-23T17:22:42.382994\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 0
    - Detail · —
  - **13**
    - Sequence · 13
    - Stage · investigate
    - Event · Round 1 · compare candidates against retrieved sources
    - Timestamp · 2026-12-23T17:22:42.384794\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **14**
    - Sequence · 14
    - Stage · investigate
    - Event · Retrieved 1 changes records
    - Timestamp · 2026-12-23T17:22:42.387407\+00:00
    - Tool · get\_recent\_changes
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-010
    - Round · 1
    - Detail · —
  - **15**
    - Sequence · 15
    - Stage · investigate
    - Event · Retrieved 1 configuration records
    - Timestamp · 2026-12-23T17:22:42.389434\+00:00
    - Tool · inspect\_configuration
    - **Parameters**
      - Component · —
      - Keywords · —
      - Start · —
      - End · —
      - Near · 2026-12-14T10:15:00\+00:00
      - Limit · 40
    - **Evidence refs**
      - EV-1-011
    - Round · 1
    - Detail · —
  - **16**
    - Sequence · 16
    - Stage · investigate
    - Event · H-01 contradicted · 0% to 0% · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 1 contrary sources.
    - Timestamp · 2026-12-23T17:22:42.395490\+00:00
    - Tool · —
    - Parameters · —
    - **Evidence refs**
      - EV-1-006
    - Round · 1
    - Detail · —
  - **17**
    - Sequence · 17
    - Stage · investigate
    - Event · H-02 unresolved · 0% to 0% · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
    - Timestamp · 2026-12-23T17:22:42.399294\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **18**
    - Sequence · 18
    - Stage · investigate
    - Event · H-03 unresolved · 0% to 0% · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
    - Timestamp · 2026-12-23T17:22:42.403089\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **19**
    - Sequence · 19
    - Stage · investigate
    - Event · H-04 unresolved · 0% to 0% · 0 distinct supporting sources, 0 mechanism matches, 0 observed failures, 0 contrary sources.
    - Timestamp · 2026-12-23T17:22:42.407073\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **20**
    - Sequence · 20
    - Stage · diagnose
    - Event · Available sources exhausted
    - Timestamp · 2026-12-23T17:22:42.409660\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **21**
    - Sequence · 21
    - Stage · diagnose
    - Event · inconclusive · inconclusive · 0%
    - Timestamp · 2026-12-23T17:22:42.413117\+00:00
    - Tool · —
    - Parameters · —
    - **Evidence refs**
      - EV-1-003
    - Round · 1
    - Detail · —
  - **22**
    - Sequence · 22
    - Stage · diagnose
    - Event · Need independent evidence of a failure mechanism on the affected component.
    - Timestamp · 2026-12-23T17:22:42.415700\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —
  - **23**
    - Sequence · 23
    - Stage · recommend
    - Event · Collect more evidence · proposed only
    - Timestamp · 2026-12-23T17:22:42.417942\+00:00
    - Tool · —
    - Parameters · —
    - **Evidence refs**
      - EV-1-003
    - Round · 1
    - Detail · —
  - **24**
    - Sequence · 24
    - Stage · approval
    - Event · Awaiting human review · no changes applied
    - Timestamp · 2026-12-23T17:22:42.426725\+00:00
    - Tool · —
    - Parameters · —
    - Evidence refs · —
    - Round · 1
    - Detail · —

</details>

<details><summary>Usage</summary>

- Provider · mock
- Model · local-rules-v1
- Returned model · —
- Prompt version · planner-1.0
- Temperature · —
- Seed · —
- Input tokens · —
- Output tokens · —
- Tool calls · 7
- Rounds · 1
- Rounds completed · 1
- Duration ms · 71
- External services · —
- **Limits**
  - Seconds · 900.0
  - Calls · 12
  - Hypotheses · 4
  - Rounds · 4
  - Tokens · 4096
  - Model calls · 12
  - Evidence records · 200
  - Evidence bytes · 24000
  - Model timeout seconds · 60.0
- Stop reason · Available sources exhausted
- Playbook version · 597c91b952f2
- Mode · deterministic
- Model calls · 0
- Fallback count · 0

</details>
