import { useEffect, useState } from "react";
import {
  Archive,
  ChevronRight,
  FileText,
  Radio,
  Boxes,
  Upload,
} from "lucide-react";
import { api, Item, request, go } from "./shared";
export default function Intake() {
  const [mode, choose] = useState(0),
    [demos, set] = useState<Item[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  useEffect(() => {
    request<Item[]>("/api/demos")
      .then(set)
      .catch((e) => fail(e.message));
  }, []);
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
  return (
    <div className="stack narrow">
      <a href="#Overview" className="link">
        Back to overview
      </a>
      <h1>New investigation</h1>
      <section className="panel pad stack">
        <h2>Incident source</h2>
        <div className="tabs">
          {["Demo bundle", "Upload ZIP", "Manual signal"].map((x, i) => {
            const Icon = [Boxes, Archive, Radio][i];
            return (
              <button
                key={x}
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
          })}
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
        ) : (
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
