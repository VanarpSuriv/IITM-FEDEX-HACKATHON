import { useState, useEffect, ReactNode } from "react";
import {
  CheckCircle2,
  Download,
  Play,
  ShieldCheck,
  Clock3,
  ChevronRight,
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
  Report,
  Evidence,
  Log,
} from "./shared";
const stages = [
  "observe",
  "detect",
  "investigate",
  "diagnose",
  "recommend",
  "approval",
];

function Source({ e }: { e: Evidence }) {
  return (
    <div className="stack">
      <b>{e.content_ref}</b>
      <small>
        {e.tool} · retrieved {e.retrieved_at}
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
            {e.sequence} · {e.timestamp.slice(11, 23)} UTC · {human(e.stage)}{" "}
            {e.round ? "· Round " + e.round : ""}
          </small>
          {e.tool && <code>{e.tool}</code>} {e.event} {refs(e.evidence_refs)}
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
function Live({ events }: { events: Log[] }) {
  const [clock, tick] = useState(Date.now());
  useEffect(() => {
    let timer = setInterval(() => tick(Date.now()), 250);
    return () => clearInterval(timer);
  }, []);
  const hs = events
    .slice()
    .reverse()
    .find((e) => e.hypotheses)?.hypotheses;
  return (
    <section className="stack">
      <h2 aria-live="polite">
        {human(events.at(-1)?.stage || "Starting investigation")}
      </h2>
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
      <div>
        {hs?.map((h) => (
          <p key={h.id}>
            {h.description} · {human(h.status)}
          </p>
        ))}
      </div>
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
  const [item, set] = useState<Item>(),
    [p, report] = useState<Report>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [events, stream] = useState<Log[]>([]),
    [ev, open] = useState<Evidence>(),
    [revision, select] = useState(0),
    [nonce, again] = useState(0);
  useEffect(() => {
    let source: EventSource | undefined,
      active = true;
    async function load() {
      try {
        let row = await request<Item>(base);
        if (!active) return;
        set(row);
        if (row.state === "running") {
          source = new EventSource(base + "/stream?run=" + row.run);
          source.onmessage = (e) => {
            const event: Log = JSON.parse(e.data);
            stream((prev) => [
              ...prev.filter((x) => x.sequence < event.sequence),
              event,
            ]);
          };
          source.addEventListener("done", () => {
            source?.close();
            again((v) => v + 1);
            refresh();
          });
          source.onerror = () => {
            source?.close();
            if (active) again((v) => v + 1);
          };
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
      source?.close();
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
  const d = p?.diagnosis,
    r = p?.recommendation,
    a = p?.approval,
    inv = p?.investigation,
    det = p?.detection;
  const current = p ? 5 : stages.indexOf(events.at(-1)?.stage || "");
  const refs = (ids: string[]) => (
    <span className="refs">
      {ids.map((k) => (
        <button
          key={k}
          onClick={() => open(inv?.evidence.find((x) => x.id === k))}
        >
          {k}
        </button>
      ))}
    </span>
  );
  const page = tab || "Diagnosis";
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
                {busy?"Starting…":"Start investigation"}
              </button>
            </section>
          )}
          {item.state === "running" && <Live events={events} />}
        </>
      )}
      {p && d && r && a && inv && det && (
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
                    <Severity s={det.severity} />
                    <b>{human(det.incident_status)}</b>·{" "}
                    {human(det.failure_domain)}
                  </div>
                  <strong>{Math.round(d.confidence * 100)}% confidence</strong>
                </div>
                <div className="summaryGrid">
                  <div>
                    <small>First affected component</small>
                    <code>{det.first_affected_component}</code>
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
                  <small>{d.confidence_basis}</small>
                  {d.confidence<0.6 && d.missing_evidence.length>0 && <p className="gap-note">{d.missing_evidence[0]}</p>}
                </div>
                <div className="notice">
                  <b>PROPOSED — NOT APPLIED</b>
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
                  {!d.causal_chain.length && <p>No corroborated sequence.</p>}
                </details>
                <details>
                  <summary>Detection and business impact</summary>
                  <p>{det.detection_rationale.join(" ")}</p>
                  <p>{det.business_impact}</p>
                  <p>{det.affected_components.join(", ")}</p>
                  {refs(det.evidence_refs)}
                </details>
                <details>
                  <summary>Hypotheses and contradictions</summary>
                  {inv.hypotheses.map((h) => (
                    <div key={h.id} className="source">
                      <b>{h.description}</b>
                      <p>
                        {human(h.status)} · {Math.round(h.confidence * 100)}% ·{" "}
                        {h.reasoning_summary}
                      </p>
                      Supporting {refs(h.supporting_evidence)} Contrary{" "}
                      {refs(h.contradicting_evidence)}
                    </div>
                  ))}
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
                  <summary>Gaps and alternatives</summary>
                  {[...d.missing_evidence, ...d.alternative_explanations].map(
                    (x) => (
                      <p key={x}>{x}</p>
                    ),
                  )}
                </details>
              </section>
            </>
          )}
          {page === "Evidence" && (
            <section className="panel pad">
              {inv.evidence.map((e) => (
                <details key={e.id}>
                  <summary>
                    {e.id} · {e.content_ref}
                  </summary>
                  <Source e={e} />
                </details>
              ))}
            </section>
          )}
          {page === "Audit" && (
            <section className="panel pad stack">
              <h2>Investigation trace</h2>
              <p>
                {p.usage.model} · {p.usage.tool_calls} tool calls ·{" "}
                {p.usage.rounds} rounds · {p.usage.duration_ms} ms ·{" "}
                {p.usage.stop_reason}
              </p>
              <Audit events={p.audit.trace} refs={refs} />
            </section>
          )}
          {page === "Review" && (
            <section className="panel pad stack">
              <div className="notice">
                <b>PROPOSED — NOT APPLIED</b>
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
                    let action = (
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
                    Decisions are recorded locally. Approval never executes a
                    change.
                  </p>
                  <label>
                    Reviewer
                    <input
                      required
                      name="reviewer"
                      onKeyDown={e=>{if(e.key==="Enter")e.preventDefault()}}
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
          <Source e={ev} />
        </Modal>
      )}
    </div>
  );
}
