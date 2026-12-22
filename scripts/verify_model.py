"""Run a synthetic investigation and require a genuine provider plan."""

import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8324"
key = sys.argv[2] if len(sys.argv) > 2 else "07-ingestion"


def api(path, post=False):
    with urlopen(
        Request(base + "/api/" + path, method="POST" if post else "GET"), timeout=10
    ) as response:
        return json.load(response)


health = api("health")
if health["provider"] != "openai":
    raise SystemExit("Select the compatible provider first")
case = api("demos/" + key, True)
path = "incidents/" + case["id"]
api(path + "/investigate", True)
deadline = time.monotonic() + health["limits"]["seconds"] + 10
while api(path)["state"] == "running":
    if time.monotonic() > deadline:
        raise SystemExit("Timed out")
    time.sleep(0.5)
p = api(path + "/package")
events = [e["event"] for e in p["audit"]["trace"] if "plan" in e["event"].lower()]
print(
    case["id"],
    events,
    p["usage"],
    p["diagnosis"]["status"],
    p["detection"]["failure_domain"],
    flush=True,
)
if not any(e.startswith("Validated model plan") for e in events):
    raise SystemExit("Failed verification: local fallback used")
if p["approval"]["changes_applied"] or p["approval"]["status"] != "pending_approval":
    raise SystemExit("Invalid gate")
file = (
    Path(__file__).resolve().parents[1]
    / "artifacts"
    / ("verified-" + case["id"] + ".json")
)
file.parent.mkdir(exist_ok=True)
file.write_text(json.dumps(p, indent=2), encoding="utf8")
