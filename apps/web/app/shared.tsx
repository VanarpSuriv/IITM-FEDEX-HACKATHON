import { ReactNode, useEffect, useRef } from "react";
import { X, Clock3, CheckCircle2, CircleDashed, CircleX } from "lucide-react";

/** Health response returned by `/api/health` (new backend fields kept optional). */
export type Health = {
  provider: string;
  model: string;
  airflow_configured?: boolean;
  agent_mode?: string;
};

/** Incident summary item returned by `/api/incidents` and `/api/demos`. */
export type Item = {
  id: string;
  name: string;
  signal: string;
  component: string;
  created_at: string;
  origin: string;
  run: number;
  state: string;
  severity?: string;
  classification?: string;
  domain?: string;
  confidence?: number;
  updated?: string;
  last_event?: string;
  evidence_count?: number;
  tool_calls?: number;
  flagged?: number;
  sources?: { kind: string; records: number; path: string }[];
};

/** Investigation hypothesis; supports both playbook and multi-round model origins. */
export type Hyp = {
  id: string;
  description: string;
  status: string;
  reasoning_summary: string;
  confidence: number;
  supporting_evidence: string[];
  contradicting_evidence: string[];
  origin?: "playbook" | "model";
  mechanism?: string | null;
  rationale?: string | null;
  evidence_needed?: string[];
  revision_history?: string[];
};

/** Single audit/SSE trace event emitted during an investigation run. */
export type Log = {
  stage: string;
  event: string;
  sequence: number;
  timestamp: string;
  round?: number | null;
  tool?: string;
  parameters?: object;
  hypotheses?: Hyp[];
  evidence_refs: string[];
  detail?: Record<string, unknown> | null;
};

/** Evidence item retrieved by a registered read-only tool. */
export type Evidence = {
  id: string;
  path: string;
  content_ref: string;
  retrieved_at: string;
  timestamp: string;
  tool: string;
  kind: string;
  content: string;
  flagged: boolean;
  origin?: string;
};

type Claim = {
  description: string;
  evidence_refs: string[];
  timestamp: string;
};

/** Diagnosis outcome vocabulary supporting legacy and multi-round packages. */
export type DiagnosisOutcome =
  | "strongly_supported"
  | "probable"
  | "inconclusive"
  | "false_alarm";

/** Execution usage and budget metadata attached to an investigation package. */
export type UsageInfo = {
  provider: string;
  model: string;
  configured_model?: string | null;
  returned_model?: string | null;
  duration_ms: number;
  tool_calls?: number;
  rounds?: number;
  rounds_completed?: number;
  stop_reason?: string | null;
  input_tokens?: number;
  output_tokens?: number;
  external_services?: string[];
  limits?: Record<string, number>;
  mode?: "deterministic" | "model_multi_round" | "model_fallback";
  model_calls?: number;
  fallback_count?: number;
};

/** Full investigation package returned by `/api/incidents/{id}/package`. */
export type Report = {
  incident: Item;
  detection: {
    severity: string;
    failure_domain: string;
    incident_status: string;
    first_affected_component: string;
    business_impact: string;
    affected_components: string[];
    detection_rationale: string[];
    evidence_refs: string[];
  };
  investigation: {
    timeline: Claim[];
    hypotheses: Hyp[];
    evidence: Evidence[];
    dependencies: {
      upstream: string[];
      downstream: string[];
      evidence_refs: string[];
    };
  };
  diagnosis: {
    status?: "likely" | "inconclusive" | "false_alarm";
    outcome?: DiagnosisOutcome;
    severity?: string | null;
    domain?: string | null;
    affected_components?: string[];
    root_cause: string;
    symptom: string;
    causal_chain: Claim[];
    causal_sequence?: string[];
    confidence: number;
    confidence_basis?: string;
    missing_evidence: string[];
    alternative_explanations: string[];
    limitations?: string[];
    evidence_refs: string[];
  };
  recommendation: {
    action: string;
    target: { component: string; file: string };
    reason: string;
    proposed_change: string;
    risk: string;
    impact: string[];
    validation_plan: string[];
    rollback_plan: string;
    evidence_refs: string[];
    status?: string;
  };
  approval: {
    status: string;
    reviewer: string;
    comments: string;
    decided_at: string;
    changes_applied?: boolean;
  };
  audit: { run: number; trace: Log[] };
  usage: UsageInfo;
};

/** Parsed Airflow provenance metadata derived safely from evidence fields. */
export type AirflowProvenance = {
  dagId?: string;
  runId?: string;
  taskId?: string;
};

export const api = "/api/incidents";

/**
 * Perform a JSON or binary-ZIP request against the local Relay API.
 * Throws a readable Error derived from the FastAPI `detail` payload when present.
 */
export async function request<T>(url: string, data?: object): Promise<T> {
  const r = await fetch(
    url,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type":
              data instanceof File ? "application/zip" : "application/json",
          },
          body: data instanceof File ? data : JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  if (!r.ok) {
    const body = (await r.json().catch(() => ({}))) as { detail?: unknown };
    const message =
      typeof body.detail === "string"
        ? body.detail
        : Array.isArray(body.detail)
          ? "Invalid request parameters"
          : "Unable to load data";
    throw Error(message);
  }
  return r.json();
}

/** Convert snake_case identifiers into readable sentence-case labels. */
export const human = (s?: string | null) =>
  s ? s[0].toUpperCase() + s.slice(1).replaceAll("_", " ") : "—";

/** Format an ISO timestamp into a compact locale timestamp for tables and metadata. */
export const stamp = (s: string) =>
  new Date(s).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

/** Navigate via hash routing without triggering a full page reload. */
export function go(page: string) {
  location.hash = page;
}

/** Concise header badge text describing active provider, mode, and returned model. */
export function formatModelBadge(health?: Health, error?: string): string {
  if (error) return "Disconnected";
  if (!health) return "Connecting";
  const mode = (health.agent_mode || "").toLowerCase();
  if (mode.includes("fallback")) {
    return health.model ? `fallback · ${health.model}` : "fallback";
  }
  if (health.provider === "mock" || mode === "deterministic") {
    return "offline mock";
  }
  return health.model ? `model · ${health.model}` : "model · configured";
}

/** Format investigation execution mode into a short human badge label. */
export function formatModeLabel(mode?: UsageInfo["mode"]): string {
  if (mode === "model_multi_round") return "Multi-round model";
  if (mode === "model_fallback") return "Model fallback";
  return "Deterministic";
}

/**
 * Determine whether an evidence item originated from the read-only Airflow connector.
 * Checks explicit `origin`, incident origin, path, and `content_ref`.
 */
export function isAirflowEvidence(e: Evidence, incidentOrigin?: string): boolean {
  const path = (e.path || "").toLowerCase();
  const ref = (e.content_ref || "").toLowerCase();
  const origin = (e.origin || "").toLowerCase();
  return (
    origin === "airflow" ||
    path.includes("airflow") ||
    ref.startsWith("airflow") ||
    ref.includes("/dagruns/") ||
    ((incidentOrigin || "").toLowerCase() === "airflow" &&
      (path.includes("dag") || ref.includes("dag")))
  );
}

/** Extract safe display provenance (`dagId`, `runId`, `taskId`) from an Airflow evidence path or ref. */
export function parseAirflowProvenance(e: Evidence): AirflowProvenance {
  const source = `${e.path || ""} ${e.content_ref || ""}`;
  const dagMatch =
    source.match(/airflow\/([^/\s:#]+)\/([^/\s:#]+)/i) ||
    source.match(/dags\/([^/\s:#]+)(?:\/dagRuns\/([^/\s:#]+))?/i);
  const taskMatch = source.match(/taskInstances\/([^/\s:#]+)/i);
  const dagId = dagMatch?.[1];
  const runId = dagMatch?.[2] && dagMatch[2] !== "tasks" ? dagMatch[2] : undefined;
  const taskId = taskMatch?.[1];
  return { dagId, runId, taskId };
}

/** Accessible native `<dialog>` wrapper with Escape and backdrop dismissal. */
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section className="pad stack">
        <div className="row">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </dialog>
  );
}

/** Status badge for incident lifecycle and human approval state. */
export function State({ s }: { s: string }) {
  const Icon =
    s === "pending_approval"
      ? Clock3
      : s === "approved"
        ? CheckCircle2
        : s === "rejected"
          ? CircleX
          : CircleDashed;
  return (
    <span className={"badge " + s}>
      <Icon size={14} />
      {s === "pending_approval" ? "Pending review" : human(s)}
    </span>
  );
}

/** Diagnosis outcome pill handling both legacy `incident_status` and new `outcome` fields. */
export function OutcomeBadge({
  outcome,
  diagnosisStatus,
  fallbackStatus,
}: {
  outcome?: DiagnosisOutcome;
  diagnosisStatus?: string;
  fallbackStatus?: string;
}) {
  const defaultStaleOutcome =
    outcome === "inconclusive" &&
    (diagnosisStatus === "likely" || fallbackStatus === "real_incident");
  const raw =
    outcome && !defaultStaleOutcome
      ? outcome
      : fallbackStatus || diagnosisStatus || outcome || "inconclusive";
  const label =
    raw === "strongly_supported"
      ? "Strongly supported"
      : raw === "probable"
        ? "Probable"
        : raw === "false_alarm"
          ? "False alarm"
          : raw === "inconclusive"
            ? "Inconclusive"
            : human(raw);
  const cls = ["strongly_supported", "probable", "inconclusive", "false_alarm"].includes(
    raw,
  )
    ? raw
    : "inconclusive";
  return <span className={"badge outcome " + cls}>{label}</span>;
}

/** Compact severity bar meter with textual label for color-independent accessibility. */
export function Severity({ s }: { s?: string | null }) {
  return (
    <span className={"severity " + (s || "")}>
      <span className="bars" aria-hidden>
        {[1, 2, 3, 4].map((n) => (
          <i
            key={n}
            style={{
              height: n * 3 + 2,
              opacity:
                n > ["", "low", "medium", "high", "critical"].indexOf(s || "")
                  ? 0.2
                  : 1,
            }}
          />
        ))}
      </span>
      {human(s)}
    </span>
  );
}
