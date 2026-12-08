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
    monkeypatch.setattr(routes, "settings", replace(routes.settings, triage_database_url=None, triage_provider="none"))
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
    assert response.json() == {"status": "unavailable", "database_ready": False, "provider": "none", "provider_configured": False}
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
        def search(self, query):
            raise psycopg.OperationalError("secret-dsn-and-password")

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
        assert connection.execute("SELECT count(*) AS n FROM triage_migrations").fetchone()["n"] == 2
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
    assert body["reason_code"] == "provider_not_configured"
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

# ---------------------------------------------------------------- Phase 3 evidence retrieval

def test_real_search_supported_query_and_exact_passages(api, store):
    api.app.dependency_overrides[routes.get_store] = lambda: store
    response = api.post('/api/triage/search', json={
        'title': 'Cart scan timeout',
        'description': 'Screenshot upload returned a sample cart with a Gemini timeout warning.'})
    assert response.status_code == 200
    body = response.json()
    assert body['search_version'] == 'english-weighted-or-v1'
    assert 1 <= len(body['results']) <= 3
    assert 'CMX-SCAN-001' in [r['section_id'] for r in body['results']]
    for result in body['results']:
        canonical = api.get(result['url']).json()
        assert result['excerpt'] == canonical['excerpt']
        assert result['component'] == canonical['component']
        assert result['first_check'] == canonical['first_check']
    with store.connect() as connection:
        assert connection.execute('SELECT count(*) AS n FROM triage_tickets').fetchone()['n'] == 0


@pytest.mark.parametrize('query', ['', '   ', '! ? ---', 'the and or', 'volcanoes zeppelins astrophysics'])
def test_real_search_empty_or_unrelated_returns_no_evidence(store, query):
    assert store.search(query) == []


def test_real_search_ties_and_limit_are_stable(store):
    books = load_runbooks()
    for book in books:
        book.update(title='quartzsignal', symptom='quartzsignal', applies_when='quartzsignal',
                    excerpt='quartzsignal', first_check='quartzsignal')
    store.seed(books)
    expected = sorted(b['section_id'] for b in books)[:3]
    for _ in range(2):
        matches = store.search('quartzsignal')
        assert [m.section_id for m in matches] == expected
        assert len({m.score for m in matches}) == 1


def test_real_search_seed_updates_generated_index(store):
    assert store.search('quartzsignal') == []
    books = load_runbooks()
    books[0]['title'] = 'quartzsignal'
    store.seed(books)
    assert [r.section_id for r in store.search('quartzsignal')] == [books[0]['section_id']]


def test_real_search_sql_text_is_data(store):
    store.search("'; DROP TABLE triage_sections; --")
    assert store.readiness()
    assert store.runbook('CMX-SCAN-001') is not None


def test_real_upgrade_preserves_ticket_and_runbooks(store):
    saved = store.create(TriageRequest(title='Upgrade test', description='Synthetic'))
    # Restore this isolated schema to the exact pre-search shape, retaining records.
    with store.connect() as connection:
        connection.execute('ALTER TABLE triage_sections DROP COLUMN search_vector')
        connection.execute('ALTER TABLE triage_sections DROP COLUMN heading')
        connection.execute('DELETE FROM triage_migrations WHERE version=2')
    assert not store.readiness()
    store.migrate()
    store.migrate()
    assert store.result(saved.ticket_id) == saved
    assert store.runbook('CMX-SCAN-001') is not None
    assert 'CMX-SCAN-001' in [r.section_id for r in store.search('cart scan timeout')]


def test_search_database_error_is_sanitized(api):
    class Broken:
        def search(self, query):
            raise psycopg.OperationalError('secret connection')
    api.app.dependency_overrides[routes.get_store] = lambda: Broken()
    response = api.post('/api/triage/search', json={'title': 'scan', 'description': 'timeout'})
    assert response.status_code == 503
    assert 'secret' not in response.text

# ---------------------------------------------------------------- Phase 4 provider + persistence

def test_real_postgres_fake_recommendation_and_handoff(api, store):
    from triage.providers import FakeProvider
    api.app.dependency_overrides[routes.get_store] = lambda: store
    api.app.dependency_overrides[routes.model_provider] = FakeProvider
    response = api.post('/api/triage', json={
        'title': 'Cart scan timeout',
        'description': 'Synthetic screenshot upload returned a sample cart with a Gemini timeout warning.'})
    assert response.status_code == 201
    result = response.json()
    assert result['disposition'] == 'recommended'
    assert result['provider'] == 'fake'
    assert result['model'] == 'deterministic-scan-demo-v1'
    assert result['component'] == 'cart_scan'
    canonical = api.get(result['citations'][0]['url']).json()
    assert result['first_check'] == canonical['first_check']
    assert result['citations'][0]['excerpt'] == canonical['excerpt']
    assert api.get('/api/triage/tickets/' + result['ticket_id']).json() == result
    review = api.post('/api/triage', json={'title': 'Charged twice',
        'description': 'My bank statement has two card charges, but I have no simulated purchase IDs.'}).json()
    assert review['disposition'] == 'needs_review'
    assert review['first_check'] is None and review['component'] is None and review['citations'] == []
    assert review['provider'] == 'fake'
    with store.connect() as connection:
        metadata = connection.execute('SELECT provider, prompt_version FROM triage_results WHERE ticket_id=%s',
                                      (result['ticket_id'],)).fetchone()
    assert metadata == {'provider': 'fake', 'prompt_version': 'triage-grounded-v1'}


def test_real_postgres_legacy_response_compatibility(store):
    from psycopg.types.json import Jsonb
    saved = store.create(TriageRequest(title='Legacy', description='Synthetic saved result'))
    legacy = saved.model_dump(mode='json', exclude={'provider', 'model', 'prompt_version'})
    with store.connect() as connection:
        connection.execute('UPDATE triage_results SET response=%s WHERE ticket_id=%s',
                           (Jsonb(legacy), saved.ticket_id))
    loaded = store.result(saved.ticket_id)
    assert loaded.provider == 'none' and loaded.prompt_version == 'phase2-no-model'
