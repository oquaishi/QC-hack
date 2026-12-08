"""Phase 2 contract and real PostgreSQL tests; no model calls."""

from dataclasses import replace
import os
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest

from errors import install_error_handlers
from routers import triage as routes
from schemas import TriageRequest
from triage.cli import load_runbooks
from triage.store import Store


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(routes.router)
    monkeypatch.setattr(routes, "settings", replace(routes.settings, triage_database_url=None))
    return TestClient(app)


@pytest.fixture
def store():
    url = os.getenv("TRIAGE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TRIAGE_TEST_DATABASE_URL to a disposable PostgreSQL database")
    schema = f"triage_test_{uuid4().hex}"
    with psycopg.connect(url) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    scoped_url = make_conninfo(url, options=f"-c search_path={schema}")
    value = Store(scoped_url)
    try:
        value.migrate()
        value.seed(load_runbooks())
        yield value
    finally:
        with psycopg.connect(url) as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_disabled_routes_and_original_sqlite_health():
    from main import app
    with TestClient(app) as client:
        assert client.get("/api/triage/health").status_code == 404
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["db_mode"] == "sqlite"


def test_unconfigured_health(api):
    response = api.get("/api/triage/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database_ready": False, "provider": "none"}
    assert api.post("/api/triage", json={"title": "Test", "description": "Synthetic"}).status_code == 503


@pytest.mark.parametrize("payload", [
    {"title": "   ", "description": "x"},
    {"title": "x", "description": "\n\t"},
    {"title": "x" * 201, "description": "x"},
    {"title": "x", "description": "x" * 8001},
    {"title": "x", "description": "x", "component": "rewards"},
    {"title": 123, "description": "x"},
])
def test_invalid_input_never_calls_store(api, payload):
    class Never:
        def create(self, incident):
            pytest.fail("Invalid input reached storage")
    api.app.dependency_overrides[routes.get_store] = lambda: Never()
    assert api.post("/api/triage", json=payload).status_code == 422


def test_sanitized_database_failure(api):
    class Broken:
        def create(self, incident):
            raise psycopg.OperationalError("secret-dsn-and-password")
    api.app.dependency_overrides[routes.get_store] = lambda: Broken()
    response = api.post("/api/triage", json={"title": "x", "description": "x"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "triage_unavailable"
    assert "secret" not in response.text
    assert "ticket_id" not in response.text


def test_real_postgres_seed_repeatability_and_lookup(store):
    store.migrate()
    store.seed(load_runbooks())
    assert store.readiness()
    with store.connect() as connection:
        for table in ("triage_documents", "triage_sections"):
            assert connection.execute(sql.SQL("SELECT count(*) AS n FROM {}").format(
                sql.Identifier(table))).fetchone()["n"] == 6
        assert connection.execute("SELECT count(*) AS n FROM triage_migrations").fetchone()["n"] == 1
    actual = store.runbook("CMX-SCAN-001")
    expected = next(b for b in load_runbooks() if b["section_id"] == "CMX-SCAN-001")
    assert actual.excerpt == expected["excerpt"]
    assert actual.first_check == expected["first_check"]
    assert store.runbook("' OR 1=1 --") is None


def test_real_postgres_ticket_survives_new_connection(api, store, monkeypatch):
    api.app.dependency_overrides[routes.get_store] = lambda: store
    monkeypatch.setattr(routes, "settings", replace(routes.settings, triage_database_url=store.url))
    assert api.get("/api/triage/health").status_code == 200
    response = api.post("/api/triage", json={"title": "  Scan timeout  ", "description": "Synthetic sample response"})
    assert response.status_code == 201
    body = response.json()
    assert body["disposition"] == "needs_review"
    assert body["component"] is None and body["first_check"] is None and body["citations"] == []
    assert body["reason_code"] == "model_integration_pending"
    restarted_store = Store(store.url)
    assert restarted_store.result(body["ticket_id"]).model_dump(mode="json") == body
    with store.connect() as connection:
        row = connection.execute("""SELECT t.title, r.provider FROM triage_tickets t
            JOIN triage_results r USING(ticket_id) WHERE ticket_id=%s""", (body["ticket_id"],)).fetchone()
        assert row == {"title": "Scan timeout", "provider": "none"}
        assert connection.execute("SELECT count(*) AS n FROM triage_tickets").fetchone()["n"] == 1
    assert api.get(f"/api/triage/tickets/{body['ticket_id']}").json() == body
    assert api.get(f"/api/triage/tickets/{uuid4()}").status_code == 404
    assert api.get("/api/triage/runbooks/CMX-SCAN-001").status_code == 200
    assert api.get("/api/triage/runbooks/unknown").status_code == 404


def test_real_postgres_result_failure_rolls_back_ticket(api, store, monkeypatch):
    def fail(connection, result):
        # An actual SQL constraint violation after the ticket INSERT.
        connection.execute("""INSERT INTO triage_results
            (ticket_id,disposition,response,provider,prompt_version)
            VALUES (%s,'invalid','{}','none','test')""", (result.ticket_id,))
    monkeypatch.setattr(store, "_insert_result", fail)
    api.app.dependency_overrides[routes.get_store] = lambda: store
    response = api.post("/api/triage", json={"title": "Rollback", "description": "Synthetic"})
    assert response.status_code == 503
    with store.connect() as connection:
        assert connection.execute("SELECT count(*) AS n FROM triage_tickets").fetchone()["n"] == 0
        assert connection.execute("SELECT count(*) AS n FROM triage_results").fetchone()["n"] == 0
