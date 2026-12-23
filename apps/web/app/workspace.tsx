import { useState, useEffect, useRef, ReactNode } from "react";
import {
  CheckCircle2,
  Download,
  Play,
  ShieldCheck,
  Clock3,
  ChevronRight,
  RefreshCw,
  Server,
} from "lucide-react";
import {
  api,
  Item,
  request,
  go,
  human,
  stamp,
  Modal,
  State,
  Severity,
  OutcomeBadge,
  Report,
  Evidence,
  Hyp,
  Log,
  formatModeLabel,
  isAirflowEvidence,
  parseAirflowProvenance,
} from "./shared";

const stages = [
  "observe",
  "detect",
  "investigate",
  "diagnose",
  "recommend",
  "approval",
];

const MAX_SSE_RETRIES = 5;

function toStringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((item) =>
    typeof item === "string"
      ? item
      : item && typeof item === "object" && "tool" in item
        ? String((item as { tool: unknown }).tool)
        : item && typeof item === "object" && "id" in item
          ? String((item as { id: unknown }).id)
          : JSON.stringify(item),
  );
}

function AirflowTag({
  e,
  incidentOrigin,
}: {
  e: Evidence;
  incidentOrigin?: string;
}) {
  if (!isAirflowEvidence(e, incidentOrigin)) return null;
  const prov = parseAirflowProvenance(e);
  const parts = [
    prov.dagId ? `dag:${prov.dagId}` : "",
    prov.runId ? `run:${prov.runId}` : "",
    prov.taskId ? `task:${prov.taskId}` : "",
  ].filter(Boolean);
  return (
    <span className="badge airflow" title="Read-only Airflow provenance">
      <Server size={12} />
      Airflow{parts.length ? ` · ${parts.join(" · ")}` : ""}
    </span>
  );
}

function Source({
  e,
  incidentOrigin,
}: {
  e: Evidence;
  incidentOrigin?: string;
}) {
  return (
    <div className="stack">
      <div className="row wrap">
        <b>{e.content_ref}</b>
        <AirflowTag e={e} incidentOrigin={incidentOrigin} />
      </div>
      <small>
        <code>{e.tool}</code> · {e.kind} · path <code>{e.path}</code>
        {e.timestamp ? ` · observed ${e.timestamp}` : ""} · retrieved{" "}
        {e.retrieved_at}
      </small>
      {e.flagged && (
        <p className="error">
          Instruction-like content excluded from diagnosis
        </p>
      )}
      <pre>{e.content}</pre>
    </div>
  );
}

function EventDetail({
  detail,
  refs,
}: {
  detail?: Record<string, unknown> | null;
  refs: (ids: string[]) => ReactNode;
}) {
  if (!detail || typeof detail !== "object") return null;
  const selectedTools = toStringList(detail.selected_tools ?? detail.tools);
  const supporting = toStringList(
    detail.supporting_evidence ?? detail.supporting ?? detail.supporting_ids,
  );
  const contradicting = toStringList(
    detail.contradicting_evidence ??
      detail.contradicting ??
      detail.contradicting_ids,
  );
  const gaps = toStringList(detail.gaps ?? detail.evidence_gaps ?? detail.unresolved);
  const revisions = toStringList(detail.revisions ?? detail.revision_history);
  const stopReason =
    typeof detail.stop_reason === "string" ? detail.stop_reason : "";
  const hypotheses = Array.isArray(detail.hypotheses) ? detail.hypotheses : [];

  const hasStructured =
    selectedTools.length > 0 ||
    supporting.length > 0 ||
    contradicting.length > 0 ||
    gaps.length > 0 ||
    revisions.length > 0 ||
    Boolean(stopReason) ||
    hypotheses.length > 0;

  if (!hasStructured) {
    return (
      <details>
        <summary>Round details</summary>
        <pre>{JSON.stringify(detail, null, 2)}</pre>
      </details>
    );
  }

  return (
    <div className="event-detail">
      {selectedTools.length > 0 && (
        <div className="chip-list">
          <small>Selected tools:</small>
          {selectedTools.map((t, i) => (
            <code key={`${t}-${i}`}>{t}</code>
          ))}
        </div>
      )}
      {supporting.length > 0 && (
        <div className="chip-list">
          <small>Supporting:</small>
          {refs(supporting)}
        </div>
      )}
      {contradicting.length > 0 && (
        <div className="chip-list">
          <small>Contradicting:</small>
          {refs(contradicting)}
        </div>
      )}
      {gaps.length > 0 && (
        <div>
          <small>Evidence gaps:</small>
          <ul className="clean-list">
            {gaps.map((g, i) => (
              <li key={i}>{g}</li>
            ))}
          </ul>
        </div>
      )}
      {revisions.length > 0 && (
        <div>
          <small>Revisions:</small>
          <ul className="clean-list">
            {revisions.map((rev, i) => (
              <li key={i}>{rev}</li>
            ))}
          </ul>
        </div>
      )}
      {hypotheses.length > 0 && (
        <div>
          <small>Hypotheses updated ({hypotheses.length}):</small>
          <ul className="clean-list">
            {hypotheses.map((h, i) => {
              if (typeof h === "string") return <li key={i}>{h}</li>;
              const obj = h as Partial<Hyp>;
              return (
                <li key={obj.id || i}>
                  {obj.id ? <code>{obj.id}</code> : null}{" "}
                  {obj.description || JSON.stringify(h)}{" "}
                  {obj.status ? `· ${human(obj.status)}` : ""}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {stopReason && (
        <small>
          Stop reason: <code>{stopReason}</code>
        </small>
      )}
    </div>
  );
}

function Audit({
  events,
  refs,
  live = false,
}: {
  events: Log[];
  refs: (ids: string[]) => ReactNode;
  live?: boolean;
}) {
  return (
    <div className="stream">
      {(live ? [...events].reverse() : events).map((e) => (
        <div key={e.sequence}>
          <small>
            {e.sequence} · {e.timestamp.slice(11, 23)} UTC · {human(e.stage)}
            {e.round ? ` · Round ${e.round}` : ""}
          </small>
          {e.tool && <code>{e.tool}</code>} {e.event}{" "}
          {e.evidence_refs.length > 0 && refs(e.evidence_refs)}
          <EventDetail detail={e.detail} refs={refs} />
          {e.parameters && (
            <details>
              <summary>Tool parameters</summary>
              <pre>{JSON.stringify(e.parameters, null, 2)}</pre>
            </details>
          )}
        </div>
      ))}
    </div>
  );
}

function HypothesisList({
  hypotheses,
  refs,
}: {
  hypotheses: Hyp[];
  refs: (ids: string[]) => ReactNode;
}) {
  return (
    <div>
      {hypotheses.map((h) => (
        <div key={h.id} className="hyp-card">
          <div className="row wrap">
            <b>{h.description}</b>
            <div className="chip-list">
              {h.origin && (
                <span className={"badge " + h.origin}>
                  {h.origin === "model" ? "Model" : "Playbook"}
                </span>
              )}
              <span className={"badge " + h.status}>{human(h.status)}</span>
              <span className="badge">{Math.round(h.confidence * 100)}%</span>
            </div>
          </div>
          {h.mechanism && (
            <small>
              <strong>Mechanism:</strong> {h.mechanism}
            </small>
          )}
          {h.rationale && (
            <small>
              <strong>Rationale:</strong> {h.rationale}
            </small>
          )}
          {h.reasoning_summary && <p>{h.reasoning_summary}</p>}
          <div className="ev-split">
            <div className="ev-box sup">
              <small>Supporting ({h.supporting_evidence.length})</small>
              {h.supporting_evidence.length
                ? refs(h.supporting_evidence)
                : <span className="muted">None cited</span>}
            </div>
            <div className="ev-box con">
              <small>Contradicting ({h.contradicting_evidence.length})</small>
              {h.contradicting_evidence.length
                ? refs(h.contradicting_evidence)
                : <span className="muted">None cited</span>}
            </div>
          </div>
          {h.evidence_needed && h.evidence_needed.length > 0 && (
            <small>
              <strong>Evidence needed:</strong> {h.evidence_needed.join("; ")}
            </small>
          )}
          {h.revision_history && h.revision_history.length > 0 && (
            <details>
              <summary>Revision history ({h.revision_history.length})</summary>
              <ul className="clean-list">
                {h.revision_history.map((rev, i) => (
                  <li key={i}>{rev}</li>
                ))}
              </ul>
            </details>
          )}
        </div>
      ))}
    </div>
  );
}

function Live({
  events,
  streamState,
  retryAttempt,
  onReconnect,
}: {
  events: Log[];
  streamState: "live" | "reconnecting" | "disconnected";
  retryAttempt: number;
  onReconnect: () => void;
}) {
  const [clock, tick] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => tick(Date.now()), 250);
    return () => clearInterval(timer);
  }, []);
  const latestRound = events.reduce(
    (max, e) => (typeof e.round === "number" && e.round > max ? e.round : max),
    0,
  );
  const hs = events
    .slice()
    .reverse()
    .find((e) => e.hypotheses)?.hypotheses;
  return (
    <section className="stack">
      <div className="row wrap">
        <h2 aria-live="polite">
          {human(events.at(-1)?.stage || "Starting investigation")}
        </h2>
        {latestRound > 0 && (
          <span className="badge mode-multi">Round {latestRound}</span>
        )}
      </div>
      <p>
        {events.filter((e) => e.tool).length} tool calls ·{" "}
        {
          new Set(events.filter((e) => e.tool).flatMap((e) => e.evidence_refs))
            .size
        }{" "}
        records ·{" "}
        {events.length
          ? Math.max(
              0,
              (clock - Date.parse(events[0].timestamp)) / 1000,
            ).toFixed(1)
          : 0}
        s
      </p>
      {streamState !== "live" && (
        <div
          className="reconnect-banner"
          role={streamState === "disconnected" ? "alert" : "status"}
          aria-live="polite"
        >
          <span>
            {streamState === "reconnecting"
              ? `Live stream interrupted. Reconnecting (attempt ${retryAttempt} of ${MAX_SSE_RETRIES})…`
              : `Live stream disconnected after ${MAX_SSE_RETRIES} attempts. The investigation may still be running.`}
          </span>
          <button type="button" className="btn" onClick={onReconnect}>
            <RefreshCw size={14} />
            Reconnect
          </button>
        </div>
      )}
      {hs && hs.length > 0 && (
        <section className="panel pad stack">
          <h3>Active hypotheses</h3>
          {hs.map((h) => (
            <div className="row wrap" key={h.id}>
              <span>
                {h.description}
                {h.mechanism ? ` · ${h.mechanism}` : ""}
              </span>
              <span className="chip-list">
                {h.origin && (
                  <span className={"badge " + h.origin}>
                    {h.origin === "model" ? "Model" : "Playbook"}
                  </span>
                )}
                <span className={"badge " + h.status}>{human(h.status)}</span>
              </span>
            </div>
          ))}
        </section>
      )}
      <section className="panel pad">
        <Audit
          events={events}
          live
          refs={(ids) => <small>{ids.join(" ")}</small>}
        />
      </section>
    </section>
  );
}

/**
 * Detailed incident investigation workspace covering live SSE trace streaming,
 * evidence inspection with Airflow provenance, round-by-round audit telemetry,
 * and the human-only `PROPOSED — NOT APPLIED` review workflow.
 */
export default function Workspace({
  id,
  tab,
  refresh,
}: {
  id: string;
  tab?: string;
  refresh: () => void;
}) {
  const base = api + "/" + id;
  const [item, set] = useState<Item>();
  const [p, report] = useState<Report>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const [events, stream] = useState<Log[]>([]);
  const [ev, open] = useState<Evidence>();
  const [revision, select] = useState(0);
  const [nonce, again] = useState(0);
  const [evFilter, setEvFilter] = useState<
    "all" | "supporting" | "contradicting" | "flagged" | "airflow"
  >("all");
  const [streamState, setStreamState] = useState<
    "live" | "reconnecting" | "disconnected"
  >("live");
  const [retryAttempt, setRetryAttempt] = useState(0);
  const reconnectRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    let source: EventSource | undefined;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let active = true;
    let finished = false;
    let attempts = 0;

    function clearStream() {
      if (retryTimer) {
        clearTimeout(retryTimer);
        retryTimer = undefined;
      }
      source?.close();
      source = undefined;
    }

    function openStream(runNumber: number) {
      if (!active || finished) return;
      clearStream();
      const es = new EventSource(base + "/stream?run=" + runNumber);
      source = es;
      es.onopen = () => {
        if (!active) return;
        setStreamState("live");
      };
      es.onmessage = (e) => {
        if (!active) return;
        attempts = 0;
        setRetryAttempt(0);
        setStreamState("live");
        try {
          const event: Log = JSON.parse(e.data);
          stream((prev) => [
            ...prev.filter((x) => x.sequence < event.sequence),
            event,
          ]);
        } catch {
          // Ignore malformed keepalive frames without crashing the live view.
        }
      };
      es.addEventListener("done", () => {
        finished = true;
        clearStream();
        if (!active) return;
        setStreamState("live");
        setRetryAttempt(0);
        again((v) => v + 1);
        refresh();
      });
      es.onerror = () => {
        clearStream();
        if (!active || finished) return;
        if (attempts >= MAX_SSE_RETRIES) {
          setStreamState("disconnected");
          return;
        }
        attempts += 1;
        setRetryAttempt(attempts);
        setStreamState("reconnecting");
        const backoffMs =
          Math.min(15000, 500 * Math.pow(2, attempts - 1)) +
          Math.floor(Math.random() * 250);
        retryTimer = setTimeout(async () => {
          if (!active || finished) return;
          try {
            const latest = await request<Item>(base);
            if (!active || finished) return;
            set(latest);
            if (latest.state !== "running") {
              finished = true;
              setStreamState("live");
              again((v) => v + 1);
              refresh();
              return;
            }
          } catch {
            // Proceed to reconnect attempt; backoff cap stops infinite loops.
          }
          openStream(runNumber);
        }, backoffMs);
      };
    }

    reconnectRef.current = () => {
      attempts = 0;
      setRetryAttempt(0);
      setStreamState("reconnecting");
      again((v) => v + 1);
    };

    async function load() {
      try {
        const row = await request<Item>(base);
        if (!active) return;
        set(row);
        if (row.state === "running") {
          openStream(row.run);
        } else if (row.state !== "ready" && row.state !== "interrupted") {
          const pack = await request<Report>(
            base + "/package?run=" + (revision || row.run),
          );
          if (active) report(pack);
        }
      } catch (e) {
        if (active) fail((e as Error).message);
      }
    }
    load();
    return () => {
      active = false;
      finished = true;
      reconnectRef.current = null;
      clearStream();
    };
  }, [base, nonce, revision]);

  async function submit(action: string, data: object = {}) {
    fail("");
    wait(true);
    try {
      await request(base + "/" + action, data);
      report(undefined);
      set(undefined);
      stream([]);
      select(0);
      setEvFilter("all");
      again((v) => v + 1);
      refresh();
      go(
        "case/" +
          id +
          (action === "approve" || action === "reject" ? "/Review" : ""),
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }

  const d = p?.diagnosis;
  const r = p?.recommendation;
  const a = p?.approval;
  const inv = p?.investigation;
  const det = p?.detection;
  const usage = p?.usage;
  const current = p ? 5 : stages.indexOf(events.at(-1)?.stage || "");
  const page = tab || "Diagnosis";

  const refs = (ids: string[]) => (
    <span className="refs">
      {ids.map((k) => (
        <button
          key={k}
          type="button"
          onClick={() => open(inv?.evidence.find((x) => x.id === k))}
        >
          {k}
        </button>
      ))}
    </span>
  );

  const supportingIds = new Set<string>([
    ...(d?.evidence_refs || []),
    ...(inv?.hypotheses.flatMap((h) => h.supporting_evidence) || []),
  ]);
  const contradictingIds = new Set<string>(
    inv?.hypotheses.flatMap((h) => h.contradicting_evidence) || [],
  );
  const airflowEvidenceCount =
    inv?.evidence.filter((e) => isAirflowEvidence(e, p?.incident.origin))
      .length || 0;
  const flaggedEvidenceCount =
    inv?.evidence.filter((e) => e.flagged).length || 0;
  const filteredEvidence = (inv?.evidence || []).filter((e) => {
    if (evFilter === "supporting") return supportingIds.has(e.id);
    if (evFilter === "contradicting") return contradictingIds.has(e.id);
    if (evFilter === "flagged") return e.flagged;
    if (evFilter === "airflow") return isAirflowEvidence(e, p?.incident.origin);
    return true;
  });

  const roundsShown = usage?.rounds_completed ?? usage?.rounds ?? 0;
  const toolCallsShown = usage?.tool_calls ?? 0;
  const severityShown = d?.severity ?? det?.severity;
  const domainShown = d?.domain ?? det?.failure_domain;
  const affectedShown =
    d?.affected_components && d.affected_components.length > 0
      ? d.affected_components
      : det?.affected_components || [];

  return (
    <div className="stack detail">
      <div className="row wrap">
        <a className="link" href="#Incidents">
          All incidents
        </a>
        {item && item.run > 1 && (
          <label className="field">
            <select
              aria-label="Run"
              value={revision || item.run}
              onChange={(e) => {
                report(undefined);
                select(+e.target.value);
              }}
            >
              {Array.from({ length: item.run }, (_, i) => (
                <option key={i} value={i + 1}>
                  Run {i + 1}
                </option>
              ))}
            </select>
            <ChevronRight />
          </label>
        )}
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!item && !error && <p>Loading investigation…</p>}
      {item && (
        <>
          <div className="row wrap">
            <div>
              <small>
                {item.id} · {stamp(item.created_at)} · {item.origin}
              </small>
              <h1>{item.name}</h1>
            </div>
            <State s={a?.status || item.state} />
          </div>
          <div className="stages">
            {stages.map((s, i) => (
              <span key={s} className={i <= current ? "reached" : ""}>
                {i < current || (a && a.status !== "pending_approval") ? (
                  <CheckCircle2 />
                ) : i === current ? (
                  <Clock3 />
                ) : null}
                {human(s)}
              </span>
            ))}
          </div>
          {["ready", "interrupted"].includes(item.state) && (
            <section className="panel pad stack">
              <h2>Abnormal signal</h2>
              <p>{item.signal}</p>
              {item.state === "interrupted" && (
                <p className="error">
                  Previous run interrupted. You can retry with the same sources.
                </p>
              )}
              <h2>Detected sources ({item.sources?.length})</h2>
              {Boolean(item.flagged) && (
                <p className="error">
                  {item.flagged} suspicious records excluded from scoring.
                </p>
              )}
              <div>
                {item.sources?.map((s) => (
                  <div className="row source" key={s.path}>
                    <code>{s.path}</code>
                    <small>
                      {s.kind} · {s.records} records
                    </small>
                  </div>
                ))}
              </div>
              <button
                className="primary btn"
                disabled={busy}
                onClick={() => submit("investigate")}
              >
                <Play />
                {busy ? "Starting…" : "Start investigation"}
              </button>
            </section>
          )}
          {item.state === "running" && (
            <Live
              events={events}
              streamState={streamState}
              retryAttempt={retryAttempt}
              onReconnect={() => reconnectRef.current?.()}
            />
          )}
        </>
      )}
      {p && d && r && a && inv && det && usage && (
        <>
          <div className="tabs">
            {["Diagnosis", "Evidence", "Audit", "Review"].map((t) => (
              <a
                key={t}
                href={"#case/" + id + "/" + t}
                aria-current={t === page ? "page" : undefined}
              >
                {t}
                {t === "Evidence" ? " (" + inv.evidence.length + ")" : ""}
              </a>
            ))}
          </div>
          {page === "Diagnosis" && (
            <>
              <div className="panel pad stack">
                <div className="row wrap">
                  <div className="actions wrap">
                    <Severity s={severityShown} />
                    <OutcomeBadge
                      outcome={d.outcome}
                      diagnosisStatus={d.status}
                      fallbackStatus={det.incident_status}
                    />
                    {domainShown && (
                      <span className="badge">{human(domainShown)}</span>
                    )}
                    {usage.mode && (
                      <span
                        className={
                          "badge " +
                          (usage.mode === "model_multi_round"
                            ? "mode-multi"
                            : usage.mode === "model_fallback"
                              ? "fallback"
                              : "playbook")
                        }
                      >
                        {formatModeLabel(usage.mode)}
                      </span>
                    )}
                  </div>
                  <div className="confidence-wrap">
                    <strong>{Math.round(d.confidence * 100)}% confidence</strong>
                    <span
                      className="badge heuristic"
                      title="Heuristic evidence-based score, not statistically calibrated"
                    >
                      heuristic
                    </span>
                  </div>
                </div>
                <div className="meta-grid">
                  <div className="meta-card">
                    <small>Rounds</small>
                    <b>{roundsShown}</b>
                  </div>
                  <div className="meta-card">
                    <small>Tool calls</small>
                    <b>{toolCallsShown}</b>
                  </div>
                  {usage.model_calls !== undefined && (
                    <div className="meta-card">
                      <small>Model calls</small>
                      <b>{usage.model_calls}</b>
                    </div>
                  )}
                  <div className="meta-card">
                    <small>Stop reason</small>
                    <b>{usage.stop_reason || "—"}</b>
                  </div>
                </div>
                <div className="summaryGrid">
                  <div>
                    <small>First affected component</small>
                    <code>{det.first_affected_component}</code>
                    {affectedShown.length > 0 && (
                      <small>
                        Affected: {affectedShown.join(", ")}
                      </small>
                    )}
                  </div>
                  <div>
                    <small>Symptom</small>
                    {d.symptom}
                  </div>
                </div>
                <div>
                  <h2>Root cause</h2>
                  <p>{d.root_cause}</p>
                  {refs(d.evidence_refs)}
                  <small>
                    {d.confidence_basis || "heuristic"} · not statistically
                    calibrated
                  </small>
                  {d.confidence < 0.6 && d.missing_evidence.length > 0 && (
                    <p className="gap-note">{d.missing_evidence[0]}</p>
                  )}
                </div>
                <div className="notice">
                  <span className="badge proposed">PROPOSED — NOT APPLIED</span>
                  <p>{r.proposed_change}</p>
                  <a className="link" href={"#case/" + id + "/Review"}>
                    <ShieldCheck />
                    Review recommendation
                  </a>
                </div>
              </div>
              <section className="panel pad">
                <details open>
                  <summary>Causal chain</summary>
                  {d.causal_chain.map((c, i) => (
                    <div className="source" key={i}>
                      {i + 1}. {c.description} {refs(c.evidence_refs)}
                    </div>
                  ))}
                  {!d.causal_chain.length &&
                    (!d.causal_sequence || !d.causal_sequence.length) && (
                      <p>No corroborated sequence.</p>
                    )}
                  {d.causal_sequence && d.causal_sequence.length > 0 && (
                    <div className="subsection">
                      <small>Causal sequence</small>
                      <ol className="clean-list">
                        {d.causal_sequence.map((step, i) => (
                          <li key={i}>{step}</li>
                        ))}
                      </ol>
                    </div>
                  )}
                </details>
                <details>
                  <summary>Detection and business impact</summary>
                  <p>{det.detection_rationale.join(" ")}</p>
                  <p>{det.business_impact}</p>
                  <p>{affectedShown.join(", ")}</p>
                  {refs(det.evidence_refs)}
                </details>
                <details open>
                  <summary>
                    Hypotheses and contradictions ({inv.hypotheses.length})
                  </summary>
                  <HypothesisList hypotheses={inv.hypotheses} refs={refs} />
                </details>
                <details>
                  <summary>Timeline</summary>
                  {inv.timeline.map((c, i) => (
                    <div key={i} className="source">
                      <small>{c.timestamp}</small>
                      {c.description} {refs(c.evidence_refs)}
                    </div>
                  ))}
                  {!inv.timeline.length && <p>No dated observations.</p>}
                </details>
                <details>
                  <summary>Dependencies</summary>
                  <div className="flow">
                    {[
                      inv.dependencies.upstream,
                      [det.first_affected_component],
                      inv.dependencies.downstream,
                    ].map((list, i) => (
                      <div key={i}>
                        <small>
                          {["Upstream", "First affected", "Downstream"][i]}
                        </small>
                        {list.join(", ") || "Unknown"}
                      </div>
                    ))}
                  </div>
                  {refs(inv.dependencies.evidence_refs)}
                </details>
                <details>
                  <summary>Gaps, alternatives, and limitations</summary>
                  {d.missing_evidence.length > 0 && (
                    <div className="subsection">
                      <small>Missing evidence</small>
                      <ul className="clean-list">
                        {d.missing_evidence.map((x, i) => (
                          <li key={i}>{x}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {d.alternative_explanations.length > 0 && (
                    <div className="subsection">
                      <small>Alternative explanations</small>
                      <ul className="clean-list">
                        {d.alternative_explanations.map((x, i) => (
                          <li key={i}>{x}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {d.limitations && d.limitations.length > 0 && (
                    <div className="subsection">
                      <small>Limitations</small>
                      <ul className="clean-list">
                        {d.limitations.map((x, i) => (
                          <li key={i}>{x}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {!d.missing_evidence.length &&
                    !d.alternative_explanations.length &&
                    !(d.limitations && d.limitations.length) && (
                      <p>None recorded.</p>
                    )}
                </details>
              </section>
            </>
          )}
          {page === "Evidence" && (
            <section className="panel pad stack">
              <div className="row wrap">
                <div className="chip-list">
                  <button
                    type="button"
                    className="pill-btn"
                    aria-pressed={evFilter === "all"}
                    onClick={() => setEvFilter("all")}
                  >
                    All ({inv.evidence.length})
                  </button>
                  <button
                    type="button"
                    className="pill-btn"
                    aria-pressed={evFilter === "supporting"}
                    onClick={() => setEvFilter("supporting")}
                  >
                    Supporting ({supportingIds.size})
                  </button>
                  <button
                    type="button"
                    className="pill-btn"
                    aria-pressed={evFilter === "contradicting"}
                    onClick={() => setEvFilter("contradicting")}
                  >
                    Contradicting ({contradictingIds.size})
                  </button>
                  {flaggedEvidenceCount > 0 && (
                    <button
                      type="button"
                      className="pill-btn"
                      aria-pressed={evFilter === "flagged"}
                      onClick={() => setEvFilter("flagged")}
                    >
                      Flagged ({flaggedEvidenceCount})
                    </button>
                  )}
                  {airflowEvidenceCount > 0 && (
                    <button
                      type="button"
                      className="pill-btn"
                      aria-pressed={evFilter === "airflow"}
                      onClick={() => setEvFilter("airflow")}
                    >
                      Airflow ({airflowEvidenceCount})
                    </button>
                  )}
                </div>
              </div>
              <div>
                {filteredEvidence.map((e) => (
                  <details key={e.id}>
                    <summary>
                      {e.id} · {e.content_ref}{" "}
                      {supportingIds.has(e.id) && (
                        <span className="badge supported">Supporting</span>
                      )}{" "}
                      {contradictingIds.has(e.id) && (
                        <span className="badge contradicted">
                          Contradicting
                        </span>
                      )}{" "}
                      <AirflowTag e={e} incidentOrigin={p.incident.origin} />
                    </summary>
                    <Source e={e} incidentOrigin={p.incident.origin} />
                  </details>
                ))}
                {!filteredEvidence.length && (
                  <p className="empty">No evidence matches this filter.</p>
                )}
              </div>
            </section>
          )}
          {page === "Audit" && (
            <section className="panel pad stack">
              <h2>Investigation trace &amp; usage</h2>
              <div className="meta-grid">
                <div className="meta-card">
                  <small>Mode</small>
                  <b>{formatModeLabel(usage.mode)}</b>
                </div>
                <div className="meta-card">
                  <small>Provider</small>
                  <b>{usage.provider}</b>
                </div>
                <div className="meta-card">
                  <small>Returned model</small>
                  <b>{usage.returned_model || usage.model || "—"}</b>
                  {(usage.configured_model || usage.model) &&
                    (usage.configured_model || usage.model) !==
                      (usage.returned_model || usage.model) && (
                      <small>
                        Configured: {usage.configured_model || usage.model}
                      </small>
                    )}
                </div>
                <div className="meta-card">
                  <small>Input / Output tokens</small>
                  <b>
                    {usage.input_tokens ?? 0} / {usage.output_tokens ?? 0}
                  </b>
                </div>
                <div className="meta-card">
                  <small>Model calls</small>
                  <b>{usage.model_calls ?? 0}</b>
                </div>
                <div className="meta-card">
                  <small>Fallbacks</small>
                  <b>{usage.fallback_count ?? 0}</b>
                </div>
                <div className="meta-card">
                  <small>Rounds / Tool calls</small>
                  <b>
                    {roundsShown} / {toolCallsShown}
                  </b>
                </div>
                <div className="meta-card">
                  <small>Duration</small>
                  <b>{usage.duration_ms} ms</b>
                </div>
                <div className="meta-card">
                  <small>Stop reason</small>
                  <b>{usage.stop_reason || "—"}</b>
                </div>
              </div>
              <div className="row wrap">
                <div className="chip-list">
                  <small>External services:</small>
                  {usage.external_services && usage.external_services.length > 0 ? (
                    usage.external_services.map((svc) => (
                      <code key={svc}>{svc}</code>
                    ))
                  ) : (
                    <span className="badge playbook">None (local only)</span>
                  )}
                </div>
                {usage.limits && Object.keys(usage.limits).length > 0 && (
                  <div className="chip-list">
                    <small>Limits:</small>
                    {Object.entries(usage.limits).map(([k, v]) => (
                      <span className="badge" key={k}>
                        {k}: {v}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <Audit events={p.audit.trace} refs={refs} />
            </section>
          )}
          {page === "Review" && (
            <section className="panel pad stack">
              <div className="notice">
                <span className="badge proposed">PROPOSED — NOT APPLIED</span>
                <h2>{r.action}</h2>
                <p>{r.proposed_change}</p>
              </div>
              <div>
                <b>Target</b>
                <p>
                  {r.target.component} {r.target.file}
                </p>
              </div>
              <div>
                <b>Reason</b>
                <p>{r.reason}</p>
                {refs(r.evidence_refs)}
              </div>
              <p>
                <b>Impact</b> · {r.impact.join(", ") || "Unknown"}
              </p>
              <p>
                <b>Risk</b> · {r.risk}
              </p>
              <div>
                <b>Validation plan</b>
                {r.validation_plan.map((x, i) => (
                  <p key={x}>
                    {i + 1}. {x}
                  </p>
                ))}
              </div>
              <p>
                <b>Rollback</b> · {r.rollback_plan}
              </p>
              {a.status === "pending_approval" ? (
                <form
                  className="stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const action = (
                      (e.nativeEvent as SubmitEvent)
                        .submitter as HTMLButtonElement
                    )?.value;
                    if (action)
                      submit(action, {
                        ...Object.fromEntries(new FormData(e.currentTarget)),
                        run: p.audit.run,
                      });
                  }}
                >
                  <h2>Human review</h2>
                  <p>
                    Decisions are recorded locally. Approval never executes or
                    applies a change.
                  </p>
                  <label>
                    Reviewer
                    <input
                      required
                      name="reviewer"
                      onKeyDown={(e) => {
                        if (e.key === "Enter") e.preventDefault();
                      }}
                      maxLength={160}
                      placeholder="Reviewer alias"
                    />
                  </label>
                  <label>
                    Comments (optional)
                    <textarea name="comments" maxLength={1500} />
                  </label>
                  {busy && <p role="status">Recording review…</p>}
                  <div className="actions wrap">
                    <button
                      disabled={busy}
                      className="primary btn"
                      value="approve"
                    >
                      Approve recommendation
                    </button>
                    <button disabled={busy} className="btn" value="reject">
                      Reject
                    </button>
                    <button
                      disabled={busy}
                      className="btn"
                      value="request-investigation"
                    >
                      Request more investigation
                    </button>
                  </div>
                </form>
              ) : (
                <p>
                  {human(a.status)} · {a.reviewer} · {stamp(a.decided_at)}{" "}
                  {a.comments}
                </p>
              )}
            </section>
          )}
          <div className="actions wrap">
            {["package", "report", "trace", "usage"].map((x, i) => (
              <a
                key={x}
                className="btn"
                href={base + "/" + x + "?run=" + p.audit.run}
                download={id + "-" + x + (x === "report" ? ".md" : ".json")}
              >
                <Download />
                {["Package JSON", "Markdown", "Trace", "Usage"][i]}
              </a>
            ))}
          </div>
        </>
      )}
      {ev && (
        <Modal title={ev.id} close={() => open(undefined)}>
          <Source e={ev} incidentOrigin={p?.incident.origin} />
        </Modal>
      )}
    </div>
  );
}
