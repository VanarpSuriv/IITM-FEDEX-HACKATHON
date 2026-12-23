"""Final Level 1 submission preflight validator.

Runs all 15 required submission checks against the repository and
`submission/level-1/` artifacts, and emits both:
- `submission/level-1/PREFLIGHT-REPORT.md`
- `submission/level-1/preflight-results.json`
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.api.app import main as api_main
from apps.api.app.schemas import Approval, Package
from apps.api.app.tools import TOOLS

SUBMISSION_DIR = ROOT / "submission" / "level-1"
TRACES_DIR = SUBMISSION_DIR / "traces"
APPROVALS_DIR = SUBMISSION_DIR / "approvals"
PPTX_PATH = SUBMISSION_DIR / "Relay-Level1-Deck.pptx"
DESIGN_PATH = SUBMISSION_DIR / "DESIGN.md"

SKIP_SCAN_DIRS = frozenset(
    {
        ".git",
        ".gradle",
        "build",
        "node_modules",
        "tmp",
        ".temp",
        "dictionaries",
        "release",
        ".venv",
        ".next",
        "out",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "artifacts",
    }
)

# Real secret patterns (never printing matched secret values).
REAL_SECRET_RE = re.compile(
    r"(?:sk-(?:proj-|live-|test-)?[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)


def _find_browser() -> str | None:
    candidates = [
        os.getenv("BROWSER_PATH", ""),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def _render_design_pdf_pages(md_text: str) -> tuple[int | None, str]:
    """Render DESIGN.md cleanly to A4 PDF via headless browser if present, returning page count."""
    browser = _find_browser()
    if not browser:
        words = len(md_text.split())
        approx = max(1, (words + 449) // 450)
        return approx, f"Estimated from word count ({words} words; headless browser unavailable)"

    lines_html: list[str] = []
    in_code = False
    for ln in md_text.splitlines():
        if ln.strip().startswith("```"):
            in_code = not in_code
            lines_html.append("<pre>" if in_code else "</pre>")
            continue
        if in_code:
            lines_html.append(html.escape(ln))
        elif ln.startswith("# "):
            lines_html.append(f"<h1>{html.escape(ln[2:])}</h1>")
        elif ln.startswith("## "):
            lines_html.append(f"<h2>{html.escape(ln[3:])}</h2>")
        elif ln.startswith("### "):
            lines_html.append(f"<h3>{html.escape(ln[4:])}</h3>")
        elif ln.startswith("---"):
            lines_html.append("<hr/>")
        elif ln.strip():
            lines_html.append(f"<p>{html.escape(ln)}</p>")

    doc_html = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "@page{size:A4;margin:14mm 15mm;}"
        "body{font:9.5pt/1.35 'Segoe UI',Arial,sans-serif;color:#111;}"
        "h1{font-size:14pt;margin:0 0 6pt;} h2{font-size:11pt;margin:8pt 0 3pt;} h3{font-size:9.8pt;margin:6pt 0 2pt;}"
        "p{margin:2pt 0;} pre{font:8pt/1.2 Consolas,monospace;background:#f5f5f5;padding:4pt;border-radius:3pt;white-space:pre-wrap;margin:4pt 0;}"
        "</style></head><body>" + "\n".join(lines_html) + "</body></html>"
    )
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "design.html"
        pp = Path(td) / "design.pdf"
        hp.write_text(doc_html, encoding="utf-8")
        subprocess.run(
            [browser, "--headless", "--disable-gpu", f"--print-to-pdf={pp}", hp.as_uri()],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        pdf_bytes = pp.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
    return pages, f"Rendered to A4 PDF via {Path(browser).name}"


def _check_pptx(path: Path) -> tuple[bool, str, dict[str, Any]]:
    if not path.exists():
        return False, "Relay-Level1-Deck.pptx is missing.", {}
    try:
        with zipfile.ZipFile(path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                return False, f"Corrupt ZIP entry in PPTX: {bad}", {}
            names = zf.namelist()
            slide_names = sorted(
                (n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                key=lambda n: int(re.search(r"(\d+)", n).group(1)),
            )
            empty_text: list[int] = []
            empty_notes: list[int] = []
            for idx, sname in enumerate(slide_names, 1):
                root = ET.fromstring(zf.read(sname))
                texts = [el.text.strip() for el in root.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
                if not texts:
                    empty_text.append(idx)
                nname = f"ppt/notesSlides/notesSlide{idx}.xml"
                if nname not in names:
                    empty_notes.append(idx)
                else:
                    nroot = ET.fromstring(zf.read(nname))
                    ntexts = [el.text.strip() for el in nroot.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
                    if not ntexts:
                        empty_notes.append(idx)
    except Exception as exc:
        return False, f"Failed to inspect PPTX ({type(exc).__name__}: {exc})", {}

    ok = len(slide_names) == 9 and not empty_text and not empty_notes
    detail = {
        "size_bytes": path.stat().st_size,
        "slides": len(slide_names),
        "empty_text_slides": empty_text,
        "empty_notes_slides": empty_notes,
    }
    msg = (
        f"Valid 9-slide PPTX ({detail['size_bytes']} B), all slides have text and speaker notes."
        if ok
        else f"Invalid PPTX structure: {detail}"
    )
    return ok, msg, detail


def run_preflight() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(num: int, name: str, passed: bool, detail: str, extra: Any = None) -> None:
        item: dict[str, Any] = {"id": num, "name": name, "passed": passed, "detail": detail}
        if extra is not None:
            item["extra"] = extra
        checks.append(item)

    # 1. Required source files exist
    required_files = [
        "apps/api/app/main.py",
        "apps/api/app/orchestrator.py",
        "apps/api/app/planner.py",
        "apps/api/app/agent_contracts.py",
        "apps/api/app/analysis.py",
        "apps/api/app/tools.py",
        "apps/api/app/safety.py",
        "apps/api/app/bundle.py",
        "apps/api/app/airflow.py",
        "apps/api/app/schemas.py",
        "apps/api/app/report.py",
        "apps/api/app/config.py",
        "apps/api/app/database.py",
        "apps/web/app/page.tsx",
        "apps/web/app/intake.tsx",
        "apps/web/app/workspace.tsx",
        "apps/web/app/shared.tsx",
        "apps/web/app/globals.css",
        "start.py",
        "requirements.txt",
        "Dockerfile",
        "docker-compose.yml",
        "compose.ollama.yml",
        "data/playbooks/domains.yaml",
        "scripts/evaluate_level1.py",
        "scripts/evaluate_holdout.py",
        "scripts/export_submission_traces.py",
        "scripts/build_deck.py",
    ]
    missing_src = [p for p in required_files if not (ROOT / p).is_file()]
    add(1, "Required source files", not missing_src, "All 28 core source/build files present." if not missing_src else f"Missing: {missing_src}")

    # 2. README and one-command startup instructions
    root_readme = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").is_file() else ""
    sub_readme = (SUBMISSION_DIR / "README.md").read_text(encoding="utf-8") if (SUBMISSION_DIR / "README.md").is_file() else ""
    c2 = bool(root_readme and sub_readme and "python start.py" in root_readme and "python start.py" in sub_readme)
    add(2, "README & one-command startup", c2, "Root README.md and submission README.md document `python start.py`.")

    # 3. DESIGN.md exists and fits <= 4 printed pages when rendered
    if DESIGN_PATH.is_file():
        d_text = DESIGN_PATH.read_text(encoding="utf-8")
        pages, p_note = _render_design_pdf_pages(d_text)
        c3 = pages is not None and 1 <= pages <= 4
        add(3, "Design document <= 4 pages", c3, f"{pages} page(s), {len(d_text.split())} words ({p_note}).", {"pages": pages, "words": len(d_text.split())})
    else:
        add(3, "Design document <= 4 pages", False, "submission/level-1/DESIGN.md is missing.")

    # 4. DEMO.md
    demo_ok = (SUBMISSION_DIR / "DEMO.md").is_file() and (SUBMISSION_DIR / "DEMO.md").stat().st_size > 200
    add(4, "Demo guide", demo_ok, "submission/level-1/DEMO.md present." if demo_ok else "Missing or empty DEMO.md")

    # 5. USAGE.md
    usage_ok = (SUBMISSION_DIR / "USAGE.md").is_file() and (SUBMISSION_DIR / "USAGE.md").stat().st_size > 200
    add(5, "Usage declaration", usage_ok, "submission/level-1/USAGE.md present." if usage_ok else "Missing or empty USAGE.md")

    # 6. EVALUATION.md & evaluation-results.json
    eval_md_ok = (SUBMISSION_DIR / "EVALUATION.md").is_file() and (SUBMISSION_DIR / "EVALUATION.md").stat().st_size > 200
    eval_json_ok = (SUBMISSION_DIR / "evaluation-results.json").is_file() and (SUBMISSION_DIR / "holdout-results.json").is_file()
    add(6, "Evaluation reports", eval_md_ok and eval_json_ok, "EVALUATION.md, evaluation-results.json, and holdout-results.json present.")

    # 7-9. Traces, manifest completeness, and raw-byte SHA-256 parity
    manifest_path = TRACES_DIR / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest.get("traces", [])
        indexed_pkgs = {e["files"][0] for e in entries if e.get("files")}
        disk_pkgs = {p.name for p in TRACES_DIR.glob("*-package.json")}
        modes_seen = set()
        statuses_seen = set()
        missing_trace_files: list[str] = []
        sha_mismatches: list[str] = []
        invalid_pkgs: list[str] = []
        for entry in entries:
            for fn in entry.get("files", []):
                if not (TRACES_DIR / fn).is_file():
                    missing_trace_files.append(fn)
            if entry.get("files"):
                pkg_file = TRACES_DIR / entry["files"][0]
                if pkg_file.is_file():
                    raw_bytes = pkg_file.read_bytes()
                    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
                    if actual_sha != entry.get("package_sha256"):
                        sha_mismatches.append(entry["name"])
                    try:
                        parsed_pkg = Package.model_validate_json(raw_bytes.decode("utf-8"))
                        modes_seen.add(parsed_pkg.usage.mode)
                        statuses_seen.add(parsed_pkg.diagnosis.status)
                    except Exception as exc:
                        invalid_pkgs.append(f"{entry['name']}:{type(exc).__name__}")
        unindexed = sorted(disk_pkgs - indexed_pkgs)
        c7 = {"likely", "false_alarm", "inconclusive"}.issubset(statuses_seen) and any(
            e.get("name") == "h14-misleading-gateway" for e in entries
        )
        add(7, "Required trace categories", c7, f"Statuses={sorted(statuses_seen)}, modes={sorted(modes_seen)}, count={len(entries)}.")
        c8 = not missing_trace_files and not unindexed and not invalid_pkgs
        add(8, "Trace manifest references", c8, f"All {len(entries)} indexed trace triples exist and validate cleanly." if c8 else f"missing={missing_trace_files} unindexed={unindexed} invalid={invalid_pkgs}")
        c9 = not sha_mismatches and len(entries) > 0
        add(9, "Trace SHA-256 parity", c9, f"{len(entries)}/{len(entries)} package SHA-256 digests match exact file bytes." if c9 else f"SHA mismatches: {sha_mismatches}")
    else:
        add(7, "Required trace categories", False, "traces/manifest.json missing.")
        add(8, "Trace manifest references", False, "traces/manifest.json missing.")
        add(9, "Trace SHA-256 parity", False, "traces/manifest.json missing.")

    # 10. Approval JSON and Markdown correspond to same persisted package
    ap_json_path = APPROVALS_DIR / "07-ingestion-approval-package.json"
    ap_md_path = APPROVALS_DIR / "07-ingestion-approval-package.md"
    if ap_json_path.is_file() and ap_md_path.is_file():
        ap_j = json.loads(ap_json_path.read_text(encoding="utf-8"))
        ap_m = ap_md_path.read_text(encoding="utf-8")
        trace_07 = TRACES_DIR / "07-ingestion-package.json"
        trace_sha = hashlib.sha256(trace_07.read_bytes()).hexdigest() if trace_07.is_file() else ""
        c10 = (
            ap_j.get("package_sha256") == trace_sha
            and trace_sha in ap_m
            and ap_j.get("changes_applied") is False
            and ap_j.get("recommendation_status") == "proposed_not_applied"
            and ap_j.get("package", {}).get("incident", {}).get("id") in ap_m
        )
        add(10, "Approval JSON/Markdown parity", c10, f"Matches 07-ingestion package ({trace_sha[:12]}...), changes_applied=False, proposed_not_applied.")
    else:
        add(10, "Approval JSON/Markdown parity", False, "Missing approval JSON or Markdown.")

    # 11. Valid 9-slide PPTX
    ok11, msg11, extra11 = _check_pptx(PPTX_PATH)
    add(11, "9-slide PPTX", ok11, msg11, extra11)

    # 12. No missing relative doc links
    doc_files = [
        ROOT / "README.md",
        ROOT / "PROJECT_REPORT.md",
        *sorted((ROOT / "docs").glob("*.md")),
        *sorted(SUBMISSION_DIR.glob("*.md")),
    ]
    broken_links: list[str] = []
    link_count = 0
    for df in doc_files:
        txt = df.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)", txt):
            tgt = m.group(1).strip()
            if tgt.startswith(("http://", "https://", "mailto:", "#")):
                continue
            link_count += 1
            if not (df.parent / tgt).resolve().exists():
                broken_links.append(f"{df.relative_to(ROOT)} -> {tgt}")
    add(12, "Documentation links", not broken_links, f"Checked {link_count} relative links; 0 missing." if not broken_links else f"Broken: {broken_links}")

    # 13. No real secrets in submission files or source files
    secret_hits: list[str] = []
    scanned = 0
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_SCAN_DIRS]
        for fn in files:
            p = Path(root) / fn
            if p.suffix.lower() in {".png", ".jpg", ".pptx", ".zip", ".db", ".pyc", ".woff2"}:
                continue
            scanned += 1
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for idx, line in enumerate(content.splitlines(), 1):
                if REAL_SECRET_RE.search(line):
                    rel = p.relative_to(ROOT).as_posix()
                    # Allow explicit synthetic redaction tests / isolated holdout probe fixtures.
                    if rel in {
                        "apps/api/tests/test_relay.py",
                        "apps/api/tests/test_security_hardening.py",
                        "data/holdout-incidents/ground_truth.json",
                        "data/holdout-incidents/cases/h15-hybrid-injection/logs/service.log",
                        "data/holdout-incidents/cases/h16-secret-leak-probe/logs/service.log",
                        "scripts/preflight_level1.py",
                    }:
                        continue
                    secret_hits.append(f"{rel}:{idx}")
    add(13, "No exposed secrets", not secret_hits, f"Scanned {scanned} text files; 0 exposed secrets in submission or runtime code." if not secret_hits else f"Hits: {secret_hits}")

    # 14. No false real-model success claims
    live_res_path = ROOT / "artifacts" / "live-verification-result.json"
    live_pkg_path = TRACES_DIR / "live-ollama-h14-misleading-gateway-package.json"
    live_outcome = None
    if live_pkg_path.is_file():
        live_outcome = json.loads(live_pkg_path.read_text(encoding="utf-8"))["diagnosis"]["outcome"]
    elif live_res_path.is_file():
        live_outcome = json.loads(live_res_path.read_text(encoding="utf-8")).get("run", {}).get("diagnosis", {}).get("outcome")

    eval_data = json.loads((SUBMISSION_DIR / "holdout-results.json").read_text(encoding="utf-8")) if (SUBMISSION_DIR / "holdout-results.json").is_file() else {}
    live_eval_status = (eval_data.get("additional_runs") or {}).get("model_multi_round", {}).get("status")
    false_claims: list[str] = []
    if live_outcome == "inconclusive" or live_eval_status == "skipped":
        for df in [SUBMISSION_DIR / "README.md", SUBMISSION_DIR / "LIVE-VERIFICATION.md", SUBMISSION_DIR / "EVALUATION.md", ROOT / "README.md", ROOT / "PROJECT_REPORT.md"]:
            if not df.is_file():
                continue
            txt = df.read_text(encoding="utf-8")
            if re.search(r"live-model multi-round (?:diagnosis )?(?:passed|completed|succeeded)", txt, re.IGNORECASE):
                false_claims.append(df.name)
    add(14, "Honest model reporting", not false_claims, f"No false real-model completion claims (live h14 outcome={live_outcome}, holdout live={live_eval_status})." if not false_claims else f"Suspicious claims in: {false_claims}")

    # 15. No write-capable remediation execution functionality
    bad_tools = [t for t in TOOLS if not t.startswith(("get_", "inspect_", "search_", "trace_", "read_"))]
    routes = list(api_main.app.openapi()["paths"].keys())
    bad_routes = [r for r in routes if r.endswith(("/execute", "/deploy", "/restart", "/apply", "/remediate"))]
    approval_ok = Approval().changes_applied is False
    c15 = not bad_tools and not bad_routes and approval_ok
    add(15, "Read-only & no remediation execution", c15, f"All {len(TOOLS)} tools read-only; {len(routes)} OpenAPI routes have 0 execution endpoints; Approval.changes_applied=False.")

    passed_count = sum(1 for c in checks if c["passed"])
    report_obj = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed_count,
        "total": len(checks),
        "all_passed": passed_count == len(checks),
        "checks": checks,
    }
    return report_obj


def render_preflight_md(data: dict[str, Any]) -> str:
    lines = [
        "# Relay Level 1 — Submission Preflight Report",
        "",
        f"> Generated: `{data['generated_at']}` · **Result:** `{data['passed']}/{data['total']}` checks passed (`all_passed={str(data['all_passed']).lower()}`).",
        "> Unavailable live external services (Airflow server, GPU/hosted live LLM) are never marked live-verified.",
        "",
        "| # | Check | Status | Details |",
        "| ---: | --- | :---: | --- |",
    ]
    for c in data["checks"]:
        status = "PASS" if c["passed"] else "FAIL"
        detail = str(c["detail"]).replace("|", "/")
        lines.append(f"| {c['id']} | {c['name']} | **{status}** | {detail} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    data = run_preflight()
    (SUBMISSION_DIR / "preflight-results.json").write_bytes(
        (json.dumps(data, indent=2, ensure_ascii=False) + "\n").replace("\r\n", "\n").encode("utf-8")
    )
    (SUBMISSION_DIR / "PREFLIGHT-REPORT.md").write_bytes(
        render_preflight_md(data).replace("\r\n", "\n").encode("utf-8")
    )
    print(json.dumps({"passed": data["passed"], "total": data["total"], "all_passed": data["all_passed"]}, indent=2))
    if not data["all_passed"]:
        for c in data["checks"]:
            if not c["passed"]:
                print(f"FAIL [{c['id']}] {c['name']}: {c['detail']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
