"""Export validated submission traces and an approval package from the real API.

Exports:
- `submission/level-1/traces/`
  - `07-ingestion`  : supported diagnosis (`deterministic`)
  - `01-baseline`   : false alarm (`deterministic`)
  - `02-gap`        : inconclusive diagnosis / abstention (`deterministic`)
  - `h14-misleading-gateway` : multi-round hypothesis revision trace on a misleading
                               API alert (tagged `scripted_test_provider` unless `--mode openai`
                               succeeds against a reachable live model!)
  - `manifest.json` : index with mode tags and SHA-256 checksums
- `submission/level-1/approvals/`
  - `07-ingestion-approval-package.json`
  - `07-ingestion-approval-package.md`
  Both formats represent the exact same persisted investigation package awaiting
  human review (`status: pending_approval`, `changes_applied: false`,
  `recommendation.status: proposed_not_applied`).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from apps.api.app import database
from apps.api.app import main as api_main
from apps.api.app.bundle import parse, signal_record
from apps.api.app.config import MODEL
from apps.api.app.orchestrator import investigate
from apps.api.app.report import report
from apps.api.app.schemas import Incident, Package
from apps.api.app.tools import now
from scripts.evaluate_holdout import (
    CASES_DIR,
    SUBMISSION_DIR,
    ScriptedMultiRoundTestProvider,
    load_bundle_files,
    probe_openai_endpoint,
)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _zip_directory(src_dir: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(src_dir.rglob("*")):
            if path.is_file() and not path.is_symlink():
                zf.write(path, arcname=path.relative_to(src_dir).as_posix())
    return buf.getvalue()


def _build_approval_markdown(envelope: dict[str, Any]) -> str:
    pkg = envelope["package"]
    diag = pkg["diagnosis"]
    rec = pkg["recommendation"]
    approval = pkg["approval"]
    usage = pkg["usage"]
    det = pkg["detection"]
    lines = [
        f"# Approval Package — {pkg['incident']['name']}",
        "",
        f"> **Package ID:** `{pkg['incident']['id']}` · **SHA-256:** `{envelope['package_sha256']}`",
        f"> **Status:** `{approval['status']}` · **`changes_applied`:** `{str(approval['changes_applied']).lower()}` · **Action Status:** `{rec['status']}`",
        f"> **Execution Mode:** `{usage.get('mode', 'deterministic')}` (`{usage['provider']}` / `{usage['model']}`)",
        "",
        "## Incident & Detection Summary",
        "",
        f"- **Component:** `{pkg['incident']['component']}`",
        f"- **Signal:** {pkg['incident']['signal']}",
        f"- **Detection Status:** `{det['incident_status']}` · **Domain:** `{det['failure_domain']}` · **Severity:** `{det['severity']}`",
        f"- **Diagnosis Status:** `{diag['status']}` · **Confidence (heuristic):** `{diag['confidence']:.0%}`",
        "",
        "## Proposed Root Cause",
        "",
        f"{diag['root_cause']}",
        "",
        f"- **Evidence Citations:** {', '.join(f'`{r}`' for r in diag['evidence_refs']) or 'none'}",
        f"- **Missing Evidence / Gaps:** {', '.join(diag['missing_evidence']) or 'none'}",
        "",
        "## Proposed Remediation (NOT APPLIED)",
        "",
        f"- **Action:** {rec['action']}",
        f"- **Target:** `{rec['target']['component']}` (`{rec['target']['file'] or '—'}`)",
        f"- **Proposed Change:** {rec['proposed_change']}",
        f"- **Reason:** {rec['reason']}",
        f"- **Risk:** {rec['risk']}",
        f"- **Rollback Plan:** {rec['rollback_plan']}",
        "",
        "### Validation Plan",
        "",
    ]
    for step in rec["validation_plan"]:
        lines.append(f"- {step}")
    lines += [
        "",
        "## Human Decision Options",
        "",
        "- `POST /api/incidents/{id}/approve` — record human approval (still applies **zero** automated changes).",
        "- `POST /api/incidents/{id}/reject` — reject the proposed remediation with reviewer rationale.",
        "- `POST /api/incidents/{id}/request-investigation` — trigger a deeper read-only pass (`run + 1`).",
        "",
        "_Both JSON (`07-ingestion-approval-package.json`) and Markdown (`07-ingestion-approval-package.md`) " +
        "were rendered from the exact same persisted investigation package._",
    ]
    return "\n".join(lines) + "\n"


def _write_lf(path: Path, text: str) -> str:
    canonical = text.replace("\r\n", "\n")
    path.write_bytes(canonical.encode("utf-8"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _collect_live_trace_entries(traces_dir: Path) -> list[dict[str, Any]]:
    """Index existing live-ollama-* trace triples already persisted in traces_dir."""
    entries: list[dict[str, Any]] = []
    for pkg_path in sorted(traces_dir.glob("live-ollama-*-package.json")):
        name = pkg_path.name[: -len("-package.json")]
        trace_path = traces_dir / f"{name}-trace.json"
        report_path = traces_dir / f"{name}-report.md"
        if not (trace_path.exists() and report_path.exists()):
            continue
        raw = pkg_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        validated = Package.model_validate_json(raw)
        entries.append(
            {
                "name": name,
                "execution_mode": validated.usage.mode,
                "incident_id": validated.incident.id,
                "incident_status": validated.detection.incident_status,
                "failure_domain": validated.detection.failure_domain,
                "diagnosis_status": validated.diagnosis.status,
                "confidence": validated.diagnosis.confidence,
                "citation_count": len(validated.diagnosis.evidence_refs),
                "tool_calls": validated.usage.tool_calls,
                "model_calls": validated.usage.model_calls,
                "rounds_completed": validated.usage.rounds_completed,
                "stop_reason": validated.usage.stop_reason,
                "changes_applied": validated.approval.changes_applied,
                "package_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                "files": [
                    pkg_path.name,
                    trace_path.name,
                    report_path.name,
                ],
                "notes": (
                    f"Real Ollama ({validated.usage.model}) run through orchestrator.investigate(). "
                    f"outcome={validated.diagnosis.outcome}; stop_reason={validated.usage.stop_reason}."
                ),
            }
        )
    return entries


def _write_trace_bundle(
    target_dir: Path,
    name: str,
    pkg_obj: Package | dict[str, Any] | str,
    trace_obj: Any,
    report_text: str,
    execution_mode: str,
    notes: str | None = None,
) -> dict[str, Any]:
    if isinstance(pkg_obj, Package):
        validated = pkg_obj
    elif isinstance(pkg_obj, str):
        validated = Package.model_validate_json(pkg_obj)
    else:
        validated = Package.model_validate_json(json.dumps(pkg_obj))
    canonical_pkg = json.dumps(validated.model_dump(), indent=2, ensure_ascii=False) + "\n"
    canonical_trace = json.dumps(trace_obj, indent=2, ensure_ascii=False) + "\n"
    sha = _write_lf(target_dir / f"{name}-package.json", canonical_pkg)
    _write_lf(target_dir / f"{name}-trace.json", canonical_trace)
    _write_lf(target_dir / f"{name}-report.md", report_text)
    return {
        "name": name,
        "execution_mode": execution_mode,
        "incident_id": validated.incident.id,
        "incident_status": validated.detection.incident_status,
        "failure_domain": validated.detection.failure_domain,
        "diagnosis_status": validated.diagnosis.status,
        "confidence": validated.diagnosis.confidence,
        "citation_count": len(validated.diagnosis.evidence_refs),
        "tool_calls": validated.usage.tool_calls,
        "model_calls": validated.usage.model_calls,
        "rounds_completed": validated.usage.rounds_completed,
        "stop_reason": validated.usage.stop_reason,
        "changes_applied": validated.approval.changes_applied,
        "package_sha256": sha,
        "files": [
            f"{name}-package.json",
            f"{name}-trace.json",
            f"{name}-report.md",
        ],
        "notes": notes,
    }


def export_all(mode: str = "mock") -> dict[str, Any]:
    traces_dir = SUBMISSION_DIR / "traces"
    approvals_dir = SUBMISSION_DIR / "approvals"
    traces_dir.mkdir(parents=True, exist_ok=True)
    approvals_dir.mkdir(parents=True, exist_ok=True)

    os.environ["PROVIDER"] = "mock"
    os.environ["SEED_DEMOS"] = "false"

    manifest_entries: list[dict[str, Any]] = []
    approval_meta: dict[str, Any] | None = None

    with tempfile.TemporaryDirectory() as temp:
        database.engine = create_engine(
            "sqlite:///" + (Path(temp) / "relay.db").as_posix(),
            connect_args={"check_same_thread": False},
        )
        try:
            with TestClient(api_main.app) as client:
                for name in ("07-ingestion", "01-baseline", "02-gap"):
                    r = client.post(f"/api/demos/{name}")
                    r.raise_for_status()
                    inc_id = r.json()["id"]
                    base = f"/api/incidents/{inc_id}"
                    inv = client.post(f"{base}/investigate")
                    inv.raise_for_status()
                    pkg_resp = client.get(f"{base}/package")
                    pkg_resp.raise_for_status()
                    trace_resp = client.get(f"{base}/trace")
                    trace_resp.raise_for_status()
                    rep_resp = client.get(f"{base}/report")
                    rep_resp.raise_for_status()

                    pkg_dict = pkg_resp.json()
                    validated = Package.model_validate_json(pkg_resp.text)
                    entry = _write_trace_bundle(
                        traces_dir,
                        name,
                        validated,
                        trace_resp.json(),
                        rep_resp.text,
                        execution_mode=pkg_dict.get("usage", {}).get("mode", "deterministic"),
                    )
                    manifest_entries.append(entry)

                    # Build the approval package example from the actual persisted 07-ingestion package
                    if name == "07-ingestion":
                        pkg_canonical = json.dumps(validated.model_dump(), indent=2, ensure_ascii=False) + "\n"
                        pkg_sha = _sha256_text(pkg_canonical)
                        envelope = {
                            "schema_version": "1.0",
                            "source_trace": "traces/07-ingestion-package.json",
                            "package_sha256": pkg_sha,
                            "status": validated.approval.status,
                            "changes_applied": validated.approval.changes_applied,
                            "recommendation_status": validated.recommendation.status,
                            "decision_options": ["approved", "rejected", "further_investigation"],
                            "package": validated.model_dump(),
                        }
                        json_name = "07-ingestion-approval-package.json"
                        md_name = "07-ingestion-approval-package.md"
                        _write_lf(
                            approvals_dir / json_name,
                            json.dumps(envelope, indent=2, ensure_ascii=False) + "\n",
                        )
                        _write_lf(
                            approvals_dir / md_name,
                            _build_approval_markdown(envelope),
                        )
                        approval_meta = {
                            "json_file": f"approvals/{json_name}",
                            "markdown_file": f"approvals/{md_name}",
                            "incident_id": validated.incident.id,
                            "status": validated.approval.status,
                            "changes_applied": validated.approval.changes_applied,
                            "recommendation_status": validated.recommendation.status,
                            "package_sha256": pkg_sha,
                        }

                # Holdout false-alarm case (h12-planned-window) uploaded via real ZIP endpoint
                h12_dir = CASES_DIR / "h12-planned-window"
                if h12_dir.exists():
                    up12 = client.post(
                        "/api/incidents/upload",
                        files={"file": ("h12-planned-window.zip", _zip_directory(h12_dir), "application/zip")},
                    )
                    up12.raise_for_status()
                    base12 = f"/api/incidents/{up12.json()['id']}"
                    client.post(f"{base12}/investigate").raise_for_status()
                    h12_pkg_resp = client.get(f"{base12}/package")
                    h12_pkg_resp.raise_for_status()
                    h12_pkg = h12_pkg_resp.json()
                    h12_trace = client.get(f"{base12}/trace").json()
                    h12_rep = client.get(f"{base12}/report").text
                    manifest_entries.append(
                        _write_trace_bundle(
                            traces_dir,
                            "h12-planned-window",
                            h12_pkg_resp.text,
                            h12_trace,
                            h12_rep,
                            execution_mode=h12_pkg.get("usage", {}).get("mode", "deterministic"),
                            notes="Holdout false-alarm bundle uploaded via /api/incidents/upload (offline deterministic).",
                        )
                    )

                # Contradictory misleading-API case (h14-misleading-gateway) exercising REAL multi-round loop
                h14_dir = CASES_DIR / "h14-misleading-gateway"
                if h14_dir.exists():
                    files14 = load_bundle_files(h14_dir)
                    intake14, recs14 = parse(files14)
                    inc14 = Incident(
                        **intake14.model_dump(),
                        id="TRACE-H14-REV",
                        origin="evaluation",
                        created_at=now(),
                    )
                    live_ok = False
                    if mode == "openai":
                        live_ok, reason = probe_openai_endpoint(os.getenv("OPENAI_BASE_URL", "").strip())
                    else:
                        reason = "Exported offline with scripted_test_provider"
                    if live_ok:
                        from apps.api.app.planner import Compatible

                        pkg14 = investigate(
                            inc14,
                            [signal_record(intake14), *recs14],
                            agent_provider=Compatible(),
                            provider_name="openai",
                            model_name=MODEL,
                        )
                        h14_mode = "model_multi_round"
                        h14_note = f"Executed via live configured model ({MODEL}) through orchestrator.investigate()."
                    else:
                        pkg14 = investigate(
                            inc14,
                            [signal_record(intake14), *recs14],
                            agent_provider=ScriptedMultiRoundTestProvider(),
                            provider_name="scripted_test_provider",
                            model_name="scripted-test-v1",
                        )
                        h14_mode = "scripted_test_provider"
                        h14_note = (
                            "Executed through real orchestrator.investigate(agent_provider=ScriptedMultiRoundTestProvider). "
                            f"NOT a live LLM run ({reason})."
                        )
                    manifest_entries.append(
                        _write_trace_bundle(
                            traces_dir,
                            "h14-misleading-gateway",
                            pkg14,
                            pkg14.audit.model_dump(),
                            report(pkg14),
                            execution_mode=h14_mode,
                            notes=h14_note,
                        )
                    )
        finally:
            database.engine.dispose()

    manifest_entries.extend(_collect_live_trace_entries(traces_dir))
    manifest = {
        "schema_version": "1.0",
        "traces": manifest_entries,
        "approval_package": approval_meta,
    }
    _write_lf(
        traces_dir / "manifest.json",
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Relay submission traces and approval package.")
    parser.add_argument("--mode", choices=["mock", "openai"], default="mock")
    args = parser.parse_args()
    manifest = export_all(args.mode)
    print(json.dumps({
        "traces": [
            {
                "name": t["name"],
                "mode": t["execution_mode"],
                "status": t["incident_status"],
                "domain": t["failure_domain"],
                "changes_applied": t["changes_applied"],
            }
            for t in manifest["traces"]
        ],
        "approval_package": manifest["approval_package"],
    }, indent=2))


if __name__ == "__main__":
    main()
