import asyncio, json, os, logging, secrets
from contextlib import asynccontextmanager
from collections import Counter
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from . import database as db
from .config import ROOT, DATA, MODEL, PROVIDER, LIMITS
from .schemas import Incident, Intake, Record, Package, Review, Event, Approval
from .bundle import parse, unpack, MAX_UPLOAD, signal_record, timestamp
from .safety import redact, clean
from .tools import now
from .orchestrator import investigate
from .report import report

BASE = "/api/incidents"
ONE = BASE + "/{incident_id}"
DEMOS = {p.name: p for p in sorted((DATA / "demo-incidents").glob("*")) if p.is_dir()}


def demo(key):
    if key not in DEMOS:
        raise HTTPException(404, "Demo not found")
    folder = DEMOS[key]
    return parse(
        {
            p.relative_to(folder).as_posix(): p.read_text(encoding="utf8")
            for p in folder.rglob("*")
            if p.is_file() and not p.is_symlink()
        }
    )


def create(intake, records, origin):
    id = "INC-" + secrets.token_hex(3).upper()
    incident = Incident(**intake.model_dump(), id=id, created_at=now(), origin=origin)
    db.save(incident, [signal_record(intake), *records])
    return detail(id)


def worker(id, run):
    trace = []

    def publish(e):
        trace.append(e.model_dump())
        db.progress(id, run, trace)

    try:
        row = db.get(id)
        recs = [Record.model_validate_json(json.dumps(r)) for r in row["records"]]
        p = investigate(Incident(**row["incident"]), recs, run, publish)
        with db.engine.begin() as c:
            db.write_package(c, p)
    except Exception as exc:
        logging.error("Run stopped: %s", type(exc).__name__)
        trace.append(
            Event(
                sequence=len(trace) + 1,
                timestamp=now(),
                stage="error",
                event="Investigation interrupted. Retry from intake.",
            ).model_dump()
        )
        db.progress(id, run, trace, True)


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    if (
        os.getenv("SEED_DEMOS", "true").lower() == "true"
        and PROVIDER == "mock"
        and not db.listing()
    ):
        for key in DEMOS:
            item = create(*demo(key), "demo/" + key)
            worker(item["id"], db.start(db.get(item["id"])))
    yield


app = FastAPI(title="Relay Incident Intelligence", version="1.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Invalid or missing fields. Check signal, reviewer and length limits."
        },
        422,
    )


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "provider": PROVIDER,
        "model": MODEL,
        "limits": LIMITS,
        "read_only": True,
    }


@app.get("/api/demos")
def demos():
    return [{"id": key, **demo(key)[0].model_dump()} for key in DEMOS]


@app.post("/api/demos/{key}", status_code=201)
def select_demo(key: str):
    return create(*demo(key), "demo/" + key)


@app.post(BASE + "/signal", status_code=201)
def signal(data: Intake):
    if data.timestamp and not timestamp(data.timestamp):
        raise HTTPException(422, "Use an ISO timestamp")
    return create(
        Intake(**{**clean(data.model_dump()), "timestamp": timestamp(data.timestamp)}),
        [],
        "signal",
    )


@app.post(
    BASE + "/upload",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/zip": {"schema": {"type": "string", "format": "binary"}},
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                },
            },
        }
    },
)
async def upload(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_UPLOAD + 65536:
            raise HTTPException(413, "Maximum ZIP size 8 MiB")
        body.extend(chunk)
    try:
        if request.headers.get("content-type", "").startswith("multipart/form-data"):

            async def receive():
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            async with Request(request.scope, receive).form(
                max_files=1, max_fields=1
            ) as form:
                file = form.get("file")
                if not isinstance(file, UploadFile):
                    raise ValueError()
                raw = await file.read()
        else:
            raw = bytes(body)
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "Maximum ZIP size 8 MiB")
        intake, records = await asyncio.to_thread(lambda: parse(unpack(raw)))
    except HTTPException:
        raise
    except Exception as exc:
        msg = (
            str(exc)
            if type(exc) == ValueError and len(str(exc)) < 100 and bool(str(exc))
            else "Invalid archive, source format or manifest"
        )
        raise HTTPException(422, redact(msg)) from None
    return create(intake, records, "upload")


@app.get(BASE)
def incidents():
    return db.listing()


def find(id):
    row = db.get(id)
    if not row:
        raise HTTPException(404, "Incident not found")
    return row


@app.get(ONE)
def detail(incident_id: str):
    row = find(incident_id)
    counts = Counter((r["path"], r["kind"]) for r in row["records"])
    return {
        **row["incident"],
        "run": row["run"],
        "state": row["state"],
        **row["summary"],
        "sources": [
            {"path": p, "kind": k, "records": n} for (p, k), n in counts.items()
        ],
        "flagged": sum(r["flagged"] for r in row["records"]),
    }


@app.post(ONE + "/investigate", status_code=202)
def begin(incident_id: str, background_tasks: BackgroundTasks):
    with db.lock:
        row = find(incident_id)
        if row["state"] not in {"ready", "interrupted"}:
            raise HTTPException(409, "Already started. Use the review gate.")
        run = db.start(row)
    background_tasks.add_task(worker, incident_id, run)
    return {"run": run, "state": "running"}


def get_run(id, run=None):
    if run is None:
        run = find(id)["run"]
    result = db.lookup(id, run)
    if not result:
        raise HTTPException(404, "Run not found")
    return result


@app.get(ONE + "/stream")
async def stream(incident_id: str, run: int | None = None):
    number = get_run(incident_id, run)["run"]

    async def events():
        sent = 0
        while True:
            row = await asyncio.to_thread(db.lookup, incident_id, number)
            for e in row["trace"][sent:]:
                yield "data: " + json.dumps(e) + "\n\n"
                sent += 1
            if row["state"] != "running":
                yield (
                    "event: done\ndata: " + json.dumps({"state": row["state"]}) + "\n\n"
                )
                return
            await asyncio.sleep(0.1)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def load(id, run):
    data = get_run(id, run)["package"]
    if not data:
        raise HTTPException(409, "No completed package for this run")
    return Package.model_validate_json(json.dumps(data))


@app.get(ONE + "/package", response_model=Package)
def package(incident_id: str, run: int | None = None):
    return load(incident_id, run)


@app.get(ONE + "/report")
def markdown(incident_id: str, run: int | None = None):
    return Response(
        report(load(incident_id, run)),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{incident_id}.md"'},
    )


@app.get(ONE + "/trace")
def trace(incident_id: str, run: int | None = None):
    r = get_run(incident_id, run)
    return {
        "incident_id": incident_id,
        "run": r["run"],
        "trace": r["trace"],
        "usage": (r["package"] or {}).get("usage"),
    }


@app.get(ONE + "/usage")
def usage(incident_id: str, run: int | None = None):
    return load(incident_id, run).usage


@app.get(ONE + "/evidence")
def evidence(incident_id: str, run: int | None = None):
    return load(incident_id, run).investigation.evidence


def decide(id, data, state, tasks=None):
    with db.lock:
        row = find(id)
        if row["state"] != "pending_approval" or data.run != row["run"]:
            raise HTTPException(409, "Review is stale or already recorded")
        p = load(id, row["run"])
        p.approval = Approval(
            status=state,
            decision=state,
            reviewer=redact(data.reviewer),
            comments=redact(data.comments) if data.comments else None,
            decided_at=now(),
        )
        p.audit.trace.append(
            Event(
                sequence=len(p.audit.trace) + 1,
                stage="approval",
                timestamp=now(),
                event=f"Reviewer decision · {state} · no changes applied",
            )
        )
        run = row["run"]
        if tasks is not None:
            run = db.start(row, p)
            tasks.add_task(worker, id, run)
        else:
            with db.engine.begin() as c:
                db.write_package(c, p)
        return {"approval": p.approval, "run": run}


@app.post(ONE + "/approve")
def approve(incident_id: str, data: Review):
    return decide(incident_id, data, "approved")


@app.post(ONE + "/reject")
def reject(incident_id: str, data: Review):
    return decide(incident_id, data, "rejected")


@app.post(ONE + "/request-investigation", status_code=202)
def more(incident_id: str, data: Review, background_tasks: BackgroundTasks):
    return decide(incident_id, data, "further_investigation", background_tasks)


web = ROOT / "apps/web/out"
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
