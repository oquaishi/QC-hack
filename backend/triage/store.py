"""Short PostgreSQL transactions; no SQLite fallback and no implicit migrations."""

from pathlib import Path
import re
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from schemas import TriageEvidence, TriageRequest, TriageResponse, TriageRunbook

SCHEMA_VERSION = 2
SEARCH_VERSION = "english-weighted-or-v1"


class Store:
    def __init__(self, url: str):
        self.url = url

    def connect(self):
        connection = psycopg.connect(self.url, connect_timeout=3, row_factory=dict_row)
        try:
            # SET applies to this transaction, including subsequent application SQL.
            connection.execute("SET LOCAL statement_timeout = '5s'")
            connection.execute("SET LOCAL lock_timeout = '3s'")
        except psycopg.Error:
            connection.close()
            raise
        return connection

    def migrate(self):
        with self.connect() as connection:
            connection.execute("SELECT pg_advisory_xact_lock(82491640)")
            connection.execute("""CREATE TABLE IF NOT EXISTS triage_migrations (
                version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())""")
            for version, filename in [(1, "001_initial.sql"), (2, "002_search.sql")]:
                if not connection.execute("SELECT 1 FROM triage_migrations WHERE version=%s", (version,)).fetchone():
                    connection.execute(Path(__file__).with_name(filename).read_text())
                    connection.execute("INSERT INTO triage_migrations(version) VALUES (%s)", (version,))

    def seed(self, books: list[dict]):
        with self.connect() as connection:
            for book in books:
                connection.execute("""INSERT INTO triage_documents VALUES (%s,%s,%s)
                    ON CONFLICT(document_id) DO UPDATE
                    SET title=excluded.title, source_revision=excluded.source_revision""",
                    (book["document_id"], book["title"], book["source_revision"]))
                connection.execute("""INSERT INTO triage_sections
                    (section_id,document_id,component,symptom,applies_when,excerpt,check_id,
                     first_check,review_boundary,sources,heading) VALUES
                    (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(section_id) DO UPDATE SET
                    document_id=excluded.document_id, component=excluded.component,
                    symptom=excluded.symptom, applies_when=excluded.applies_when,
                    excerpt=excluded.excerpt, check_id=excluded.check_id,
                    first_check=excluded.first_check, review_boundary=excluded.review_boundary,
                    sources=excluded.sources, heading=excluded.heading""", (
                        book["section_id"], book["document_id"], book["component"],
                        book["symptom"], book["applies_when"], book["excerpt"],
                        book["check_id"], book["first_check"], book["review_boundary"],
                        Jsonb(book["sources"]), book["title"]))

    def readiness(self) -> bool:
        with self.connect() as connection:
            version = connection.execute("SELECT version FROM triage_migrations WHERE version=%s", (SCHEMA_VERSION,)).fetchone()
            count = connection.execute("SELECT count(*) AS n FROM triage_sections").fetchone()["n"]
            # Check the persistence tables as well, even before the first ticket exists.
            connection.execute("SELECT ticket_id FROM triage_tickets LIMIT 0")
            connection.execute("SELECT ticket_id FROM triage_results LIMIT 0")
            return version is not None and count > 0

    def runbook(self, section_id: str) -> TriageRunbook | None:
        with self.connect() as connection:
            row = connection.execute("""SELECT section_id, component, excerpt, check_id,
                first_check, symptom, applies_when, review_boundary
                FROM triage_sections WHERE section_id=%s""", (section_id,)).fetchone()
        return TriageRunbook(**row) if row else None

    def search(self, query: str) -> list[TriageEvidence]:
        if len(query) > 8201:
            raise ValueError("Search input exceeds 8201 characters")
        # Quote individual words so user text never becomes search operators.
        # OR avoids requiring every word of a long incident to occur in a guide.
        words = list(dict.fromkeys(re.findall(r"\w+", query.casefold())))
        if not words:
            return []
        expression = " OR ".join(f'"{word}"' for word in words)
        with self.connect() as connection:
            rows = connection.execute("""WITH q AS (
                SELECT websearch_to_tsquery('english', %s) AS query
            ) SELECT section_id, component, excerpt, check_id, first_check,
                symptom, applies_when, review_boundary,
                ts_rank(search_vector, q.query, 32) AS score
            FROM triage_sections CROSS JOIN q
            WHERE search_vector @@ q.query
            ORDER BY score DESC, section_id ASC LIMIT 3""", (expression,)).fetchall()
        return [TriageEvidence(**row, url=f"/api/triage/runbooks/{row['section_id']}") for row in rows]

    def create(self, incident: TriageRequest, result: TriageResponse | None = None) -> TriageResponse:
        result = result or TriageResponse(
            ticket_id=uuid4(), disposition="needs_review", component=None, first_check=None,
            citations=[], reason="Model integration pending; a human must review this incident.",
            reason_code="model_integration_pending")
        with self.connect() as connection:
            connection.execute("INSERT INTO triage_tickets(ticket_id,title,description) VALUES (%s,%s,%s)",
                               (result.ticket_id, incident.title, incident.description))
            self._insert_result(connection, result)
        # The context manager committed both writes before this ID is returned.
        return result

    @staticmethod
    def _insert_result(connection, result: TriageResponse):
        connection.execute("""INSERT INTO triage_results
            (ticket_id,disposition,response,provider,prompt_version) VALUES (%s,%s,%s,%s,%s)""",
            (result.ticket_id, result.disposition, Jsonb(result.model_dump(mode="json")),
             result.provider, result.prompt_version))

    def result(self, ticket_id: UUID) -> TriageResponse | None:
        with self.connect() as connection:
            row = connection.execute("SELECT response FROM triage_results WHERE ticket_id=%s",
                                     (ticket_id,)).fetchone()
        return TriageResponse.model_validate(row["response"]) if row else None
