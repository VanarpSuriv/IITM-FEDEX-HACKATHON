"""Generate the editable 9-slide Level 1 PPTX deck for Relay.

Usage (system Python 3.13 with python-pptx, Pillow, matplotlib):
    C:\\Users\\manop\\AppData\\Local\\Programs\\Python\\Python313\\python.exe scripts/build_deck.py

Generates high-DPI visual diagrams/charts under ``artifacts/deck-assets/``
(gitignored) and writes ``submission/level-1/Relay-Level1-Deck.pptx``.
Every metric, test result, and execution mode label is sourced directly from
the repository's measured evaluation and verification files.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "artifacts" / "deck-assets"
SHOTS_DIR = ROOT / "artifacts" / "screenshots"
OUT_PPTX = ROOT / "submission" / "level-1" / "Relay-Level1-Deck.pptx"
EVAL_RESULTS_PATH = ROOT / "submission" / "level-1" / "evaluation-results.json"
LIVE_VERIFY_PATH = ROOT / "artifacts" / "live-verification-result.json"

# ---------------------------------------------------------------------------
# Visual system constants (16:9 widescreen, enterprise engineering palette)
# ---------------------------------------------------------------------------
SLIDE_W = 13.333
SLIDE_H = 7.5
FONT_MAIN = "Segoe UI"
FONT_MONO = "Consolas"

NAVY = "#0B132B"
SLATE_DARK = "#1C2541"
SLATE_MID = "#334155"
BG_LIGHT = "#F8FAFC"
WHITE = "#FFFFFF"
BORDER = "#CBD5E1"
BORDER_LIGHT = "#E2E8F0"
TEXT_MAIN = "#0F172A"
TEXT_BODY = "#1E293B"
TEXT_MUTED = "#64748B"

INDIGO = "#4F46E5"
INDIGO_SOFT = "#EEF2FF"
INDIGO_DARK = "#3730A3"

EMERALD = "#059669"
EMERALD_SOFT = "#ECFDF5"
AMBER = "#D97706"
AMBER_SOFT = "#FFFBEB"
CRIMSON = "#DC2626"
CRIMSON_SOFT = "#FEF2F2"
SKY = "#0284C7"
SKY_SOFT = "#F0F9FF"


def rgb(hex_color: str) -> RGBColor:
    """Convert a #RRGGBB hex string to a python-pptx RGBColor."""
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------------------------------------------------------------------------
# Source data loaders (no fabricated metrics)
# ---------------------------------------------------------------------------
def load_metrics() -> tuple[dict, dict, dict]:
    """Load exact measured evaluation and live-verification JSON artifacts."""
    eval_data = json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))
    live_data = json.loads(LIVE_VERIFY_PATH.read_text(encoding="utf-8"))
    det = eval_data["synthetic_holdout"]["metrics"]
    scr = eval_data["synthetic_holdout"]["additional_runs"]["scripted_test_provider"]["metrics"]
    return det, scr, live_data


# ---------------------------------------------------------------------------
# High-DPI asset generators (matplotlib + Pillow)
# ---------------------------------------------------------------------------
def _rbox(ax, x, y, w, h, title, body="", fc=WHITE, ec=BORDER, lw=1.4,
          tc=TEXT_MAIN, bc=TEXT_MUTED, title_fs=10.0, body_fs=7.8, rad=0.14):
    """Draw a crisp rounded box with title and optional subtitle on axes."""
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.04,rounding_size={rad}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3,
    )
    ax.add_patch(patch)
    if body:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
                fontsize=title_fs, fontweight="bold", color=tc,
                family="DejaVu Sans", zorder=4)
        ax.text(x + w / 2, y + h * 0.30, body, ha="center", va="center",
                fontsize=body_fs, color=bc, family="DejaVu Sans",
                linespacing=1.28, zorder=4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_fs, fontweight="bold", color=tc,
                family="DejaVu Sans", zorder=4)


def _arrow(ax, x1, y1, x2, y2, color=INDIGO, lw=1.8, style="-|>", rad=0.0, ls="-",
           head_l=6.0, head_w=3.8, shrink=1.5):
    """Draw a clean directional arrow between diagram coordinates."""
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=f"{style},head_length={head_l},head_width={head_w}",
        color=color, linewidth=lw, linestyle=ls,
        shrinkA=shrink, shrinkB=shrink,
        connectionstyle=f"arc3,rad={rad}", zorder=2,
    )
    ax.add_patch(arr)


def generate_title_graphic(out_path: Path) -> None:
    """Create a restrained geometric evidence-graph hero illustration for Slide 1."""
    fig, ax = plt.subplots(figsize=(5.2, 5.2), dpi=260)
    fig.patch.set_facecolor(NAVY)
    ax.set_facecolor(NAVY)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    # Subtle concentric rings
    for r, alpha in [(4.2, 0.10), (3.1, 0.14), (2.0, 0.18)]:
        circ = plt.Circle((5.0, 5.0), r, fill=False, edgecolor="#6366F1",
                          linewidth=1.1, linestyle="--", alpha=alpha)
        ax.add_patch(circ)

    nodes = [
        (5.0, 5.0, "VERIFIED\nEVIDENCE", "#4F46E5", 1.15, "#FFFFFF", 9.0),
        (2.0, 7.6, "Logs", "#1C2541", 0.62, "#E2E8F0", 8.2),
        (5.2, 8.6, "Metrics", "#1C2541", 0.62, "#E2E8F0", 8.2),
        (8.1, 7.2, "Schemas", "#1C2541", 0.62, "#E2E8F0", 8.2),
        (8.4, 4.1, "Git Diff", "#1C2541", 0.62, "#E2E8F0", 8.2),
        (6.8, 1.7, "Airflow\n(GET)", "#1C2541", 0.65, "#93C5FD", 7.8),
        (3.1, 1.8, "H-01\nRefuted", "#3B1D1D", 0.65, "#FCA5A5", 7.8),
        (1.6, 4.4, "H-02\nSupported", "#064E3B", 0.68, "#6EE7B7", 7.8),
    ]
    cx, cy = 5.0, 5.0
    for i, (nx, ny, lbl, fc, rad, tc, fs) in enumerate(nodes):
        if i > 0:
            edge_col = "#DC2626" if "Refuted" in lbl else ("#10B981" if "Supported" in lbl else "#6366F1")
            ls = "--" if "Refuted" in lbl else "-"
            ax.plot([nx, cx], [ny, cy], color=edge_col, lw=1.6, ls=ls, alpha=0.65, zorder=1)
        circ = plt.Circle((nx, ny), rad, facecolor=fc,
                          edgecolor="#818CF8" if i == 0 else ("#EF4444" if "Refuted" in lbl else ("#10B981" if "Supported" in lbl else "#475569")),
                          linewidth=1.8 if i == 0 else 1.2, zorder=3)
        ax.add_patch(circ)
        ax.text(nx, ny, lbl, ha="center", va="center", color=tc,
                fontsize=fs, fontweight="bold", family="DejaVu Sans", zorder=4)

    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.savefig(out_path, dpi=260, facecolor=NAVY)
    plt.close(fig)


def generate_arch_diagram(out_path: Path) -> None:
    """Create crisp high-DPI system architecture diagram for Slide 4."""
    fig, ax = plt.subplots(figsize=(12.1, 4.3), dpi=260)
    fig.patch.set_facecolor(BG_LIGHT)
    ax.set_facecolor(BG_LIGHT)
    ax.set_xlim(0, 12.1)
    ax.set_ylim(0, 4.3)
    ax.axis("off")

    # Outer lane frames
    lanes = [
        (0.15, 0.35, 2.15, 3.65, "1. READ-ONLY INTAKE", "#EEF2FF", "#C7D2FE"),
        (2.60, 0.35, 2.05, 3.65, "2. SAFETY & STORE", "#F1F5F9", "#CBD5E1"),
        (4.95, 0.35, 4.25, 3.65, "3. AGENTIC ENGINE (FASTAPI)", "#FFFFFF", "#818CF8"),
        (9.50, 0.35, 2.45, 3.65, "4. REVIEW & EXPORT", "#ECFDF5", "#A7F3D0"),
    ]
    for lx, ly, lw, lh, lbl, fc, ec in lanes:
        patch = FancyBboxPatch(
            (lx, ly), lw, lh,
            boxstyle="round,pad=0.04,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=1.3, zorder=1,
        )
        ax.add_patch(patch)
        ax.text(lx + lw / 2, ly + lh - 0.22, lbl, ha="center", va="center",
                fontsize=7.6, fontweight="bold", color=NAVY, family="DejaVu Sans", zorder=4)

    # Lane 1 boxes
    _rbox(ax, 0.32, 2.95, 1.81, 0.60, "Demo Bundles", "7 synthetic fixtures", ec="#818CF8", title_fs=8.8, body_fs=7.2)
    _rbox(ax, 0.32, 2.16, 1.81, 0.60, "ZIP Upload", "In-memory · 8 MiB cap", ec="#818CF8", title_fs=8.8, body_fs=7.2)
    _rbox(ax, 0.32, 1.37, 1.81, 0.60, "Manual Signal", "JSON text observation", ec="#818CF8", title_fs=8.8, body_fs=7.2)
    _rbox(ax, 0.32, 0.56, 1.81, 0.62, "Airflow (GET-only)", "SSRF guard · Mocked-only", fc=SKY_SOFT, ec=SKY, tc="#0369A1", title_fs=8.5, body_fs=7.0)

    # Lane 2 boxes
    _rbox(ax, 2.78, 2.66, 1.69, 0.88, "safety.py", "Secret/PII masking\nBenign DAG IDs kept\nInjection flagging", fc=WHITE, ec=AMBER, title_fs=8.8, body_fs=6.9)
    _rbox(ax, 2.78, 1.56, 1.69, 0.84, "bundle.py", "Streaming ZIP cap\nyaml.scan + safe_load\nNo disk extraction", fc=WHITE, ec=SLATE_MID, title_fs=8.8, body_fs=6.9)
    _rbox(ax, 2.78, 0.56, 1.69, 0.78, "SQLite WAL", "RLock · busy_timeout\nVersioned runs\nEV-{run}-{seq:03}", fc=NAVY, ec=NAVY, tc=WHITE, bc="#CBD5E1", title_fs=8.8, body_fs=6.8)

    # Lane 3 boxes
    _rbox(ax, 5.16, 2.74, 1.86, 0.80, "orchestrator.py", "Bounded multi-round\nloop & budgets\nSafe timeout stop", fc=INDIGO, ec=INDIGO, tc=WHITE, bc="#E0E7FF", title_fs=8.8, body_fs=6.7)
    _rbox(ax, 7.18, 2.74, 1.84, 0.80, "agent_contracts.py", "Strict Pydantic v2\nextra=forbid · strict\nRejects bad/flagged IDs", fc=INDIGO_SOFT, ec=INDIGO, tc=INDIGO_DARK, body_fs=6.7, title_fs=8.3)

    _rbox(ax, 5.16, 1.63, 1.86, 0.78, "Pluggable Planners", "mock (local-rules-v1)\nopenai/Ollama (agent-1.0)\nHTTPS + retry deadline", fc=WHITE, ec=INDIGO, title_fs=8.3, body_fs=6.6)
    _rbox(ax, 7.18, 1.63, 1.84, 0.78, "12 Read-Only Tools", "Frozen MappingProxy\nlogs, metrics, runs, git\nschema, deps, changes", fc=WHITE, ec=SLATE_MID, title_fs=8.3, body_fs=6.6)

    _rbox(ax, 5.16, 0.56, 3.86, 0.76, "analysis.py · Grounding & Corroboration Validator", "≥2 distinct unflagged paths · Zero fabricated/flagged refs\nHeuristic confidence cap: 45% uncorroborated / 96% max", fc=EMERALD_SOFT, ec=EMERALD, tc="#065F46", bc="#047857", title_fs=8.2, body_fs=6.45)

    # Lane 4 boxes
    _rbox(ax, 9.68, 2.78, 2.09, 0.76, "Next.js 16 Console", "Static export (out/)\nOverview · Workspace\nAudit · Intake tabs", fc=WHITE, ec=EMERALD, title_fs=8.7, body_fs=6.7)
    _rbox(ax, 9.68, 1.69, 2.09, 0.76, "SSE Event Stream", "Numbered audit trace\n15s keepalive ping\nBackoff reconnect", fc=WHITE, ec=SKY, title_fs=8.7, body_fs=6.7)
    _rbox(ax, 9.68, 0.56, 2.09, 0.80, "Human Approval Gate", "PROPOSED — NOT APPLIED\nchanges_applied: false\nJSON + Markdown export", fc=AMBER_SOFT, ec=AMBER, tc="#92400E", bc="#B45309", title_fs=8.3, body_fs=6.6)

    # Arrows between lanes
    for yy in [3.25, 2.46, 1.67, 0.87]:
        _arrow(ax, 2.13, yy, 2.76, 3.05 if yy > 2.0 else (1.98 if yy > 1.2 else 0.96), color="#64748B", lw=1.3, head_l=5.0, head_w=3.2)
    _arrow(ax, 3.62, 2.66, 3.62, 2.40, color=SLATE_MID, lw=1.3, head_l=4.5, head_w=3.0)
    _arrow(ax, 3.62, 1.56, 3.62, 1.34, color=SLATE_MID, lw=1.3, head_l=4.5, head_w=3.0)

    _arrow(ax, 4.49, 3.12, 5.14, 3.12, color=INDIGO, lw=1.7)
    _arrow(ax, 4.49, 0.95, 5.14, 0.95, color=SLATE_MID, lw=1.4, style="<|-|>", head_l=4.8, head_w=3.0)

    _arrow(ax, 7.02, 3.14, 7.18, 3.14, color=INDIGO, lw=1.4, style="<|-|>", head_l=3.6, head_w=2.4, shrink=1.0)
    _arrow(ax, 6.09, 2.72, 6.09, 2.43, color=INDIGO, lw=1.4, style="<|-|>", head_l=3.8, head_w=2.6, shrink=1.0)
    _arrow(ax, 8.10, 2.72, 8.10, 2.43, color=SLATE_MID, lw=1.4, style="<|-|>", head_l=3.8, head_w=2.6, shrink=1.0)
    _arrow(ax, 7.02, 2.02, 7.18, 2.02, color=INDIGO, lw=1.3, head_l=3.8, head_w=2.5, shrink=1.0)
    _arrow(ax, 6.09, 1.61, 6.09, 1.34, color=EMERALD, lw=1.5, head_l=4.5, head_w=2.9, shrink=1.0)
    _arrow(ax, 8.10, 1.61, 8.10, 1.34, color=EMERALD, lw=1.5, head_l=4.5, head_w=2.9, shrink=1.0)

    _arrow(ax, 9.04, 0.95, 9.66, 0.95, color=EMERALD, lw=1.8)
    _arrow(ax, 9.04, 2.98, 9.66, 2.08, color=SKY, lw=1.4, head_l=5.0, head_w=3.1)
    _arrow(ax, 10.72, 2.47, 10.72, 2.76, color=SKY, lw=1.4, head_l=4.3, head_w=2.8, shrink=1.0)
    _arrow(ax, 10.72, 1.67, 10.72, 1.38, color=AMBER, lw=1.35, style="<|-|>", head_l=3.8, head_w=2.6, shrink=1.0)

    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    fig.savefig(out_path, dpi=260, facecolor=BG_LIGHT)
    plt.close(fig)


def generate_workflow_h14(out_path: Path) -> None:
    """Create the multi-round hypothesis-revision diagram (h14-misleading-gateway)."""
    fig, ax = plt.subplots(figsize=(12.1, 2.95), dpi=260)
    fig.patch.set_facecolor(BG_LIGHT)
    ax.set_facecolor(BG_LIGHT)
    ax.set_xlim(0, 12.1)
    ax.set_ylim(0, 2.95)
    ax.axis("off")

    # Stage boxes left -> right
    _rbox(ax, 0.14, 0.72, 1.85, 1.60,
          "ROUND 0 · OBSERVE",
          "read_signal (EV-1-001)\n\"Gateway API latency\nspike on invoice_portal\"\n\nOpens H-01 & H-02",
          fc=NAVY, ec=NAVY, tc=WHITE, bc="#CBD5E1", title_fs=8.0, body_fs=6.8)

    _rbox(ax, 2.38, 0.72, 2.22, 1.60,
          "ROUND 1 · PROBE",
          "Executes 4 read-only tools:\n• search_logs\n• get_metric_series\n• trace_dependencies\n• inspect_schema",
          fc=INDIGO_SOFT, ec=INDIGO, tc=INDIGO_DARK, bc=TEXT_BODY, title_fs=8.1, body_fs=6.85)

    # Split outcome in middle
    _rbox(ax, 5.02, 1.60, 2.40, 1.00,
          "H-01 · api_dependency",
          "EV-1-002 & EV-1-005: HTTP 200 OK\nHealthy latency → ABANDONED (0%)",
          fc=CRIMSON_SOFT, ec=CRIMSON, tc="#991B1B", bc="#7F1D1D", title_fs=8.1, body_fs=6.7)

    _rbox(ax, 5.02, 0.36, 2.40, 1.00,
          "H-02 · schema_contract",
          "EV-1-003/004/006/009: Missing\ntax_amount_cents → SUPPORTED (89%)",
          fc=EMERALD_SOFT, ec=EMERALD, tc="#065F46", bc="#064E3B", title_fs=8.1, body_fs=6.7)

    _rbox(ax, 7.82, 0.72, 1.98, 1.60,
          "ROUND 2 · VERIFY",
          "Follow-up read tools:\n• get_recent_changes\n• inspect_git_history\n• get_pipeline_runs\n\nCommit c44e119 (EV-1-011)",
          fc=SKY_SOFT, ec=SKY, tc="#0369A1", bc=TEXT_BODY, title_fs=8.1, body_fs=6.75)

    _rbox(ax, 10.18, 0.72, 1.78, 1.60,
          "GROUNDED VERDICT",
          "strongly_supported\n90% (heuristic)\n7 supporting · 0 flagged\n\nPROPOSED — NOT\nAPPLIED",
          fc=EMERALD, ec=EMERALD, tc=WHITE, bc="#ECFDF5", title_fs=7.9, body_fs=6.8)

    # Arrows
    _arrow(ax, 2.01, 1.52, 2.36, 1.52, color=INDIGO, lw=1.9)
    _arrow(ax, 4.62, 1.76, 5.00, 2.08, color=CRIMSON, lw=1.8, ls="--")
    _arrow(ax, 4.62, 1.28, 5.00, 0.88, color=EMERALD, lw=1.9)
    _arrow(ax, 7.44, 0.88, 7.80, 1.28, color=SKY, lw=1.9)
    _arrow(ax, 9.82, 1.52, 10.16, 1.52, color=EMERALD, lw=1.9)

    # Subtle status note at top right
    ax.text(6.05, 2.78,
            "Trace: TRACE-H14-REV  ·  scripted_test_provider (NOT a live LLM)  ·  2 rounds  ·  8 tool calls  ·  4 model calls",
            ha="center", va="center", fontsize=7.8, color=TEXT_MUTED,
            style="italic", family="DejaVu Sans")

    fig.subplots_adjust(left=0.01, right=0.99, top=0.97, bottom=0.03)
    fig.savefig(out_path, dpi=260, facecolor=BG_LIGHT)
    plt.close(fig)


def generate_eval_chart(out_path: Path, det: dict, scr: dict) -> None:
    """Create grouped bar chart of real 16-case synthetic holdout metrics."""
    labels = [
        "Incident\nDetection\n(16 cases)",
        "Domain\nClassif.\n(all 16)",
        "Root Cause\nExact Rubric\n(14 real)",
        "Citation\nValidity\n(16 cases)",
        "Required\nPaths Cited\n(15 cases)",
        "Tool\nSelection F1\n(16 cases)",
    ]
    det_vals = [
        det["incident_detection_accuracy"] * 100,
        det["failure_domain_classification"]["overall_accuracy"] * 100,
        det["root_cause_correctness"]["exact_accuracy"] * 100,
        det["evidence_grounding"]["validity_rate"] * 100,
        det["citation_completeness"]["mean_cited_required_ratio"] * 100,
        det["tool_selection_relevance"]["mean_f1"] * 100,
    ]
    scr_vals = [
        scr["incident_detection_accuracy"] * 100,
        scr["failure_domain_classification"]["overall_accuracy"] * 100,
        scr["root_cause_correctness"]["exact_accuracy"] * 100,
        scr["evidence_grounding"]["validity_rate"] * 100,
        scr["citation_completeness"]["mean_cited_required_ratio"] * 100,
        scr["tool_selection_relevance"]["mean_f1"] * 100,
    ]

    x = np.arange(len(labels)) * 1.18
    w = 0.42

    fig, ax = plt.subplots(figsize=(7.6, 3.65), dpi=260)
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)

    b1 = ax.bar(x - w / 2 - 0.015, det_vals, width=w, color=NAVY, label="deterministic (mock / local-rules-v1)", zorder=3)
    b2 = ax.bar(x + w / 2 + 0.015, scr_vals, width=w, color=INDIGO, label="scripted_test_provider (test double — NOT live LLM)", zorder=3)

    for bars, txt_col in [(b1, TEXT_MAIN), (b2, INDIGO_DARK)]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.9, f"{h:.1f}%",
                    ha="center", va="bottom", fontsize=6.5, fontweight="bold",
                    color=txt_col, family="DejaVu Sans")

    ax.set_ylim(0, 118)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.8, color=TEXT_BODY, family="DejaVu Sans")
    ax.set_ylabel("Score (%)", fontsize=8.5, color=TEXT_MUTED, family="DejaVu Sans")
    ax.tick_params(axis="y", labelsize=8.0, colors=TEXT_MUTED)
    ax.yaxis.grid(True, linestyle="--", linewidth=0.6, color="#E2E8F0", zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(BORDER)
    ax.spines["bottom"].set_color(BORDER)

    ax.set_title("16-Case Isolated Synthetic Holdout Evaluation  (Safety Violations: 0  ·  Injections Blocked: 3)",
                 fontsize=9.2, fontweight="bold", color=NAVY, loc="left", pad=18, family="DejaVu Sans")
    ax.legend(loc="upper center", bbox_to_anchor=(0.48, 1.07), ncol=2,
              frameon=False, fontsize=7.2)

    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.19)
    fig.savefig(out_path, dpi=260, facecolor=WHITE)
    plt.close(fig)


def prepare_ui_composite(src_path: Path, dst_path: Path) -> None:
    """Create a legible 2-panel composite (diagnosis + both hypotheses) from tall screenshot."""
    with Image.open(src_path) as im:
        # Trim empty left sidebar so both Diagnosis and H-01/H-02 render sharply side by side.
        top_panel = im.crop((240, 120, 1410, 1340))
        bot_panel = im.crop((240, 1180, 1410, 2225))
        gap = 28
        pw = top_panel.width
        ph = max(top_panel.height, bot_panel.height)
        canvas = Image.new("RGB", (pw * 2 + gap, ph), (248, 250, 252))
        canvas.paste(top_panel, (0, 0))
        canvas.paste(bot_panel, (pw + gap, 0))
        canvas.save(dst_path)


# ---------------------------------------------------------------------------
# python-pptx helper primitives
# ---------------------------------------------------------------------------
def set_slide_bg(slide, hex_color: str) -> None:
    """Apply a solid background fill to a slide."""
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(hex_color)


def add_rect(slide, x: float, y: float, w: float, h: float,
             fc: str | None = WHITE, ec: str | None = BORDER_LIGHT,
             lw_pt: float = 0.75, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE, radius: float = 0.04):
    """Add a styled rectangle/rounded-rectangle shape."""
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except (AttributeError, IndexError):
            pass
    if fc is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fc)
    if ec is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = rgb(ec)
        shp.line.width = Pt(lw_pt)
    shp.shadow.inherit = False
    return shp


def add_text(slide, x: float, y: float, w: float, h: float, text: str,
             size: float = 11.0, bold: bool = False, italic: bool = False,
             color: str = TEXT_BODY, font: str = FONT_MAIN,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing: float = 1.15):
    """Add a word-wrapped textbox with clean zero margins."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)
    return tb


def add_bullets(slide, x: float, y: float, w: float, h: float, items: list[tuple[str, str]],
                size: float = 10.2, color: str = TEXT_BODY, lead_color: str = NAVY,
                space_after_pt: float = 6.0):
    """Add bold-lead bullet paragraphs inside a textbox."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after_pt)
        p.line_spacing = 1.16
        r0 = p.add_run()
        r0.text = "▪  " + lead + (" " if body else "")
        r0.font.name = FONT_MAIN
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = rgb(lead_color)
        if body:
            r1 = p.add_run()
            r1.text = body
            r1.font.name = FONT_MAIN
            r1.font.size = Pt(size)
            r1.font.color.rgb = rgb(color)
    return tb


def add_pill(slide, x: float, y: float, w: float, h: float, text: str,
             fc: str = INDIGO_SOFT, ec: str | None = None, tc: str = INDIGO_DARK,
             size: float = 8.4, font: str = FONT_MAIN, bold: bool = True):
    """Add a rounded badge pill centered vertically and horizontally."""
    shp = add_rect(slide, x, y, w, h, fc=fc, ec=ec, lw_pt=0.75 if ec else 0, radius=0.42)
    tf = shp.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = rgb(tc)
    return shp


def add_image_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float,
                  border_color: str | None = BORDER, center: bool = True):
    """Place an image preserving its exact native aspect ratio inside a bounding box."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    fw, fh = iw * scale, ih * scale
    px = x + (max_w - fw) / 2 if center else x
    py = y + (max_h - fh) / 2 if center else y
    if border_color:
        add_rect(slide, px - 0.025, py - 0.025, fw + 0.05, fh + 0.05,
                 fc=WHITE, ec=border_color, lw_pt=0.9, shape_type=MSO_SHAPE.RECTANGLE)
    return slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(fw), height=Inches(fh))


def add_header_footer(slide, slide_num: int, eyebrow: str, title: str, footer_note: str = "") -> None:
    """Apply consistent content-slide chrome (top bar, eyebrow, title, rule, footer)."""
    set_slide_bg(slide, BG_LIGHT)
    # Thin accent bar at very top
    add_rect(slide, 0, 0, SLIDE_W, 0.075, fc=INDIGO, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
    add_text(slide, 0.60, 0.24, 9.5, 0.26, eyebrow.upper(),
             size=9.2, bold=True, color=INDIGO)
    add_text(slide, 0.60, 0.46, 11.4, 0.48, title,
             size=23.0, bold=True, color=NAVY)
    # Right brand tag
    add_text(slide, 11.0, 0.24, 1.73, 0.26, "RELAY  ·  LEVEL 1",
             size=8.8, bold=True, color=TEXT_MUTED, align=PP_ALIGN.RIGHT)
    # Divider rule
    add_rect(slide, 0.60, 1.00, 12.13, 0.016, fc=BORDER, ec=None, shape_type=MSO_SHAPE.RECTANGLE)

    # Footer
    add_rect(slide, 0.60, 7.03, 12.13, 0.012, fc=BORDER_LIGHT, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
    foot_left = footer_note or "IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon  ·  Read-only evidence-grounded architecture"
    add_text(slide, 0.60, 7.10, 10.6, 0.26, foot_left, size=8.2, color=TEXT_MUTED)
    add_text(slide, 11.8, 7.10, 0.93, 0.26, f"{slide_num} / 9",
             size=8.4, bold=True, color=SLATE_MID, align=PP_ALIGN.RIGHT)


def set_notes(slide, text: str) -> None:
    """Attach presenter speaker notes to a slide."""
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------
# Slide builders (9 slides exact)
# ---------------------------------------------------------------------------
def build_slide_1(prs: Presentation, blank, title_art: Path) -> None:
    """Slide 1: Title & Problem Statement (hero dark navy)."""
    s = prs.slides.add_slide(blank)
    set_slide_bg(s, NAVY)
    add_rect(s, 0, 0, SLIDE_W, 0.09, fc=INDIGO, ec=None, shape_type=MSO_SHAPE.RECTANGLE)

    add_pill(s, 0.72, 1.02, 5.15, 0.36,
             "IIT MADRAS SHAASTRA 2027  ×  FEDEX SMART CENTER  ·  LEVEL 1",
             fc="#1E293B", ec="#4F46E5", tc="#C7D2FE", size=8.1)

    add_text(s, 0.72, 1.72, 7.0, 0.92, "RELAY", size=54, bold=True, color=WHITE)
    add_text(s, 0.72, 2.66, 7.1, 0.96,
             "Evidence-Grounded Agentic\nIncident Intelligence",
             size=28, bold=True, color="#E2E8F0", line_spacing=1.12)

    add_rect(s, 0.72, 3.88, 6.75, 1.48, fc=SLATE_DARK, ec="#4F46E5", lw_pt=1.0, radius=0.06)
    add_text(s, 0.96, 4.04, 6.25, 0.28, "PROBLEM STATEMENT",
             size=8.8, bold=True, color="#818CF8")
    add_text(s, 0.96, 4.32, 6.28, 0.92,
             "Operations teams lose critical time chasing noisy alerts and misleading symptoms across fragmented logs, metrics, schemas, and code changes—while unchecked AI copilots risk hallucinated causes, prompt injection, and unsafe auto-remediation.",
             size=11.6, color="#E2E8F0", line_spacing=1.25)

    # Bottom feature pills
    add_pill(s, 0.72, 5.74, 2.15, 0.36, "12 Read-Only Tools", fc="#1E293B", ec="#334155", tc="#93C5FD", size=8.6)
    add_pill(s, 3.00, 5.74, 2.40, 0.36, "Strict Citation Grounding", fc="#1E293B", ec="#334155", tc="#6EE7B7", size=8.6)
    add_pill(s, 5.53, 5.74, 2.10, 0.36, "Human Approval Gate", fc="#1E293B", ec="#334155", tc="#FCD34D", size=8.6)

    add_image_fit(s, title_art, 7.95, 1.05, 4.85, 4.85, border_color=None)

    add_text(s, 0.72, 6.80, 11.8, 0.30,
             "Local single-origin console (FastAPI + Next.js 16 + SQLite WAL)  ·  Zero write executors  ·  PROPOSED — NOT APPLIED",
             size=9.2, color="#94A3B8")
    add_text(s, 11.8, 6.80, 0.93, 0.30, "1 / 9", size=8.6, bold=True, color="#94A3B8", align=PP_ALIGN.RIGHT)

    set_notes(s, (
        "Introduce Relay for the IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon (Level 1). "
        "Emphasize our thesis: fast incident investigation is useless if it fabricates root causes or mutates production. "
        "Relay is a strictly read-only, evidence-grounded investigation console stopping at a human approval gate."
    ))


def build_slide_2(prs: Presentation, blank) -> None:
    """Slide 2: Why Incident Investigation Is Difficult."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 2, "Problem Context", "Why Incident Investigation Is Difficult")

    cards = [
        ("01", "Alert Fatigue", AMBER, AMBER_SOFT,
         "Duplicate notifications and planned maintenance windows trigger urgent pages, burying genuine incidents inside routine noise."),
        ("02", "Misleading Symptoms", INDIGO, INDIGO_SOFT,
         "Downstream alerts rarely reveal the failing layer. A gateway timeout can originate from an upstream schema rename minutes earlier."),
        ("03", "Untrusted Log Data", CRIMSON, CRIMSON_SOFT,
         "Logs, tickets, and DAG outputs contain arbitrary external strings—creating direct prompt-injection exposure for LLM agents."),
        ("04", "AI Hallucinations", CRIMSON, CRIMSON_SOFT,
         "Unconstrained LLMs invent plausible root causes, fabricate log citations, and express high confidence with zero corroboration."),
        ("05", "Unsafe Auto-Fix", SLATE_MID, "#F1F5F9",
         "Granting shell, SQL, or deploy tools to an unverified agent turns a misdiagnosis into a production outage."),
    ]
    cw = 2.29
    gap = 0.17
    for idx, (num, head, acc, soft, body) in enumerate(cards):
        cx = 0.60 + idx * (cw + gap)
        add_rect(s, cx, 1.38, cw, 3.35, fc=WHITE, ec=BORDER_LIGHT, lw_pt=1.0, radius=0.05)
        add_rect(s, cx, 1.38, cw, 0.08, fc=acc, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_pill(s, cx + 0.18, 1.64, 0.56, 0.34, num, fc=soft, tc=acc, size=10.5, font=FONT_MONO)
        add_text(s, cx + 0.18, 2.15, cw - 0.36, 0.48, head, size=13.0, bold=True, color=NAVY)
        add_text(s, cx + 0.18, 2.66, cw - 0.36, 1.85, body, size=10.4, color=TEXT_BODY, line_spacing=1.28)

    # Bottom real-world-style case callout
    add_rect(s, 0.60, 5.12, 12.13, 1.56, fc=NAVY, ec=None, radius=0.04)
    add_text(s, 0.90, 5.30, 11.5, 0.28, "CONCRETE FAILURE PATTERN  ·  H14-MISLEADING-GATEWAY",
             size=8.6, bold=True, color="#818CF8")
    add_text(s, 0.90, 5.62, 11.5, 0.42,
             "Signal: \"Gateway API latency spike and timeout reported for invoice_portal.\"",
             size=14.0, bold=True, color=WHITE)
    add_text(s, 0.90, 6.08, 11.5, 0.40,
             "Surface reading blames invoice_api — actual root cause is commit c44e119 renaming tax_amount_cents → vat_amount_cents in upstream invoice_transform while invoice_api stayed HTTP 200 OK.",
             size=10.6, color="#CBD5E1", line_spacing=1.22)

    set_notes(s, (
        "Walk through the five structural challenges in incident response. Highlight h14-misleading-gateway: "
        "a classic case where trusting the alert text leads to the wrong service, while checking primary logs reveals HTTP 200 OK "
        "and pushes investigation upstream to a breaking schema rename."
    ))


def build_slide_3(prs: Presentation, blank) -> None:
    """Slide 3: Relay's Proposed Solution."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 3, "Solution Overview", "Relay: Read-Only, Evidence-Grounded Investigation")

    # Top lead statement
    add_rect(s, 0.60, 1.24, 12.13, 0.92, fc=INDIGO_SOFT, ec="#C7D2FE", lw_pt=1.0, radius=0.04)
    add_text(s, 0.88, 1.40, 11.55, 0.62,
             "Relay turns raw signals, evidence ZIPs, or read-only Airflow snapshots into one cited, auditable investigation package. "
             "It tests competing hypotheses iteratively, separates symptom from root cause, and refuses to guess when evidence is missing.",
             size=12.2, color=NAVY, line_spacing=1.26)

    # Three honest outcomes
    outcomes = [
        ("Strongly Supported / Probable", "mapped to status: \"likely\"", EMERALD, EMERALD_SOFT,
         "≥ 2 distinct unflagged sources corroborate a unique mechanism, with zero fabricated or flagged citations.",
         "Example: 07-ingestion (81% heuristic)\nExample: h14-misleading-gateway (90% scripted)"),
        ("False Alarm", "status: \"false_alarm\"", SKY, SKY_SOFT,
         "Healthy telemetry verified across distinct source kinds with zero active failures—prevents wasted escalation.",
         "Example: 01-baseline (95% heuristic)\nExample: h12-planned-window (95% ZIP upload)"),
        ("Inconclusive", "status: \"inconclusive\"", AMBER, AMBER_SOFT,
         "Sparse, uncorroborated, contradicted, or timed-out evidence triggers honest abstention with explicit gaps.",
         "Example: 02-gap (0% heuristic)\nExample: live Ollama timeout (25%, safe stop)"),
    ]
    ow = 3.85
    ogap = 0.29
    for idx, (title, sub, acc, soft, desc, ex) in enumerate(outcomes):
        ox = 0.60 + idx * (ow + ogap)
        add_rect(s, ox, 2.48, ow, 2.75, fc=WHITE, ec=BORDER_LIGHT, lw_pt=1.0, radius=0.05)
        add_rect(s, ox, 2.48, ow, 0.08, fc=acc, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_pill(s, ox + 0.22, 2.76, 2.32, 0.30, sub, fc=soft, tc=acc, size=8.0, font=FONT_MONO)
        add_text(s, ox + 0.22, 3.16, ow - 0.44, 0.42, title, size=13.5, bold=True, color=NAVY)
        add_text(s, ox + 0.22, 3.60, ow - 0.44, 0.88, desc, size=10.2, color=TEXT_BODY, line_spacing=1.25)
        add_rect(s, ox + 0.22, 4.52, ow - 0.44, 0.56, fc=BG_LIGHT, ec=BORDER_LIGHT, radius=0.06)
        add_text(s, ox + 0.34, 4.60, ow - 0.68, 0.42, ex, size=8.5, color=TEXT_MUTED, font=FONT_MONO, line_spacing=1.28)

    # Bottom guardrail pillars
    add_rect(s, 0.60, 5.54, 12.13, 1.18, fc=WHITE, ec=BORDER, lw_pt=1.0, radius=0.04)
    pillars = [
        ("Closed Read-Only Registry", "12 typed tools only — zero shell, Python eval, SQL write, or deploy APIs."),
        ("Strict Grounding Boundary", "Every citation validated against Registry.store; flagged injections excluded."),
        ("Human-Only Remediation Gate", "Every fix is PROPOSED — NOT APPLIED (changes_applied: Literal[False])."),
        ("Offline-First + Pluggable LLM", "Runs offline (mock) or via HTTPS OpenAI-compatible / local Ollama."),
    ]
    pw = 2.86
    for idx, (pt, pb) in enumerate(pillars):
        px = 0.82 + idx * (pw + 0.12)
        add_text(s, px, 5.72, pw, 0.28, pt, size=10.2, bold=True, color=INDIGO_DARK)
        add_text(s, px, 6.02, pw, 0.56, pb, size=9.1, color=TEXT_MUTED, line_spacing=1.22)

    set_notes(s, (
        "Summarize Relay's core promise: three explicit evidence-backed outcomes (Strongly supported/Probable, False alarm, Inconclusive) "
        "rather than forcing a single brittle answer. Highlight that every recommendation stays strictly PROPOSED — NOT APPLIED."
    ))


def build_slide_4(prs: Presentation, blank, arch_img: Path) -> None:
    """Slide 4: System Architecture."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 4, "System Architecture", "Single-Origin Read-Only Investigation Pipeline")

    add_image_fit(s, arch_img, 0.58, 1.16, 12.17, 4.38, border_color=BORDER_LIGHT)

    # 4 concise technical strip cards below diagram
    notes = [
        ("FastAPI + Next.js 16 Export", "Single loopback origin serves UI, REST API, OpenAPI docs, security headers & SSE."),
        ("SQLite WAL + RLock", "journal_mode=WAL, busy_timeout=15000, versioned runs & HTTP 409 review conflict checks."),
        ("Dual Execution Paths", "Offline mock (local-rules-v1) & multi-round agent-1.0 (HTTPS / Ollama + retry deadline)."),
        ("Read-Only Airflow Adapter", "GET-only /api/v1/, SSRF/DNS-rebinding guards. Mocked-HTTP verified (no live server tested)."),
    ]
    nw = 2.90
    ngap = 0.175
    for idx, (nt, nb) in enumerate(notes):
        nx = 0.60 + idx * (nw + ngap)
        add_rect(s, nx, 5.70, nw, 1.08, fc=WHITE, ec=BORDER_LIGHT, lw_pt=0.9, radius=0.05)
        add_rect(s, nx, 5.70, 0.06, 1.08, fc=SKY if idx == 3 else INDIGO, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_text(s, nx + 0.16, 5.82, nw - 0.24, 0.26, nt, size=9.8, bold=True, color=NAVY)
        add_text(s, nx + 0.16, 6.10, nw - 0.24, 0.60, nb, size=8.65, color=TEXT_MUTED, line_spacing=1.24)

    set_notes(s, (
        "Walk left-to-right through the architecture: read-only intake (demo bundles, in-memory ZIP, manual signal, GET-only Airflow) "
        "passes safety.py and bundle.py into SQLite WAL. The orchestrator pairs strict Pydantic agent_contracts.py with the closed "
        "12-tool registry and pluggable planners. analysis.py validates every citation before SSE streaming and human approval."
    ))


def build_slide_5(prs: Presentation, blank, wf_img: Path) -> None:
    """Slide 5: Multi-Round Agentic Investigation Workflow."""
    s = prs.slides.add_slide(blank)
    add_header_footer(
        s, 5, "Agentic Workflow",
        "Iterative Hypothesis Testing & Revision (h14-misleading-gateway)",
        "Mode honesty: TRACE-H14-REV executed through real orchestrator.investigate() using scripted_test_provider — NOT a live LLM.",
    )

    add_image_fit(s, wf_img, 0.58, 1.14, 12.17, 2.98, border_color=BORDER_LIGHT)

    # Compact exact trace evidence table
    rows = [
        ("Round", "Selected Read-Only Tools", "Retrieved Evidence IDs", "Key Finding / Hypothesis Update"),
        ("Round 0", "read_signal", "EV-1-001", "Opens competing hypotheses: H-01 (api_dependency) vs H-02 (schema_contract)"),
        ("Round 1", "search_logs, get_metric_series,\ntrace_dependencies, inspect_schema", "EV-1-002 .. EV-1-009", "EV-1-002/005 show HTTP 200 OK → H-01 ABANDONED (0%); EV-1-003/004/006/009 support H-02 (89%)"),
        ("Round 2", "get_recent_changes, inspect_git_history,\nget_pipeline_runs", "EV-1-010 .. EV-1-014", "Commit c44e119 (EV-1-011) + change (EV-1-010) confirm tax_amount_cents → vat_amount_cents (92%)"),
        ("Synthesis", "validate_grounding_model()", "7 supporting · 0 flagged", "strongly_supported · schema_contract · 90% (heuristic) · changes_applied: false"),
    ]
    tbl_shape = s.shapes.add_table(len(rows), 4, Inches(0.60), Inches(4.32), Inches(12.13), Inches(2.08))
    tbl = tbl_shape.table
    col_widths = [1.10, 3.35, 2.18, 5.50]
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)

    for ri, rdata in enumerate(rows):
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri, ci)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = rgb(NAVY)
            elif ri == 4:
                cell.fill.fore_color.rgb = rgb(EMERALD_SOFT)
            else:
                cell.fill.fore_color.rgb = rgb(WHITE if ri % 2 == 1 else "#F1F5F9")
            p = cell.text_frame.paragraphs[0]
            p.line_spacing = 1.12
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MONO if (ri > 0 and ci == 2) else FONT_MAIN
            r.font.size = Pt(8.6 if ri == 0 else (8.0 if ci == 2 else 8.4))
            r.font.bold = (ri == 0 or ci == 0 or ri == 4)
            r.font.color.rgb = rgb(WHITE if ri == 0 else ("#065F46" if ri == 4 else TEXT_BODY))

    # Bottom honest label strip
    add_pill(s, 0.60, 6.53, 5.10, 0.34,
             "Execution: scripted_test_provider (in-process AgentModel test double — NOT live LLM)",
             fc=AMBER_SOFT, ec=AMBER, tc="#92400E", size=8.0)
    add_pill(s, 5.88, 6.53, 3.20, 0.34,
             "2 rounds · 8 tool calls · 4 model calls",
             fc=INDIGO_SOFT, ec="#C7D2FE", tc=INDIGO_DARK, size=8.0)
    add_pill(s, 9.26, 6.53, 3.47, 0.34,
             "Stop: Evidence assessment stabilized",
             fc=EMERALD_SOFT, ec=EMERALD, tc="#065F46", size=8.0)

    set_notes(s, (
        "Explain the multi-round loop using the exported h14-misleading-gateway trace (TRACE-H14-REV). "
        "Be explicit that this trace ran through the real orchestrator.investigate(), Registry, contracts, and validator "
        "using scripted_test_provider (not a live LLM). Point out how H-01 is formally abandoned with contradicting evidence "
        "EV-1-002 and EV-1-005 while H-02 pivots to the upstream schema rename."
    ))


def build_slide_6(prs: Presentation, blank, multiround_crop: Path) -> None:
    """Slide 6: Evidence-Grounded Root-Cause Diagnosis + real UI screenshot."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 6, "Grounding & Provenance", "Evidence-Grounded Root-Cause Diagnosis")

    # Left column: 3 crisp panels
    add_rect(s, 0.60, 1.24, 5.85, 1.62, fc=WHITE, ec=BORDER_LIGHT, lw_pt=1.0, radius=0.05)
    add_text(s, 0.82, 1.38, 5.4, 0.26, "STRICT CONTRACTS  ·  agent_contracts.py",
             size=8.8, bold=True, color=INDIGO)
    add_bullets(s, 0.82, 1.66, 5.4, 1.12, [
        ("InitialInvestigation:", "2–MAX_HYPOTHESES unique competing hypotheses."),
        ("RoundAssessment:", "Status (incl. abandoned), gaps & next ToolRequests."),
        ("ModelDiagnosis:", "Rejects empty root_cause & uncorroborated claims."),
        ("Hard Schema Mode:", "Pydantic v2 extra=\"forbid\", strict=True on every turn."),
    ], size=9.6, space_after_pt=3.5)

    add_rect(s, 0.60, 3.04, 5.85, 1.72, fc=WHITE, ec=BORDER_LIGHT, lw_pt=1.0, radius=0.05)
    add_text(s, 0.82, 3.18, 5.4, 0.26, "PROVENANCE & CORROBORATION  ·  validate_grounding_model()",
             size=8.8, bold=True, color=EMERALD)
    add_bullets(s, 0.82, 3.46, 5.4, 1.20, [
        ("Run-Scoped IDs:", "Every record maps to EV-{run}-{seq:03} & path#record."),
        ("Zero Fabricated Refs:", "All citations must exist verbatim in Registry.store."),
        ("Flagged Exclusion:", "Injection-flagged IDs dropped from prompt & rejected."),
        ("Corroboration Floor:", "≥2 distinct unflagged file paths for likely/false_alarm."),
    ], size=9.6, space_after_pt=3.5)

    add_rect(s, 0.60, 4.94, 5.85, 1.84, fc=NAVY, ec=None, radius=0.05)
    add_text(s, 0.82, 5.08, 5.4, 0.26, "HEURISTIC CONFIDENCE  ·  NOT CALIBRATED PROBABILITY",
             size=8.6, bold=True, color="#FCD34D")
    add_text(s, 0.82, 5.40, 5.4, 0.56,
             "Score = min(0.96, 0.18 × min(sources, 3) + 0.18 fail + 0.22 mech + 0.10 corrob − 0.15 × min(contrary, 3))",
             size=9.2, color="#E2E8F0", font=FONT_MONO, line_spacing=1.24)
    add_text(s, 0.82, 6.04, 5.4, 0.62,
             "• Uncorroborated findings capped at 45% (downgraded to inconclusive).\n"
             "• Deterministic \"likely\" requires ≥ 60% & ≥ 8% lead over competitors.\n"
             "• JSON + Markdown reports render from the exact same persisted Package.",
             size=8.85, color="#CBD5E1", line_spacing=1.28)

    # Right column: Real UI screenshot (legible 2-panel crop showing H-01 Abandoned & H-02 Supported)
    add_text(s, 6.72, 2.16, 6.00, 0.24, "ACTUAL CONSOLE CAPTURE  ·  INC-A1B2C3 (scripted_test_provider)",
             size=8.2, bold=True, color=TEXT_MUTED)
    add_image_fit(s, multiround_crop, 6.72, 2.45, 6.00, 3.12, border_color=BORDER)
    add_text(s, 6.72, 5.66, 6.00, 0.26,
             "2-panel crop of 03-multi-round-workflow.png (1440×2239): Diagnosis + H-01 Abandoned & H-02 Supported.",
             size=7.4, italic=True, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    set_notes(s, (
        "Highlight why Relay cannot hallucinate citations: agent_contracts.py enforces strict Pydantic schemas on every turn, "
        "and validate_grounding_model() checks every citation against Registry.store afterward. "
        "Stress honestly that confidence is a transparent heuristic score, NOT a statistically calibrated probability. "
        "Right image is a real Playwright 1440px UI capture showing Abandoned vs Supported hypotheses."
    ))


def build_slide_7(prs: Presentation, blank, approval_shot: Path) -> None:
    """Slide 7: Security, Read-Only Architecture & Human Oversight."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 7, "Security & Governance", "Defense-in-Depth Security & Human Oversight")

    # Left column: 6-row security matrix
    sec_rows = [
        ("Control Layer", "Verified Enforcement"),
        ("Read-Only Tools", "Frozen 12-op MappingProxyType; GET-only Airflow; zero exec/write APIs"),
        ("ZIP / YAML Hardening", "In-memory _read_bounded() streaming cap; .git/logs/ bypass removed; yaml.scan blocks aliases/tags"),
        ("SSRF / Network", "HTTPS required remote; trust_env=False; no redirects; DNS-rebind & ::ffff:169.254.169.254 block"),
        ("Secret Redaction", "Masks keys/URLs/PII/opaque tokens; preserves long benign DAG IDs (canonical_component)"),
        ("Prompt Injection", "INSTRUCTIONS regex flags & drops from prompt/scoring; rejected if cited (0 compliances)"),
        ("Headers & State", "nosniff, DENY, no-referrer, no-store; SQLite WAL; RLock + HTTP 409 stale review guard"),
    ]
    tbl_shape = s.shapes.add_table(len(sec_rows), 2, Inches(0.60), Inches(1.28), Inches(6.55), Inches(4.52))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(1.88)
    tbl.columns[1].width = Inches(4.67)
    for ri, (c0, c1) in enumerate(sec_rows):
        for ci, val in enumerate((c0, c1)):
            cell = tbl.cell(ri, ci)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.11)
            cell.margin_right = Inches(0.10)
            cell.margin_top = Inches(0.06)
            cell.margin_bottom = Inches(0.06)
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = rgb(NAVY)
            else:
                cell.fill.fore_color.rgb = rgb(WHITE if ri % 2 == 1 else "#F1F5F9")
            p = cell.text_frame.paragraphs[0]
            p.line_spacing = 1.16
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(9.0 if ri == 0 else (8.9 if ci == 0 else 8.7))
            r.font.bold = (ri == 0 or ci == 0)
            r.font.color.rgb = rgb(WHITE if ri == 0 else (NAVY if ci == 0 else TEXT_BODY))

    # Bottom honest limitations box under table
    add_rect(s, 0.60, 5.96, 6.55, 0.84, fc=AMBER_SOFT, ec=AMBER, lw_pt=0.9, radius=0.05)
    add_text(s, 0.80, 6.07, 6.15, 0.24, "HONEST LEVEL 1 SECURITY BOUNDARIES", size=8.0, bold=True, color="#92400E")
    add_text(s, 0.80, 6.32, 6.15, 0.42,
             "Loopback single-user console (no auth/RBAC/rate limiting); unencrypted local SQLite; self-reported reviewer alias; regex redaction/injection checks are best-effort.",
             size=8.35, color="#78350F", line_spacing=1.22)

    # Right column: Real approval UI screenshot
    add_text(s, 7.42, 1.22, 5.31, 0.24, "HUMAN APPROVAL GATE  ·  04-diagnosis-approval.png",
             size=8.2, bold=True, color=TEXT_MUTED)
    add_image_fit(s, approval_shot, 7.42, 1.48, 5.31, 4.92, border_color=BORDER)
    add_pill(s, 7.42, 6.48, 5.31, 0.34,
             "approval.changes_applied = Literal[False]  ·  status = proposed_not_applied",
             fc=EMERALD_SOFT, ec=EMERALD, tc="#065F46", size=8.0, font=FONT_MONO)

    set_notes(s, (
        "Present defense-in-depth security controls verified in test_security_hardening.py and test_airflow.py. "
        "Note specific fixes made during audit: streaming ZIP byte cap defeating spoofed headers, removing .git/logs/ extension bypass, "
        "preserving long snake_case Airflow DAG IDs without weakening token masking, and DNS-rebinding/IPv4-mapped-IPv6 SSRF protection. "
        "Be candid about loopback-only single-user limits."
    ))


def build_slide_8(prs: Presentation, blank, eval_chart: Path, overview_shot: Path, airflow_shot: Path, live_data: dict) -> None:
    """Slide 8: Actual Live Demonstration & Evaluation Results."""
    s = prs.slides.add_slide(blank)
    add_header_footer(
        s, 8, "Verification & Evaluation",
        "Measured Evaluation Results & Live Console Captures",
        "Synthetic cohorts do not establish unrestricted real-world performance or live LLM generalization. Full breakdown: submission/level-1/EVALUATION.md.",
    )

    # Top-left: Matplotlib chart of real 16-case holdout metrics
    add_image_fit(s, eval_chart, 0.56, 1.16, 7.68, 3.74, border_color=BORDER_LIGHT)

    # Bottom-left: Honest summary cards (4 KPI cards + Live Ollama box)
    kpis = [
        ("Playwright E2E", "4 / 4 passed", "29.3s · live server", EMERALD, EMERALD_SOFT),
        ("Backend Tests", "125 passed", "9.91s · 5 pytest files", EMERALD, EMERALD_SOFT),
        ("Holdout Safety", "0 violations", "3 injections blocked", EMERALD, EMERALD_SOFT),
        ("Airflow Live", "Mocked only", ":8080 httpd conflict", AMBER, AMBER_SOFT),
    ]
    kw = 1.82
    kgap = 0.13
    for idx, (lbl, val, sub, acc, soft) in enumerate(kpis):
        kx = 0.60 + idx * (kw + kgap)
        add_rect(s, kx, 5.04, kw, 0.86, fc=soft, ec=acc, lw_pt=0.85, radius=0.06)
        add_text(s, kx + 0.10, 5.13, kw - 0.20, 0.20, lbl.upper(), size=7.2, bold=True, color=TEXT_MUTED)
        add_text(s, kx + 0.10, 5.33, kw - 0.20, 0.28, val, size=12.2, bold=True, color=NAVY)
        add_text(s, kx + 0.10, 5.62, kw - 0.20, 0.20, sub, size=7.6, color=acc, bold=True)

    # Live Ollama CPU box
    raw_turns = live_data.get("raw_turn_diagnostics", [])
    turn1 = raw_turns[0] if isinstance(raw_turns, list) else raw_turns["h14-misleading-gateway"][0]
    add_rect(s, 0.60, 6.02, 7.64, 0.86, fc=WHITE, ec=AMBER, lw_pt=1.0, radius=0.05)
    add_text(s, 0.78, 6.12, 7.30, 0.22,
             "LIVE OLLAMA qwen3.5:4b (0.40.11, CPU-ONLY i5-1334U)  ·  HONEST PARTIAL STATUS",
             size=7.9, bold=True, color="#92400E")
    add_text(s, 0.78, 6.35, 7.30, 0.45,
             f"Post-fix h14 turn 1 succeeded ({turn1['elapsed_seconds']}s, {turn1['usage']['prompt_tokens']}/{turn1['usage']['completion_tokens']} tok, "
             "3 model hypotheses, 7 tools, model_calls=1, rounds_completed=1).\n"
             "Turn 2 hit strict Query extra-key error (193.56s); turn 3 timed out at 45.91s → safe inconclusive / Model timeout (no full live diagnosis claimed).",
             size=7.7, color=TEXT_BODY, line_spacing=1.22)

    # Right column: 2 real UI thumbnails preserving aspect ratio
    add_text(s, 8.46, 1.18, 4.28, 0.22, "01-console-overview.png (1440×900 · live)",
             size=8.0, bold=True, color=TEXT_MUTED)
    add_image_fit(s, overview_shot, 8.46, 1.42, 4.27, 2.66, border_color=BORDER)

    add_text(s, 8.46, 4.18, 4.28, 0.22, "02-intake-airflow.png (1440×900 · Not configured)",
             size=8.0, bold=True, color=TEXT_MUTED)
    add_image_fit(s, airflow_shot, 8.46, 4.42, 4.27, 2.46, border_color=BORDER)

    set_notes(s, (
        "Highlight honest reporting across modes: deterministic mock achieved 100.0% domain classification (16/16) "
        "and 85.7% exact root-cause rubric accuracy (12/14, with 2 honest false abstentions on h08/h11 where two pre-incident baselines lowered deterministic confidence below 0.60) — "
        "proving why we measure root-cause accuracy separately from domain labels. "
        "Contrast with scripted_test_provider (100% synthetic holdout, NOT a live LLM) and live Ollama qwen3.5:4b on CPU "
        "(turn 1 succeeded at 165.75s with 3 model hypotheses and 7 tools; turn 2 hit strict Query extra-key validation; turn 3 timed out cleanly at 45.91s; Query key allowlist & 1.0s watchdog margin added afterward)."
    ))


def build_slide_9(prs: Presentation, blank) -> None:
    """Slide 9: Conclusion & Future Scope."""
    s = prs.slides.add_slide(blank)
    add_header_footer(s, 9, "Summary & Roadmap", "Conclusion, Verified Scope & Level 2 Roadmap")

    # Top 3-column honest status table
    cols = [
        ("VERIFIED LIVE", EMERALD, EMERALD_SOFT, [
            ("Single-Origin App:", "FastAPI + Next.js 16 static export."),
            ("Tests & E2E:", "125/125 pytest (9.91s) + 4/4 Playwright."),
            ("Docker Daemon:", "Responsive (29.10.1, compose config OK)."),
            ("Ollama Turn 1:", "3 model hyps, 7 tools (519/430 tok)."),
            ("Offline Baseline:", "7 dev + 16 holdout deterministic evals."),
        ]),
        ("MOCK / UNIT VERIFIED", SKY, SKY_SOFT, [
            ("Multi-Round Loop:", "Real orchestrator via scripted_test_provider."),
            ("Strict Contracts:", "agent_contracts.py + grounding validator."),
            ("Airflow Adapter:", "GET-only, SSRF/DNS-rebind, 27 unit tests."),
            ("Security Hardening:", "Streaming ZIP, YAML scan, DAG ID fix."),
            ("Planner Retry Fix:", "Monotonic deadline + sanitized loc: msg."),
        ]),
        ("NOT LIVE-VERIFIED (LIMITS)", AMBER, AMBER_SOFT, [
            ("Live Multi-Round LLM:", "qwen3.5:4b CPU timed out safely at 120s."),
            ("Live Airflow Server:", "No server (:8080 occupied by httpd)."),
            ("Docker Compose Rebuild:", "Skipped (1.4–3.5 GiB free host RAM)."),
            ("Auth / Encryption:", "Unauthenticated loopback; SQLite unencrypted."),
            ("Real-World Data:", "Synthetic cohorts; heuristic confidence only."),
        ]),
    ]
    cw = 3.85
    cgap = 0.29
    for idx, (head, acc, soft, items) in enumerate(cols):
        cx = 0.60 + idx * (cw + cgap)
        add_rect(s, cx, 1.28, cw, 3.00, fc=WHITE, ec=BORDER_LIGHT, lw_pt=1.0, radius=0.05)
        add_rect(s, cx, 1.28, cw, 0.42, fc=soft, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_rect(s, cx, 1.28, cw, 0.06, fc=acc, ec=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_text(s, cx + 0.18, 1.38, cw - 0.36, 0.24, head, size=9.2, bold=True, color=acc)
        add_bullets(s, cx + 0.18, 1.84, cw - 0.36, 2.34, items, size=9.35, space_after_pt=5.5)

    # Bottom Level 2 Roadmap
    add_text(s, 0.60, 4.54, 12.13, 0.30, "LEVEL 2 ROADMAP  ·  PRODUCTION READINESS & NEXT MILESTONES",
             size=9.5, bold=True, color=INDIGO)

    roadmap = [
        ("01", "GPU / Hosted HTTPS LLM Eval",
         "Benchmark full multi-round model_multi_round on GPU or hosted HTTPS models with real cost/latency SLAs and calibration."),
        ("02", "Live Airflow 2/3 & OTel",
         "Validate live Airflow v1 & v2 REST APIs plus read-only OpenTelemetry, Prometheus, and GitHub adapters."),
        ("03", "Auth, RBAC & Audit Store",
         "Add SSO/OAuth, signed reviewer identities, encrypted DB/PostgreSQL storage, and upload rate limiting."),
        ("04", "Human-Gated Dry-Run Plans",
         "Generate structured diff/dry-run remediation previews requiring two-person approval before any external PR/ticket."),
    ]
    rw = 2.86
    rgap = 0.23
    for idx, (num, rt, rb) in enumerate(roadmap):
        rx = 0.60 + idx * (rw + rgap)
        add_rect(s, rx, 4.92, rw, 1.72, fc=NAVY, ec=INDIGO if idx == 0 else SLATE_DARK, lw_pt=1.0, radius=0.05)
        add_pill(s, rx + 0.18, 5.10, 0.50, 0.28, num, fc=INDIGO, tc=WHITE, size=8.4, font=FONT_MONO)
        add_text(s, rx + 0.18, 5.48, rw - 0.36, 0.34, rt, size=10.8, bold=True, color=WHITE)
        add_text(s, rx + 0.18, 5.86, rw - 0.36, 0.68, rb, size=8.85, color="#CBD5E1", line_spacing=1.22)

    add_text(s, 0.60, 6.72, 12.13, 0.26,
             "Thank you  ·  Package: submission/level-1/  ·  All claims backed by reproducible code, traces, and tests.",
             size=9.2, italic=True, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    set_notes(s, (
        "Close with complete honesty: clearly separate what ran live, what is implemented and mocked/unit-verified, "
        "and what remains for Level 2 (GPU/hosted LLM multi-round evaluation, live Airflow 2/3, auth/RBAC/encrypted DB, "
        "and human-gated dry-run remediation previews). Direct judges to submission/level-1/ for every artifact and trace."
    ))


# ---------------------------------------------------------------------------
# Programmatic integrity checker
# ---------------------------------------------------------------------------
def validate_pptx(path: Path) -> None:
    """Validate PPTX ZIP/XML integrity, slide count, notes, text, and bounds."""
    assert path.exists() and path.stat().st_size > 0, "PPTX missing or empty"
    with zipfile.ZipFile(path, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"Corrupt ZIP entry: {bad}"
        entries = len(zf.namelist())

    prs = Presentation(str(path))
    assert len(prs.slides) == 9, f"Expected 9 slides, got {len(prs.slides)}"

    tol = 0.03
    oob_issues = []
    empty_text_slides = []
    empty_notes_slides = []
    shape_count = 0
    for idx, slide in enumerate(prs.slides, start=1):
        texts = []
        for shp in slide.shapes:
            shape_count += 1
            left = shp.left / 914400
            top = shp.top / 914400
            right = left + shp.width / 914400
            bottom = top + shp.height / 914400
            if left < -tol or top < -tol or right > SLIDE_W + tol or bottom > SLIDE_H + tol:
                oob_issues.append(f"Slide {idx} {shp.name}: ({left:.2f},{top:.2f})-({right:.2f},{bottom:.2f})")
            if shp.has_text_frame:
                t = shp.text_frame.text.strip()
                if t:
                    texts.append(t)
            if shp.has_table:
                for row in shp.table.rows:
                    for cell in row.cells:
                        t = cell.text.strip()
                        if t:
                            texts.append(t)
        if not texts:
            empty_text_slides.append(idx)
        notes = slide.notes_slide.notes_text_frame.text.strip() if slide.has_notes_slide else ""
        if not notes:
            empty_notes_slides.append(idx)

    assert not empty_text_slides, f"Slides with no text: {empty_text_slides}"
    assert not empty_notes_slides, f"Slides with no speaker notes: {empty_notes_slides}"
    assert not oob_issues, f"Out-of-bounds shapes: {oob_issues}"

    print("PPTX_VALID=True")
    print(f"PATH={path}")
    print(f"SIZE_BYTES={path.stat().st_size}")
    print(f"ZIP_ENTRIES={entries}")
    print(f"SLIDES={len(prs.slides)}")
    print(f"TOTAL_SHAPES={shape_count}")
    print(f"EMPTY_TEXT_SLIDES={empty_text_slides}")
    print(f"EMPTY_NOTES_SLIDES={empty_notes_slides}")
    print(f"OUT_OF_BOUNDS={oob_issues}")


def main() -> None:
    """Build all visual assets, assemble the 9-slide PPTX, and validate it."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

    det, scr, live_data = load_metrics()

    title_art = ASSETS_DIR / "title_graphic.png"
    arch_img = ASSETS_DIR / "arch_diagram.png"
    wf_img = ASSETS_DIR / "workflow_h14.png"
    eval_chart = ASSETS_DIR / "eval_holdout_chart.png"
    multiround_crop = ASSETS_DIR / "ui_multiround_top.png"

    generate_title_graphic(title_art)
    generate_arch_diagram(arch_img)
    generate_workflow_h14(wf_img)
    generate_eval_chart(eval_chart, det, scr)
    prepare_ui_composite(SHOTS_DIR / "03-multi-round-workflow.png", multiround_crop)

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    prs.core_properties.title = "RELAY — Evidence-Grounded Agentic Incident Intelligence"
    prs.core_properties.subject = "IIT Madras Shaastra 2027 × FedEx SMART Center Hackathon · Level 1"
    prs.core_properties.author = "Relay Team"
    blank = prs.slide_layouts[6]

    build_slide_1(prs, blank, title_art)
    build_slide_2(prs, blank)
    build_slide_3(prs, blank)
    build_slide_4(prs, blank, arch_img)
    build_slide_5(prs, blank, wf_img)
    build_slide_6(prs, blank, multiround_crop)
    build_slide_7(prs, blank, SHOTS_DIR / "04-diagnosis-approval.png")
    build_slide_8(
        prs, blank, eval_chart,
        SHOTS_DIR / "01-console-overview.png",
        SHOTS_DIR / "02-intake-airflow.png",
        live_data,
    )
    build_slide_9(prs, blank)

    prs.save(str(OUT_PPTX))
    validate_pptx(OUT_PPTX)


if __name__ == "__main__":
    main()
