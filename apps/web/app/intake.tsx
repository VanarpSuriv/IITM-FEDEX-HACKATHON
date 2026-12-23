import { useEffect, useState } from "react";
import {
  Archive,
  ChevronRight,
  FileText,
  Radio,
  Boxes,
  Upload,
  Server,
  Shield,
} from "lucide-react";
import { api, Item, request, go } from "./shared";

type AirflowHealth = {
  status?: string;
  configured?: boolean;
  metadatabase?: { status?: string };
  scheduler?: { status?: string };
  detail?: string;
};

type ConnectionState =
  | "unchecked"
  | "unconfigured"
  | "healthy"
  | "degraded"
  | "unreachable";

function classifyAirflowHealth(payload: AirflowHealth): {
  state: ConnectionState;
  label: string;
} {
  if (payload.configured === false || payload.status === "unconfigured") {
    return { state: "unconfigured", label: "Not configured" };
  }
  const meta = payload.metadatabase?.status?.toLowerCase();
  const sched = payload.scheduler?.status?.toLowerCase();
  const overall = payload.status?.toLowerCase();
  if (
    overall === "degraded" ||
    overall === "unhealthy" ||
    (meta && meta !== "healthy") ||
    (sched && sched !== "healthy")
  ) {
    return { state: "degraded", label: "Reachable · Degraded" };
  }
  return { state: "healthy", label: "Reachable · Healthy" };
}

function classifyAirflowError(message: string): {
  state: ConnectionState;
  label: string;
} {
  const lower = message.toLowerCase();
  if (
    lower.includes("not configured") ||
    lower.includes("airflow_base_url") ||
    lower.includes("unconfigured")
  ) {
    return { state: "unconfigured", label: "Not configured" };
  }
  return { state: "unreachable", label: "Unreachable" };
}

/**
 * Incident intake view supporting demo bundles, ZIP uploads, manual signals,
 * and the read-only server-configured Airflow connector.
 */
export default function Intake() {
  const [mode, choose] = useState(0);
  const [demos, set] = useState<Item[]>([]);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);

  const [dags, setDags] = useState<{ dag_id: string }[]>([]);
  const [dagsLoaded, setDagsLoaded] = useState(false);
  const [runs, setRuns] = useState<{ dag_run_id: string; state: string }[]>([]);
  const [runsLoaded, setRunsLoaded] = useState(false);
  const [runsBusy, setRunsBusy] = useState(false);
  const [dag, setDag] = useState("");
  const [runId, setRunId] = useState("");
  const [connState, setConnState] = useState<ConnectionState>("unchecked");
  const [connectionLabel, setConnectionLabel] = useState("Not checked");

  useEffect(() => {
    request<Item[]>("/api/demos")
      .then(set)
      .catch((e) => fail((e as Error).message));
  }, []);

  function clearAirflowSelection() {
    setDags([]);
    setDagsLoaded(false);
    setRuns([]);
    setRunsLoaded(false);
    setDag("");
    setRunId("");
  }

  async function submit(path: string, data: object = {}) {
    fail("");
    wait(true);
    try {
      const item = await request<Item>(path, data);
      go("case/" + item.id);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }

  async function checkAirflow() {
    wait(true);
    fail("");
    try {
      const health = await request<AirflowHealth>(
        "/api/connectors/airflow/health",
      );
      const classified = classifyAirflowHealth(health);
      setConnState(classified.state);
      setConnectionLabel(classified.label);
      if (classified.state === "unconfigured") {
        clearAirflowSelection();
        return;
      }
      const list = await request<{ dag_id: string }[]>(
        "/api/connectors/airflow/dags",
      );
      const safeList = Array.isArray(list) ? list : [];
      setDags(safeList);
      setDagsLoaded(true);
      setRuns([]);
      setRunsLoaded(false);
      setDag("");
      setRunId("");
    } catch (e) {
      const msg = (e as Error).message;
      const classified = classifyAirflowError(msg);
      setConnState(classified.state);
      setConnectionLabel(classified.label);
      clearAirflowSelection();
      fail(msg);
    } finally {
      wait(false);
    }
  }

  async function loadRuns(selectedDag: string) {
    setDag(selectedDag);
    setRunId("");
    setRuns([]);
    setRunsLoaded(false);
    fail("");
    if (!selectedDag) return;
    setRunsBusy(true);
    try {
      const list = await request<{ dag_run_id: string; state: string }[]>(
        "/api/connectors/airflow/dags/" +
          encodeURIComponent(selectedDag) +
          "/runs",
      );
      setRuns(Array.isArray(list) ? list : []);
      setRunsLoaded(true);
    } catch (err) {
      setRuns([]);
      setRunsLoaded(false);
      fail((err as Error).message);
    } finally {
      setRunsBusy(false);
    }
  }

  return (
    <div className="stack narrow">
      <a href="#Overview" className="link">
        Back to overview
      </a>
      <h1>New investigation</h1>
      <section className="panel pad stack">
        <h2>Incident source</h2>
        <div className="tabs">
          {["Demo bundle", "Upload ZIP", "Manual signal", "Airflow"].map(
            (x, i) => {
              const Icon = [Boxes, Archive, Radio, Server][i];
              return (
                <button
                  key={x}
                  type="button"
                  onClick={() => {
                    choose(i);
                    fail("");
                  }}
                  aria-pressed={mode === i}
                >
                  <Icon />
                  {x}
                </button>
              );
            },
          )}
        </div>
        {mode === 0 ? (
          <div>
            <p className="muted mb-4">
              Select a sample to inspect its sources before investigating.
            </p>
            {demos.map((d) => (
              <button
                className="option"
                disabled={busy}
                key={d.id}
                onClick={() => submit("/api/demos/" + d.id)}
              >
                <FileText />
                <span>
                  {d.name}
                  <small>{d.signal}</small>
                </span>
                <ChevronRight />
              </button>
            ))}
          </div>
        ) : mode === 1 ? (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                api + "/upload",
                new FormData(e.currentTarget).get("bundle") as File,
              );
            }}
          >
            <label className="upload">
              <Upload />
              Incident ZIP · up to 8 MiB
              <input
                required
                type="file"
                name="bundle"
                accept=".zip,application/zip"
              />
            </label>
            <p>
              Optional incident.json and manifest.json. Include text logs, JSON,
              JSONL, CSV, YAML, Markdown or exported Git history.
            </p>
            <button disabled={busy} className="primary btn">
              Inspect sources
            </button>
          </form>
        ) : mode === 2 ? (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                api + "/signal",
                Object.fromEntries(new FormData(e.currentTarget)),
              );
            }}
          >
            <label>
              Incident name
              <input
                name="name"
                required
                maxLength={160}
                placeholder="Delayed route updates"
              />
            </label>
            <label>
              Abnormal signal
              <textarea
                name="signal"
                required
                maxLength={1800}
                placeholder="What did you observe?"
              />
            </label>
            <label>
              Component (optional)
              <input name="component" maxLength={100} />
            </label>
            <p>
              Signal-only investigations may be inconclusive without independent
              observations.
            </p>
            <button disabled={busy} className="primary btn">
              Inspect signal
            </button>
          </form>
        ) : (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              if (!data.run_id) delete data.run_id;
              submit("/api/connectors/airflow/incidents", data);
            }}
          >
            <div className="readonly-note">
              <span className="actions">
                <Shield size={16} />
                Read-only connector: GET-only, credentials stay server-side
              </span>
              <span
                role="status"
                aria-live="polite"
                className={"badge " + connState}
              >
                {connectionLabel}
              </span>
            </div>
            <p>
              Airflow connection settings (<code>AIRFLOW_BASE_URL</code> and
              optional token) are configured on the server. Relay never triggers
              DAGs or modifies Airflow state.
            </p>
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={checkAirflow}
            >
              Check connection and load DAGs
            </button>
            <label>
              DAG
              <select
                required
                name="dag_id"
                value={dag}
                disabled={busy || !dags.length}
                onChange={(e) => loadRuns(e.target.value)}
              >
                <option value="">
                  {dagsLoaded && !dags.length
                    ? "No DAGs available"
                    : "Select a DAG"}
                </option>
                {dags.map((x) => (
                  <option key={x.dag_id} value={x.dag_id}>
                    {x.dag_id}
                  </option>
                ))}
              </select>
            </label>
            {dagsLoaded && !dags.length && (
              <small role="status">
                Connected to Airflow, but no DAGs were returned.
              </small>
            )}
            <label>
              Execution
              <select
                name="run_id"
                value={runId}
                disabled={busy || runsBusy || !dag}
                onChange={(e) => setRunId(e.target.value)}
              >
                <option value="">
                  {runsBusy
                    ? "Loading executions…"
                    : runsLoaded && !runs.length
                      ? "No recent executions found"
                      : "Recent executions"}
                </option>
                {runs.map((x) => (
                  <option key={x.dag_run_id} value={x.dag_run_id}>
                    {x.dag_run_id} · {x.state}
                  </option>
                ))}
              </select>
            </label>
            {dag && runsLoaded && !runs.length && (
              <small role="status">
                No recent DAG runs were returned for <code>{dag}</code>. Relay
                can still inspect available DAG metadata.
              </small>
            )}
            <label>
              Abnormal signal
              <textarea
                name="signal"
                required
                maxLength={1800}
                placeholder="Describe the failed task, delay, or anomaly observed"
              />
            </label>
            <button className="primary btn" disabled={busy || !dag}>
              Inspect sources
            </button>
          </form>
        )}
        {busy && <p role="status">Validating source…</p>}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
      </section>
    </div>
  );
}
