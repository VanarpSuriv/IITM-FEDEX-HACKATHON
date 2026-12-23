import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from apps.api.app import airflow, main
from apps.api.app import database as db
from apps.api.app.safety import redact
from apps.api.app.tools import Bundle, Query, Registry


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite:///" + (tmp_path / "airflow-test.db").as_posix(),
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setenv("SEED_DEMOS", "false")
    with TestClient(main.app) as c:
        yield c
    engine.dispose()


REAL_HTTPX_CLIENT = httpx.Client


def _mock_client(monkeypatch, handle):
    monkeypatch.setattr(
        airflow.httpx,
        "Client",
        lambda **kw: REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handle), **kw),
    )


def test_snapshot_get_only_and_redacted(monkeypatch):
    calls = []

    def handle(request):
        calls.append(request)
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer test-key"
        if request.url.path.endswith("/dagRuns"):
            return httpx.Response(
                200,
                json={
                    "dag_runs": [
                        {
                            "state": "failed",
                            "start_date": "2026-01-01T00:00:00Z",
                            "password": "secret-value",
                        }
                    ]
                },
            )
        if request.url.path.endswith("/tasks"):
            return httpx.Response(200, json={"tasks": []})
        return httpx.Response(200, json={"dag_id": "example", "description": "safe"})

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    monkeypatch.setenv("AIRFLOW_TOKEN", "test-key")
    _mock_client(monkeypatch, handle)
    records = airflow.snapshot("example")
    # metadata + tasks + dagRuns
    assert len(calls) == 3 and "secret-value" not in str(records)
    result = Registry(Bundle(records), 1).invoke("get_pipeline_runs", Query())
    assert result.evidence[0].path == "airflow/dags/example/dagRuns"
    assert result.evidence[0].retrieved_at


@pytest.mark.parametrize(
    "url",
    [
        "http://evil.example",
        "http://user:pass@localhost",
        "file:///etc",
        "http://localhost?x=1",
        "http://localhost#frag",
        "http://169.254.169.254",
        "https://169.254.169.254",
        "http://metadata.google.internal",
        "https://metadata.google.internal",
        "http://[::ffff:169.254.169.254]:8080",
        "http://0.0.0.0:8080",
        "http://2130706433:8080",
    ],
)
def test_config_rejects_unsafe_url_and_ssrf(monkeypatch, url):
    monkeypatch.setenv("AIRFLOW_BASE_URL", url)
    with pytest.raises(airflow.AirflowError):
        airflow.settings()


def test_ipv6_loopback_and_https_remote_allowed(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://[::1]:8080")
    assert airflow.settings() == "http://[::1]:8080"
    monkeypatch.setenv("AIRFLOW_BASE_URL", "https://airflow.example.org")
    assert airflow.settings() == "https://airflow.example.org"


def test_identifier_and_errors(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    with pytest.raises(airflow.AirflowError) as exc:
        airflow.snapshot("../admin")
    assert exc.value.status_code == 422
    _mock_client(monkeypatch, lambda request: httpx.Response(403))
    with pytest.raises(airflow.AirflowError, match="permission denied"):
        airflow.read("health")


def test_failed_task_log_accepts_plain_text_and_unwraps_json(monkeypatch):
    calls = []

    def handle(request):
        calls.append(request)
        path = request.url.path
        if path.endswith("/logs/1"):
            assert request.headers["accept"] == "text/plain"
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"content": "ERROR password=secret-value\nTRACE echoed-tok-12345"},
            )
        if path.endswith("/taskInstances"):
            return httpx.Response(
                200,
                json={
                    "task_instances": [
                        {"task_id": "extract", "state": "failed", "try_number": 1}
                    ]
                },
            )
        if path.endswith("/tasks"):
            return httpx.Response(200, json={"tasks": []})
        if path.endswith("/dagRuns"):
            return httpx.Response(
                200,
                json={
                    "dag_runs": [
                        {"dag_run_id": "scheduled__2026-01-01", "state": "failed"}
                    ]
                },
            )
        return httpx.Response(200, json={"dag_id": "example"})

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    monkeypatch.setenv("AIRFLOW_TOKEN", "echoed-tok-12345")
    _mock_client(monkeypatch, handle)
    records = airflow.snapshot("example")
    assert len(calls) == 5 and all(req.method == "GET" for req in calls)
    logs = [row for row in records if row.kind == "logs"]
    assert len(logs) == 2
    assert "secret-value" not in str(records)
    assert "echoed-tok-12345" not in str(records)


def test_path_segments_cannot_escape(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    with pytest.raises(airflow.AirflowError) as exc:
        airflow.snapshot("..")
    assert exc.value.status_code == 422


def test_health_healthy_and_degraded(monkeypatch, client):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(
        monkeypatch,
        lambda req: httpx.Response(
            200,
            json={
                "metadatabase": {"status": "healthy"},
                "scheduler": {"status": "healthy"},
            },
        ),
    )
    ok = client.get("/api/connectors/airflow/health")
    assert ok.status_code == 200 and ok.json()["status"] == "ok"
    assert ok.json()["metadatabase"] == "healthy" and ok.json()["scheduler"] == "healthy"

    _mock_client(
        monkeypatch,
        lambda req: httpx.Response(
            200,
            json={
                "metadatabase": {"status": "healthy"},
                "scheduler": {"status": "unhealthy"},
            },
        ),
    )
    bad = client.get("/api/connectors/airflow/health")
    assert bad.status_code == 200 and bad.json()["status"] == "degraded"
    assert bad.json()["scheduler"] == "unhealthy"


def test_health_404_mentions_airflow_v3(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, lambda req: httpx.Response(404))
    with pytest.raises(airflow.AirflowError, match="/api/v2") as exc:
        airflow.health()
    assert exc.value.status_code == 503


def test_redirect_rejected(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(
        monkeypatch,
        lambda req: httpx.Response(302, headers={"Location": "http://169.254.169.254"}),
    )
    with pytest.raises(airflow.AirflowError, match="redirect rejected"):
        airflow.read("health")


def test_dns_rebinding_to_metadata_blocked(monkeypatch):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "https://rebind.example.test")
    monkeypatch.setattr(
        airflow.socket,
        "getaddrinfo",
        lambda *a, **kw: [(2, 1, 6, "", ("169.254.169.254", 443))],
    )
    with pytest.raises(airflow.AirflowError, match="blocked address"):
        airflow.read("health")


def test_pagination_params_and_order_fallback(monkeypatch, client):
    seen = []

    def handle(request):
        seen.append((request.url.path, dict(request.url.params)))
        if request.url.path.endswith("/dags"):
            return httpx.Response(200, json={"dags": [{"dag_id": "dag_a"}]})
        if request.url.path.endswith("/dagRuns"):
            if request.url.params.get("order_by") == "-start_date":
                return httpx.Response(400)
            return httpx.Response(
                200, json={"dag_runs": [{"dag_run_id": "r1", "state": "failed"}]}
            )
        return httpx.Response(404)

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, handle)
    d = client.get("/api/connectors/airflow/dags?limit=15&offset=30")
    assert d.status_code == 200 and d.json() == [{"dag_id": "dag_a"}]
    r = client.get("/api/connectors/airflow/dags/dag_a/runs?limit=5&offset=10")
    assert r.status_code == 200 and r.json()[0]["dag_run_id"] == "r1"
    assert ("/api/v1/dags", {"limit": "15", "offset": "30"}) in seen
    assert (
        "/api/v1/dags/dag_a/dagRuns",
        {"limit": "5", "offset": "10", "order_by": "-execution_date"},
    ) in seen


def test_direct_run_id_outside_top_20(monkeypatch):
    calls = []

    def handle(request):
        calls.append(request.url.path)
        if request.url.path.endswith("/dagRuns/manual__old_run_2025"):
            return httpx.Response(
                200,
                json={
                    "dag_run_id": "manual__old_run_2025",
                    "state": "failed",
                    "start_date": "2025-05-01T00:00:00Z",
                },
            )
        if request.url.path.endswith("/taskInstances"):
            return httpx.Response(200, json={"task_instances": []})
        if request.url.path.endswith("/tasks"):
            return httpx.Response(200, json={"tasks": []})
        if request.url.path.endswith("/dags/example"):
            return httpx.Response(200, json={"dag_id": "example"})
        raise AssertionError(f"Unexpected path: {request.url.path}")

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, handle)
    records = airflow.snapshot("example", run_id="manual__old_run_2025")
    assert "/api/v1/dags/example/dagRuns/manual__old_run_2025" in calls
    assert any(
        r.kind == "runs" and "manual__old_run_2025" in r.content for r in records
    )


def test_oversized_record_is_truncated_not_aborted(monkeypatch):
    def handle(request):
        if request.url.path.endswith("/tasks"):
            return httpx.Response(200, json={"tasks": []})
        if request.url.path.endswith("/dagRuns"):
            return httpx.Response(200, json={"dag_runs": []})
        # Use spaced prose so redaction does not collapse the payload before truncation.
        return httpx.Response(
            200, json={"dag_id": "example", "description": "entry " * 4000}
        )

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, handle)
    records = airflow.snapshot("example")
    meta = next(r for r in records if r.kind == "metadata")
    assert len(meta.content) <= airflow.MAX_RECORD_CHARS
    parsed = json.loads(meta.content)
    assert parsed["truncated"] is True and "[TRUNCATED]" in parsed["preview"]


def test_task_dependency_extraction_and_403_gap_note(monkeypatch):
    def handle_ok(request):
        if request.url.path.endswith("/tasks"):
            return httpx.Response(
                200,
                json={
                    "tasks": [
                        {
                            "task_id": "extract",
                            "operator_name": "PythonOperator",
                            "upstream_task_ids": [],
                            "downstream_task_ids": ["transform"],
                        },
                        {
                            "task_id": "transform",
                            "operator_name": "SQLOperator",
                            "upstream_task_ids": ["extract"],
                            "downstream_task_ids": ["load"],
                        },
                    ]
                },
            )
        if request.url.path.endswith("/dagRuns"):
            return httpx.Response(200, json={"dag_runs": []})
        return httpx.Response(200, json={"dag_id": "etl_dag"})

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, handle_ok)
    records = airflow.snapshot("etl_dag")
    deps = [r for r in records if r.kind == "dependencies"]
    assert len(deps) == 2
    assert deps[0].downstream == ("transform",)
    assert deps[1].upstream == ("extract",) and deps[1].downstream == ("load",)

    def handle_403(request):
        if request.url.path.endswith("/tasks"):
            return httpx.Response(403)
        if request.url.path.endswith("/dagRuns"):
            return httpx.Response(200, json={"dag_runs": []})
        return httpx.Response(200, json={"dag_id": "etl_dag"})

    _mock_client(monkeypatch, handle_403)
    records_gap = airflow.snapshot("etl_dag")
    assert not any(r.kind == "dependencies" for r in records_gap)
    assert any(
        r.kind == "metadata" and "unavailable" in r.content.lower() for r in records_gap
    )


def test_long_dag_id_uncorrupted_and_status_codes(monkeypatch, client):
    dag_id = "very_long_airflow_etl_pipeline_ingestion_dag_v2"
    assert redact(dag_id) == dag_id

    def handle(request):
        if request.url.path.endswith("/dagRuns/nonexistent"):
            return httpx.Response(404)
        if request.url.path.endswith("/tasks"):
            return httpx.Response(200, json={"tasks": []})
        if request.url.path.endswith("/dagRuns"):
            return httpx.Response(200, json={"dag_runs": []})
        if request.url.path.endswith(f"/dags/{dag_id}"):
            return httpx.Response(200, json={"dag_id": dag_id})
        return httpx.Response(404)

    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    _mock_client(monkeypatch, handle)

    # 201 happy path with uncorrupted matching intake.component and record.component
    created = client.post(
        "/api/connectors/airflow/incidents",
        json={"dag_id": dag_id, "signal": f"Delay on {dag_id}"},
    )
    assert created.status_code == 201
    inc = created.json()
    assert inc["component"] == dag_id
    assert dag_id in inc["signal"]
    saved = db.get(inc["id"])
    assert all(r["component"] == dag_id for r in saved["records"])

    # 422 invalid DAG identifier
    assert (
        client.post(
            "/api/connectors/airflow/incidents",
            json={"dag_id": "../admin", "signal": "bad"},
        ).status_code
        == 422
    )
    assert client.get("/api/connectors/airflow/dags/bad$dag/runs").status_code == 422

    # 404 missing run
    assert (
        client.post(
            "/api/connectors/airflow/incidents",
            json={"dag_id": dag_id, "run_id": "nonexistent", "signal": "missing run"},
        ).status_code
        == 404
    )

    # 503 unreachable upstream
    monkeypatch.setenv("AIRFLOW_BASE_URL", "")
    assert (
        client.post(
            "/api/connectors/airflow/incidents",
            json={"dag_id": dag_id, "signal": "offline"},
        ).status_code
        == 503
    )


def test_health_exposes_additive_fields_and_no_write_methods(monkeypatch, client):
    monkeypatch.setenv("AIRFLOW_BASE_URL", "http://localhost:8080")
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["read_only"] is True
    assert body["airflow_configured"] is True
    assert body["agent_mode"] in {"deterministic", "model_multi_round"}
    # Confirm no mutating Airflow verbs or remediation endpoints exist.
    paths = main.app.openapi()["paths"]
    assert not any(
        any(k in path for k in ("trigger", "clear", "delete", "execute", "apply"))
        for path in paths
    )
    assert "post" not in paths["/api/connectors/airflow/health"]
    assert "post" not in paths["/api/connectors/airflow/dags"]
