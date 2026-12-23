"""Run synthetic incidents with the offline planner and record measured usage."""

import json
import os
import platform
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.environ["PROVIDER"] = "mock"
from apps.api.app.bundle import signal_record
from apps.api.app.main import DEMOS, demo
from apps.api.app.orchestrator import investigate
from apps.api.app.schemas import Incident
from apps.api.app.tools import now

output = root / "artifacts" / "samples"
output.mkdir(parents=True, exist_ok=True)
from apps.api.app.report import report

rows = []
for key in DEMOS:
    m, records = demo(key)
    p = investigate(
        Incident(**m.model_dump(), origin="demo", id=key, created_at=now()),
        [signal_record(m), *records],
    )
    (output / (key + ".json")).write_text(p.model_dump_json(indent=2), encoding="utf8")
    (output / (key + ".md")).write_text(report(p), encoding="utf8")
    rows.append(
        {
            "bundle": key,
            "started_at": p.audit.trace[0].timestamp,
            "classification": p.detection.incident_status,
            "domain": p.detection.failure_domain,
            "usage": p.usage.model_dump(),
        }
    )
folder = root / "docs"
(folder / "usage.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")
u = rows[0]["usage"]
lines = [
    "# Runtime usage declaration",
    "",
    f"Measured with Python {platform.python_version()} on {platform.system()} using the seven synthetic bundles. Run `python scripts/declaration.py` to regenerate [the machine-readable declaration](usage.json) and the sample packages and reports under `artifacts/samples`. These are investigation runtime measurements. They exclude development tools and builds.",
    "",
    f"Provider **{u['provider']}** · model **{u['model']}** · playbook version **{u['playbook_version']}** · prompt configuration **{u['prompt_version']}**.",
    "",
    "The offline planner uses deterministic feature ordering. No external services or language model prompts were used in these runs. Token totals, temperature and seed are unavailable. The configured compatible provider uses the trusted PROMPT constant in apps/api/app/planner.py and numeric features. It requests temperature zero without a seed. Sampling and token accounting depend on provider support. Runtime model calls are documented in each package under usage.",
    "",
    "Configured limits in seconds, calls, hypotheses, rounds and tokens are recorded below.",
    "",
    "`" + json.dumps(u["limits"]) + "`",
    "",
    "| Bundle | Result | Domain | Tool calls | Rounds | Time (ms) |",
    "| --- | --- | --- | ---: | ---: | ---: |",
]
for row in rows:
    u = row["usage"]
    lines.append(
        f"| {row['bundle']} | {row['classification']} | {row['domain']} | {u['tool_calls']} | {u['rounds']} | {u['duration_ms']} |"
    )
lines.extend(
    [
        "",
        f"Total tool calls across the sample runs **{sum(row['usage']['tool_calls'] for row in rows)}**. Timings cover the engine including validation. This script does not include the dashboard, SQLite event writes or network latency.",
    ]
)
(folder / "USAGE.md").write_text("\n".join(lines) + "\n", encoding="utf8")
