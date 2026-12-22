from datetime import datetime, timezone
from typing import Protocol
from types import MappingProxyType
from .schemas import Record, Evidence, Query, Result


def now():
    return datetime.now(timezone.utc).isoformat()


TOOLS = MappingProxyType(
    {
        "search_logs": "logs",
        "get_metric_series": "metrics",
        "get_pipeline_runs": "runs",
        "inspect_configuration": "configuration",
        "get_recent_changes": "changes",
        "inspect_git_history": "git",
        "inspect_schema": "schema",
        "trace_dependencies": "dependencies",
        "search_past_incidents": "history",
        "inspect_source_data": "samples",
        "get_component_metadata": "metadata",
        "read_signal": "signal",
    }
)


class Reader(Protocol):
    def available(self) -> set[str]: ...
    def read(self, kind: str, q: Query) -> list[Record]: ...


class Bundle:
    def __init__(self, records):
        self._records = tuple(records)

    def available(self):
        return {r.kind for r in self._records}

    def read(self, kind, q):
        def match(r):
            if r.kind != kind:
                return False
            if (
                q.component
                and q.component not in [r.component, *r.upstream, *r.downstream]
                and q.component.lower() not in r.content.lower()
            ):
                return False
            if q.start and (not r.timestamp or r.timestamp < q.start):
                return False
            if q.end and (not r.timestamp or r.timestamp > q.end):
                return False
            return not q.keywords or any(
                k.lower() in r.content.lower() for k in q.keywords
            )

        rows = [r for r in self._records if match(r)]
        if len(rows) > q.limit:
            if q.near:
                anchor = datetime.fromisoformat(q.near)
                rows.sort(
                    key=lambda r: (
                        abs(
                            (
                                datetime.fromisoformat(r.timestamp) - anchor
                            ).total_seconds()
                        )
                        if r.timestamp
                        else float("inf")
                    )
                )
            elif kind in {"logs", "metrics", "changes", "runs", "git"}:
                rows.sort(key=lambda r: (r.timestamp or "", r.record), reverse=True)
        return rows


class Registry:
    def __init__(self, connector: Reader, run: int):
        self.connector = connector
        self.run = run
        self.store = {}
        self.invocations = []

    def invoke(self, tool: str, q: Query) -> Result:
        self.invocations.append((tool, q))
        if tool not in TOOLS:
            return Result(evidence=[], error="Unregistered operation")
        try:
            rows = self.connector.read(TOOLS[tool], q)
            out = []
            for r in rows[: q.limit]:
                if r.kind != TOOLS[tool]:
                    raise ValueError("Wrong source")
                key = (r.path, r.record)
                if key not in self.store:
                    self.store[key] = Evidence(
                        **r.model_dump(),
                        id=f"EV-{self.run}-{len(self.store) + 1:03}",
                        tool=tool,
                        content_ref=f"{r.path}#{r.record}",
                        retrieved_at=now(),
                    )
                out.append(self.store[key])
            return Result(evidence=out, truncated=len(rows) > q.limit)
        except Exception as exc:
            return Result(evidence=[], error=f"Read failed ({type(exc).__name__})")
