"use client";
import { useEffect, useState } from "react";
import {
  Layers,
  LayoutDashboard,
  Inbox,
  ShieldCheck,
  Activity,
  PanelLeft,
  ChevronRight,
  Search,
  Plus,
  TriangleAlert,
  Clock3,
  CalendarDays,
  ChevronDown,
  ArrowUpDown,
  BookOpen,
  Database,
  KeyRound,
  Boxes,
  Network,
  Server,
  Workflow,
  Radio,
  Menu,
  SlidersHorizontal,
  ScanSearch,
  TableProperties,
  LucideIcon,
  RefreshCw,
} from "lucide-react";
import {
  api,
  Item,
  Health,
  formatModelBadge,
  request,
  human,
  stamp,
  go,
  Modal,
  Severity,
  State,
} from "./shared";
import Workspace from "./workspace";
import Intake from "./intake";

const nav: [string, LucideIcon][] = [
  ["Overview", LayoutDashboard],
  ["Incidents", Inbox],
  ["Approvals", ShieldCheck],
  ["Activity log", Activity],
];
const categories = [
  ["real_incident", "Real incidents", "#6153de"],
  ["false_alarm", "False alarms", "#25b599"],
  ["inconclusive", "Inconclusive", "#f5af41"],
];
const icons: Record<string, LucideIcon> = {
  data_pipeline: Workflow,
  schema_contract: TableProperties,
  access_connectivity: KeyRound,
  api_dependency: Network,
  infrastructure_configuration: Server,
  data_quality: Database,
};
function Category({ domain }: { domain?: string }) {
  const Icon = icons[domain || ""] || Boxes;
  return (
    <span className={"square " + domain}>
      <Icon />
    </span>
  );
}
function Classification({ items }: { items: Item[] }) {
  const [hover, set] = useState("");
  let offset = 0;
  const values = categories.map(([id, label, color]) => {
    const count = items.filter((x) => x.classification === id).length;
    const pct = (100 * count) / (items.length || 1);
    const item = { id, label, color, count, pct, offset };
    offset += pct;
    return item;
  });
  const current = values.find((x) => x.id === hover);
  return (
    <section className="panel pad classification">
      <h2>Incident classification</h2>
      <div className="ring" onMouseLeave={() => set("")}>
        <svg
          viewBox="0 0 120 120"
          role="img"
          aria-label="Classifications by number of investigations"
        >
          <circle
            cx="60"
            cy="60"
            r="50"
            fill="none"
            stroke="#eef0f5"
            strokeWidth="13"
          />
          {values.map(
            (v) =>
              v.count > 0 && (
                <circle
                  key={v.id}
                  onMouseEnter={() => set(v.id)}
                  cx="60"
                  cy="60"
                  r="50"
                  fill="none"
                  stroke={v.color}
                  strokeWidth={hover === v.id ? 15 : 13}
                  pathLength="100"
                  strokeDasharray={
                    Math.max(0.1, v.pct - (v.pct === 100 ? 0 : 0.55)) + " 100"
                  }
                  strokeDashoffset={-v.offset}
                  transform="rotate(-90 60 60)"
                />
              ),
          )}
        </svg>
        <div>
          <strong>{current?.count ?? items.length}</strong>
          <small>{current?.label || "Total incidents"}</small>
        </div>
      </div>
      <div>
        {values.map((v) => (
          <button
            key={v.id}
            className="legend"
            onMouseEnter={() => set(v.id)}
            onMouseLeave={() => set("")}
            onFocus={() => set(v.id)}
            onBlur={() => set("")}
            onClick={() => go("Incidents/" + v.id)}
          >
            <i style={{ background: v.color }} />
            {v.label}
            <b>{v.count}</b>
            <small>{Math.round(v.pct)}%</small>
          </button>
        ))}
      </div>
    </section>
  );
}
function History({
  items,
  compact = false,
}: {
  items: Item[];
  compact?: boolean;
}) {
  const [query, set] = useState(""),
    [filter, choose] = useState(""),
    [asc, sort] = useState(false),
    [page, change] = useState(0);
  const rows = items.filter(
    (i) =>
      (!filter || i.severity === filter) &&
      [i.name, i.id, i.domain, i.component]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  if (asc) rows.reverse();
  const shown = compact
    ? rows.slice(0, 5)
    : rows.slice(page * 10, page * 10 + 10);
  return (
    <section className="panel history">
      {compact ? (
        <div className="row heading">
          <h2>Recent incidents</h2>
          <a href="#Incidents" className="link">
            View all <ChevronRight size={15} />
          </a>
        </div>
      ) : (
        <div className="row heading wrap">
          <label className="field">
            <Search />
            <input
              aria-label="Filter incidents"
              placeholder="Filter by name, ID or component"
              value={query}
              onChange={(e) => {
                set(e.target.value);
                change(0);
              }}
            />
          </label>
          <label className="field">
            <SlidersHorizontal />
            <select
              aria-label="Severity"
              value={filter}
              onChange={(e) => {
                choose(e.target.value);
                change(0);
              }}
            >
              <option value="">All severities</option>
              {["critical", "high", "medium", "low", "unknown"].map((x) => (
                <option key={x} value={x}>
                  {human(x)}
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
        </div>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Incident</th>
              <th>Severity</th>
              {!compact && <th>Review status</th>}
              <th>Confidence</th>
              <th>
                <button onClick={() => sort(!asc)}>
                  Created <ArrowUpDown size={13} />
                </button>
              </th>
              <th />
            </tr>
          </thead>
          <tbody>
            {shown.map((i) => (
              <tr key={i.id} onClick={() => go("case/" + i.id)}>
                <td>
                  <a href={"#case/" + i.id} className="incident">
                    <Category domain={i.domain} />
                    <span>
                      <b>{i.name}</b>
                      <small>{i.id}</small>
                    </span>
                  </a>
                </td>
                <td>
                  <Severity s={i.severity} />
                </td>
                {!compact && (
                  <td>
                    <State s={i.state} />
                  </td>
                )}
                <td>
                  {i.confidence == null ? (
                    "—"
                  ) : (
                    <span className="confidence">
                      <span>
                        <i style={{ width: i.confidence * 100 + "%" }} />
                      </span>
                      {Math.round(i.confidence * 100)}%
                    </span>
                  )}
                </td>
                <td className="muted">{stamp(i.created_at)}</td>
                <td>
                  <ChevronRight size={16} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!shown.length && (
        <p className="empty">
          No matching incidents. Start a new investigation or change filters.
        </p>
      )}
      {!compact && rows.length > 10 && (
        <div className="row pad">
          <button disabled={!page} onClick={() => change(page - 1)}>
            Previous
          </button>
          Page {page + 1}
          <button
            disabled={(page + 1) * 10 >= rows.length}
            onClick={() => change(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
function ActivityList({
  items,
  compact = false,
}: {
  items: Item[];
  compact?: boolean;
}) {
  const sorted = items
    .slice()
    .sort((a, b) =>
      (b.updated || b.created_at).localeCompare(a.updated || a.created_at),
    );
  return (
    <section className="panel feed">
      <div className="heading row">
        <h2>{compact ? "Recent activity" : "Latest event per incident"}</h2>
        {compact && (
          <a className="link" href="#Activity log">
            View log <ChevronRight size={15} />
          </a>
        )}
      </div>
      {sorted.slice(0, compact ? 4 : undefined).map((i) => (
        <a href={"#case/" + i.id + "/Audit"} key={i.id} className="eventRow">
          <span className="square">
            <ScanSearch />
          </span>
          <div>
            <b>{i.name}</b>
            <small>{i.last_event || human(i.state)}</small>
          </div>
          <span className="spacer" />
          {i.run > 0 && (
            <span className="muted">
              {i.tool_calls ?? "—"} tool calls · {i.evidence_count ?? "—"}{" "}
              records
            </span>
          )}
          <small>{stamp(i.updated || i.created_at)}</small>
        </a>
      ))}
      {!items.length && <p className="empty">No events recorded.</p>}
    </section>
  );
}

export default function Page() {
  const [updated, sync] = useState("");
  const [route, routeTo] = useState("Overview"),
    [items, update] = useState<Item[]>([]),
    [health, connected] = useState<Health>(),
    [error, fail] = useState(""),
    [ready, loaded] = useState(false);
  const [menu, toggle] = useState(false),
    [collapsed, collapse] = useState(false),
    [search, find] = useState(false),
    [q, query] = useState(""),
    [days, period] = useState(7);
  function refresh() {
    Promise.all([
      request<Item[]>(api),
      request<Health>("/api/health"),
    ])
      .then(([data, h]) => {
        sync(new Date().toLocaleTimeString("en-GB"));
        update(data);
        connected(h);
        fail("");
        loaded(true);
      })
      .catch(() =>
        fail(
          "Cannot reach the incident API. Check the local server and retry.",
        ),
      );
  }
  useEffect(() => {
    function navigate() {
      routeTo(decodeURIComponent(location.hash.slice(1)) || "Overview");
      toggle(false);
      find(false);
      query("");
      refresh();
      window.scrollTo(0, 0);
    }
    function key(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        find(true);
      }
      if (e.key === "Escape") toggle(false);
    }
    navigate();
    let timer = setInterval(() => { if (!document.hidden) refresh() }, 8000);
    document.addEventListener("visibilitychange", resume);
    function resume(){ if (!document.hidden) refresh() }
    window.addEventListener("hashchange", navigate);
    window.addEventListener("keydown", key);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", resume);
      window.removeEventListener("hashchange", navigate);
      window.removeEventListener("keydown", key);
    };
  }, []);
  const [view, arg, tab] = route.split("/");
  const active =
    view === "case" || view === "New investigation" ? "Incidents" : view;
  const pending = items.filter((i) => i.state === "pending_approval");
  const scoped = items.filter(
    (i) => !days || Date.now() - Date.parse(i.created_at) < days * 86400000,
  );
  const complete = scoped.filter((i) => i.classification);
  const stats: [string, number, LucideIcon, string][] = [
    ["Investigated", complete.length, Layers, "complete"],
    [
      "Active investigations",
      scoped.filter((i) => i.state === "running").length,
      Radio,
      "running",
    ],
    [
      "High & critical",
      scoped.filter((i) => ["high", "critical"].includes(i.severity || ""))
        .length,
      TriangleAlert,
      "severe",
    ],
    [
      "Pending approvals",
      scoped.filter((i) => i.state === "pending_approval").length,
      Clock3,
      "pending_approval",
    ],
  ];
  const filtered = (arg ? scoped : items).filter(
    (i) =>
      !arg ||
      (arg === "complete"
        ? i.classification
        : arg === "severe"
          ? ["high", "critical"].includes(i.severity || "")
          : i.state === arg || i.classification === arg),
  );
  return (
    <div
      className={[
        "shell",
        menu ? "open" : "",
        collapsed ? "collapsed" : "",
      ].join(" ")}
    >
      <a className="skip" href="#content" onClick={e=>{e.preventDefault();document.getElementById("content")?.focus()}}>Skip to content</a>
      {menu && (
        <button
          aria-label="Dismiss menu"
          className="shade"
          onClick={() => toggle(false)}
        />
      )}
      <aside id="navigation">
        <a href="#Overview" className="brand" aria-label="Relay overview" onClick={()=>toggle(false)}>
          <svg width="31" height="31" viewBox="0 0 36 36" aria-hidden>
            <path
              fill="currentColor"
              d="M18 1 35 10 18 19 1 10zM1 18l5-3 12 6.5L30 15l5 3-17 9zM1 26l5-3 12 6.5L30 23l5 3-17 9z"
            />
          </svg>
          <strong>Relay</strong>
        </a>
        <nav>
          <small>Workspace</small>
          {nav.map(([n, Icon]) => (
            <a
              title={n}
              key={n}
              onClick={() => toggle(false)}
              href={"#" + n}
              aria-current={active === n ? "page" : undefined}
            >
              <Icon />
              <span>{n}</span>
              {n === "Approvals" && pending.length > 0 && (
                <b>{pending.length}</b>
              )}
            </a>
          ))}
        </nav>
        <div className="bottom">
          <a href="/docs" target="_blank" title="API documentation">
            <BookOpen />
            <span>API documentation</span>
          </a>
          <div className="identity">
            <div className="avatar">LO</div>
            <div>
              <b>Local operator</b>
              <small>Read-only workspace</small>
            </div>
          </div>
        </div>
      </aside>
      <main inert={menu}>
        <header>
          <div className="flex items-center gap-3">
            <button
              className="icon desktop"
              aria-controls="navigation" aria-expanded={!collapsed}
              aria-label={collapsed?"Expand sidebar":"Collapse sidebar"}
              onClick={() => collapse(!collapsed)}
            >
              <PanelLeft />
            </button>
            <button
              className="icon mobile"
              aria-label="Open menu"
              aria-expanded={menu} aria-controls="navigation"
              onClick={() => toggle(true)}
            >
              <Menu />
            </button>
            <span className="crumb">Workspace</span>
            <ChevronRight className="crumb" size={15} />
            <b>{active}</b>
          </div>
          <div className="flex items-center gap-5">
            <button
              className="search"
              onClick={() => find(true)}
              aria-label="Search incidents"
            >
              <Search />
              <span>Search incidents…</span>
              <kbd>Ctrl K</kbd>
            </button>
            <span
              className="model"
              title={
                health
                  ? [
                      `provider: ${health.provider}`,
                      `model: ${health.model}`,
                      health.agent_mode ? `mode: ${health.agent_mode}` : "",
                      health.airflow_configured !== undefined
                        ? `airflow: ${health.airflow_configured ? "configured" : "unconfigured"}`
                        : "",
                    ]
                      .filter(Boolean)
                      .join(" · ")
                  : undefined
              }
            >
              <i
                className={
                  error
                    ? "down"
                    : (health?.agent_mode || "").toLowerCase().includes("fallback")
                      ? "warn"
                      : ""
                }
              />
              <span>{formatModelBadge(health, error)}</span>
            </span>
          </div>
        </header>
        <article id="content" tabIndex={-1}>
          {error && (
            <div role="alert" className="error row">
              {error}
              <button onClick={refresh}>
                <RefreshCw />
                Retry
              </button>
            </div>
          )}
          {!ready ? (
            <p className="empty">Loading workspace…</p>
          ) : view === "case" && /^INC-[A-F0-9]{6}$/.test(arg) ? (
            <Workspace key={arg} id={arg} tab={tab} refresh={refresh} />
          ) : view === "New investigation" ? (
            <Intake />
          ) : (
            <>
              <div className="row title wrap">
                <div><h1>{view === "Overview" ? "Incident overview" : view}</h1>
                {view === "Overview" && (
                  <small className="freshness">
                    {error ? "Stale data" : "Updated " + updated} ·{" "}
                    {formatModelBadge(health, error)}
                  </small>
                )}</div>
                <div className="actions">
                  {view === "Overview" && (
                    <label className="field">
                      <CalendarDays />
                      <select
                        value={days}
                        aria-label="Time range"
                        onChange={(e) => period(+e.target.value)}
                      >
                        <option value={1}>Last 24 hours</option>
                        <option value={7}>Last 7 days</option>
                        <option value={30}>Last 30 days</option>
                        <option value={0}>All time</option>
                      </select>
                      <ChevronDown />
                    </label>
                  )}
                  <a href="#New investigation" className="primary btn">
                    <Plus />
                    New investigation
                  </a>
                </div>
              </div>
              {view === "Overview" ? (
                <div className="stack">
                  <div className="stats">
                    {stats.map(([name, value, Icon, filter]) => (
                      <a
                        href={"#Incidents/" + filter}
                        className={"panel metric " + filter}
                        key={name}
                      >
                        <div>
                          <span>{name}</span>
                          <strong>{value}</strong>
                        </div>
                        <span className="square">
                          <Icon />
                        </span>
                      </a>
                    ))}
                  </div>
                  <div className="overview">
                    <History items={scoped} compact />
                    <Classification items={complete} />
                  </div>
                  <ActivityList items={scoped} compact />
                </div>
              ) : view === "Activity log" ? (
                <ActivityList items={items} />
              ) : (
                <>
                  {arg && (
                    <a href="#Incidents" className="link mb-4">
                      {human(arg)} · Clear filter
                    </a>
                  )}
                  <History
                    key={route}
                    items={view === "Approvals" ? pending : filtered}
                  />
                </>
              )}
            </>
          )}
        </article>
      </main>
      {search && (
        <Modal title="Search incidents" close={() => find(false)}>
          <label className="field">
            <Search />
            <input
              autoFocus
              placeholder="Name, ID, component or domain"
              value={q}
              onChange={(e) => query(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter")
                  (
                    e.currentTarget
                      .closest("dialog")
                      ?.querySelector("a") as HTMLElement
                  )?.click();
              }}
            />
          </label>
          {items
            .filter((i) =>
              [i.name, i.id, i.component, i.domain]
                .join(" ")
                .toLowerCase()
                .includes(q.toLowerCase()),
            )
            .map((i) => (
              <a
                className="incident"
                onClick={() => find(false)}
                href={"#case/" + i.id}
                key={i.id}
              >
                <Category domain={i.domain} />
                <span>
                  {i.name}
                  <small>{i.id}</small>
                </span>
              </a>
            ))}
          {!items.some((i) =>
            [i.name, i.id, i.component, i.domain]
              .join(" ")
              .toLowerCase()
              .includes(q.toLowerCase()),
          ) && <p>No matching incident.</p>}
        </Modal>
      )}
    </div>
  );
}
