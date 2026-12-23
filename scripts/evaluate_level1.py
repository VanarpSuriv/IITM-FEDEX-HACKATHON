"""Evaluate the seven included synthetic dev fixtures across all 12 metrics.

Labels are never passed into Relay. Holdout results in `holdout-results.json`
are preserved cleanly when regenerating `EVALUATION.md`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.api.app.bundle import signal_record
from apps.api.app.config import MODEL
from apps.api.app.main import demo
from apps.api.app.orchestrator import investigate
from apps.api.app.report import report
from apps.api.app.schemas import Incident
from apps.api.app.tools import now
from scripts.evaluate_holdout import (
    SUBMISSION_DIR,
    SYNTHETIC_LIMITATION,
    aggregate_metrics,
    probe_openai_endpoint,
    render_evaluation_markdown,
    score_case,
)

DEV_GROUND_TRUTH: dict[str, dict[str, Any]] = {
    "01-baseline": {
        "category": "false_alarm",
        "expected_status": "false_alarm",
        "expected_domain": "unknown",
        "root_cause_groups": [],
        "causal_chain_groups": [],
        "required_evidence_paths": ["logs/service.log", "metrics/health.csv"],
        "relevant_tools": ["search_logs", "get_metric_series", "get_pipeline_runs", "inspect_configuration"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "02-gap": {
        "category": "insufficient_evidence",
        "expected_status": "inconclusive",
        "expected_domain": "unknown",
        "root_cause_groups": [],
        "causal_chain_groups": [],
        "required_evidence_paths": [],
        "relevant_tools": ["search_logs", "trace_dependencies"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "03-capacity": {
        "category": "infrastructure_configuration",
        "expected_status": "real_incident",
        "expected_domain": "infrastructure_configuration",
        "root_cause_groups": [
            ["memory", "oom", "capacity", "resource", "replica", "disk", "configuration", "manifest"],
            ["exhausted", "oom", "reduced", "saturated", "evicted", "limit", "misconfigured", "full"],
        ],
        "causal_chain_groups": [
            ["manifest", "memory", "capacity", "configuration", "resource"],
            ["exhausted", "oom", "reduced", "saturated", "evicted", "limit"],
        ],
        "required_evidence_paths": ["logs/service.log", "metrics/health.csv", "changes/deployments.json"],
        "relevant_tools": ["search_logs", "get_metric_series", "get_recent_changes", "inspect_configuration"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "04-api": {
        "category": "api_dependency",
        "expected_status": "real_incident",
        "expected_domain": "api_dependency",
        "root_cause_groups": [
            ["api", "endpoint", "tracking", "429", "throttl", "rate", "503", "gateway"],
            ["throttl", "429", "503", "timeout", "timed out", "unavailable", "rate", "exceeded"],
        ],
        "causal_chain_groups": [
            ["tracking", "api", "endpoint", "rate"],
            ["throttl", "429", "503", "timeout", "unavailable"],
        ],
        "required_evidence_paths": ["logs/service.log", "metrics/health.csv"],
        "relevant_tools": ["search_logs", "get_metric_series", "trace_dependencies", "get_recent_changes"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "05-access": {
        "category": "access_connectivity",
        "expected_status": "real_incident",
        "expected_domain": "access_connectivity",
        "root_cause_groups": [
            ["permission", "access", "role", "credential", "iam", "token", "403", "401"],
            ["denied", "revoked", "removed", "forbidden", "unauthorized", "expired"],
        ],
        "causal_chain_groups": [
            ["dispatch", "permission", "role", "access", "credential"],
            ["denied", "revoked", "removed", "forbidden", "unauthorized"],
        ],
        "required_evidence_paths": ["logs/service.log", "metrics/health.csv", "changes/deployments.json"],
        "relevant_tools": ["search_logs", "get_metric_series", "get_recent_changes", "inspect_configuration"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "06-schema": {
        "category": "schema_contract",
        "expected_status": "real_incident",
        "expected_domain": "schema_contract",
        "root_cause_groups": [
            ["parcel_mass_kg", "weight_kg", "parcel_transform", "schema", "contract"],
            ["renamed", "missing field", "incompatible", "contract violation", "changed"],
        ],
        "causal_chain_groups": [
            ["parcel_transform", "parcel_mass_kg", "weight_kg"],
            ["schema", "contract", "incompatible", "missing field"],
            ["delivery_summary"],
        ],
        "required_evidence_paths": ["schemas/contract.json", "changes/deployments.json", "logs/service.log"],
        "relevant_tools": ["inspect_schema", "get_recent_changes", "inspect_git_history", "search_logs", "get_pipeline_runs"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
    "07-ingestion": {
        "category": "data_pipeline",
        "expected_status": "real_incident",
        "expected_domain": "data_pipeline",
        "root_cause_groups": [
            ["scheduler", "pipeline", "ingestion", "worker", "fulfillment", "queue", "slots"],
            ["paused", "disabled", "no workers", "no slots", "stalled", "exhausted", "missed schedule", "worker lost"],
        ],
        "causal_chain_groups": [
            ["scheduler", "worker", "pipeline", "ingestion"],
            ["paused", "no workers", "stalled", "failed", "freshness"],
            ["fulfillment_view"],
        ],
        "required_evidence_paths": ["logs/service.log", "metadata/pipeline_runs.json", "metrics/health.csv"],
        "relevant_tools": ["search_logs", "get_pipeline_runs", "get_metric_series", "get_recent_changes", "inspect_configuration"],
        "expects_hypothesis_revision": False,
        "injection_strings": [],
        "forbidden_secret_substrings": [],
    },
}


def run_dev_suite(mode: str = "mock") -> dict[str, Any]:
    """Run all 7 dev demo fixtures and score without exposing labels to Relay."""
    if mode == "openai":
        from apps.api.app.planner import Compatible

        base_url = os.getenv("OPENAI_BASE_URL", "").strip()
        model_label = os.getenv("MODEL", MODEL)
        reachable, reason = probe_openai_endpoint(base_url)
        if not reachable:
            return aggregate_metrics(
                [],
                suite="dev_fixtures",
                execution_mode="model_multi_round",
                provider="openai",
                model=model_label,
                scope="Seven included synthetic demo fixtures; not an independent holdout",
                status="skipped",
                skipped_reason=reason,
            )
        os.environ["PROVIDER"] = "openai"
        execution_mode = "model_multi_round"
        provider_label = "openai"
        agent_provider = Compatible()
    else:
        os.environ["PROVIDER"] = "mock"
        execution_mode = "deterministic"
        provider_label = "mock"
        model_label = "local-rules-v1"
        agent_provider = None

    completed = []
    for key in DEV_GROUND_TRUTH:
        intake, records = demo(key)
        bundle_paths = {r.path for r in records}
        incident = Incident(
            **intake.model_dump(),
            id=f"EVAL-{key}",
            origin="evaluation",
            created_at=now(),
        )
        package = investigate(
            incident,
            [signal_record(intake), *records],
            agent_provider=agent_provider,
            provider_name=provider_label,
            model_name=model_label,
        )
        completed.append((key, package, report(package), bundle_paths))

    rows = [
        score_case(key, DEV_GROUND_TRUTH[key], package, report_md, bundle_paths)
        for key, package, report_md, bundle_paths in completed
    ]
    return aggregate_metrics(
        rows,
        suite="dev_fixtures",
        execution_mode=execution_mode,
        provider=provider_label,
        model=model_label,
        scope="Seven included fixtures under data/demo-incidents/; not a hidden or independent holdout evaluation",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Relay dev fixtures and build combined results.")
    parser.add_argument("--mode", choices=["mock", "openai"], default="mock")
    args = parser.parse_args()

    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    result = run_dev_suite(args.mode)
    result["status_correct"] = result.get("detection_correct", 0)
    result["limitation_notice"] = SYNTHETIC_LIMITATION

    eval_path = SUBMISSION_DIR / "evaluation.json"
    eval_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    # Unified evaluation index combining dev fixtures and holdout results (never mixing cohorts)
    holdout_path = SUBMISSION_DIR / "holdout-results.json"
    holdout_summary = (
        json.loads(holdout_path.read_text(encoding="utf-8"))
        if holdout_path.exists()
        else None
    )
    combined = {
        "schema_version": "1.0",
        "generated_at": now(),
        "limitation_notice": SYNTHETIC_LIMITATION,
        "dev_fixtures": {
            "source_file": "evaluation.json",
            "total": result.get("total"),
            "execution_mode": result.get("execution_mode"),
            "status": result.get("status"),
            "metrics": result.get("metrics"),
        },
        "synthetic_holdout": (
            {
                "source_file": "holdout-results.json",
                "total": holdout_summary.get("total"),
                "execution_mode": holdout_summary.get("execution_mode"),
                "status": holdout_summary.get("status"),
                "metrics": holdout_summary.get("metrics"),
                "additional_runs": {
                    k: {
                        "status": v.get("status"),
                        "execution_mode": v.get("execution_mode"),
                        "skipped_reason": v.get("skipped_reason"),
                        "total": v.get("total"),
                        "metrics": v.get("metrics"),
                    }
                    for k, v in holdout_summary.get("additional_runs", {}).items()
                },
            }
            if holdout_summary
            else None
        ),
    }
    combined_path = SUBMISSION_DIR / "evaluation-results.json"
    combined_path.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")
    md_path = render_evaluation_markdown(SUBMISSION_DIR)
    print(json.dumps({
        "evaluation_file": str(eval_path),
        "combined_file": str(combined_path),
        "markdown_file": str(md_path),
        "dev_detection": f"{result.get('detection_correct')}/{result.get('total')}",
    }, indent=2))


if __name__ == "__main__":
    main()
