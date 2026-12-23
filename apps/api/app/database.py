import sqlite3
from threading import RLock

from sqlalchemy import (
    JSON,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    event,
    select,
    update,
)
from sqlalchemy.engine import Engine

from .config import STORE

STORE.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    "sqlite:///" + (STORE / "relay.db").as_posix(),
    connect_args={"check_same_thread": False, "timeout": 15},
)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, connection_record):
    """Enable busy timeout and WAL journaling for concurrent SQLite readers/writers."""
    if not isinstance(dbapi_connection, sqlite3.Connection):
        return
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA busy_timeout=15000;")
        # WAL persists on file-backed DBs and safely no-ops to 'memory' for :memory: DBs.
        cursor.execute("PRAGMA journal_mode=WAL;")
    except sqlite3.OperationalError:
        pass
    finally:
        cursor.close()
meta = MetaData()
cases = Table(
    "incidents",
    meta,
    Column("id", String, primary_key=True),
    Column("incident", JSON),
    Column("records", JSON),
    Column("summary", JSON),
    Column("run", Integer),
    Column("state", String),
)
runs = Table(
    "runs",
    meta,
    Column("id", String, primary_key=True),
    Column("run", Integer, primary_key=True),
    Column("trace", JSON),
    Column("package", JSON),
    Column("state", String),
)
lock = RLock()


def initialize():
    meta.create_all(engine)
    with engine.begin() as c:
        for table in (cases, runs):
            c.execute(
                update(table)
                .where(table.c.state == "running")
                .values(state="interrupted")
            )


def save(incident, records):
    with engine.begin() as c:
        c.execute(
            cases.insert().values(
                id=incident.id,
                incident=incident.model_dump(),
                records=[r.model_dump() for r in records],
                summary={},
                run=0,
                state="ready",
            )
        )


def listing():
    with engine.connect() as c:
        rows = c.execute(
            select(cases.c.incident, cases.c.run, cases.c.state, cases.c.summary)
        ).all()
        return sorted(
            [{**i, "run": r, "state": s, **extra} for i, r, s, extra in rows],
            key=lambda x: x["created_at"],
            reverse=True,
        )


def get(id):
    with engine.connect() as c:
        return c.execute(select(cases).where(cases.c.id == id)).mappings().first()


def where(id, run):
    return (runs.c.id == id) & (runs.c.run == run)


def lookup(id, run):
    with engine.connect() as c:
        return c.execute(select(runs).where(where(id, run))).mappings().first()


def write_package(c, p):
    id = p.incident.id
    state = p.approval.status
    summary = {
        "severity": p.detection.severity,
        "classification": p.detection.incident_status,
        "domain": p.detection.failure_domain,
        "confidence": p.diagnosis.confidence,
        "first": p.detection.first_affected_component,
        "last_event": p.audit.trace[-1].event,
        "updated": p.audit.trace[-1].timestamp,
        "duration_ms": p.usage.duration_ms,
        "tool_calls": p.usage.tool_calls,
        "evidence_count": len(p.investigation.evidence),
    }
    c.execute(
        update(runs)
        .where(where(id, p.audit.run))
        .values(
            package=p.model_dump(), trace=p.audit.model_dump()["trace"], state=state
        )
    )
    c.execute(
        update(cases).where(cases.c.id == id).values(summary=summary, state=state)
    )


def start(row, previous=None):
    id = row["id"]
    run = row["run"] + 1
    with engine.begin() as c:
        if previous:
            write_package(c, previous)
        c.execute(
            update(cases)
            .where(cases.c.id == id)
            .values(run=run, state="running", summary={})
        )
        c.execute(runs.insert().values(id=id, run=run, state="running", trace=[]))
    return run


def progress(id, run, trace, error=False):
    with engine.begin() as c:
        fields = {"trace": trace}
        if error:
            fields["state"] = "interrupted"
            c.execute(update(cases).where(cases.c.id == id).values(state="interrupted"))
        c.execute(update(runs).where(where(id, run)).values(**fields))
