import { ReactNode, useEffect, useRef } from "react";
import { X, Clock3, CheckCircle2, CircleDashed, CircleX } from "lucide-react";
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
export type Hyp = {
  id: string;
  description: string;
  status: string;
  reasoning_summary: string;
  confidence: number;
  supporting_evidence: string[];
  contradicting_evidence: string[];
};
export type Log = {
  stage: string;
  event: string;
  sequence: number;
  timestamp: string;
  round: number;
  tool?: string;
  parameters?: object;
  hypotheses?: Hyp[];
  evidence_refs: string[];
};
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
};
type Claim = {
  description: string;
  evidence_refs: string[];
  timestamp: string;
};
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
    root_cause: string;
    symptom: string;
    causal_chain: Claim[];
    confidence: number;
    confidence_basis: string;
    missing_evidence: string[];
    alternative_explanations: string[];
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
  };
  approval: {
    status: string;
    reviewer: string;
    comments: string;
    decided_at: string;
  };
  audit: { run: number; trace: Log[] };
  usage: {
    provider: string;
    model: string;
    duration_ms: number;
    tool_calls: number;
    rounds: number;
    stop_reason: string;
  };
};
export const api = "/api/incidents";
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
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => ({}))).detail || "Unable to load data",
    );
  return r.json();
}
export const human = (s?: string) =>
  s ? s[0].toUpperCase() + s.slice(1).replaceAll("_", " ") : "—";
export const stamp = (s: string) =>
  new Date(s).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
export function go(page: string) {
  location.hash = page;
}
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
export function State({ s }: { s: string }) {
  let Icon =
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
export function Severity({ s }: { s?: string }) {
  return (
    <span className={"severity " + s}>
      <span className="bars">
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
