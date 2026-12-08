# Run the Phase 2 API locally

From the repository root with Docker Desktop running:

```powershell
docker compose up -d --build --wait
docker compose exec -T backend python -m triage.cli migrate
docker compose exec -T backend python -m triage.cli seed
docker compose exec -T backend python -m triage.cli check
```

Open http://127.0.0.1:8001/docs. The `triage` group contains the new routes.
The original manually started backend on port 8000 and frontend on port 5173
are independent. The frontend still targets port 8000; Phase 2 has no support UI.
The container backend runs the full existing app plus the opt-in triage routes.
Compose uses separate persistent volumes for PostgreSQL and the original app's
SQLite demo history. The original app has a separate synthetic history in this
container, not the manually started backend's database.

The first command starts services; it does not migrate triage automatically.
General app health can be ready while triage health is 503 until migration and
seeding finish. Runbooks are seeded by stable ID, so these setup commands can
be repeated. No fixtures or labels are copied into the runtime Docker image.

## Submit an incident (PowerShell 5.1 or newer)

```powershell
$incident = @{
  title = 'Cart scan timeout'
  description = 'Synthetic screenshot upload returned source=sample and a Gemini timeout warning.'
} | ConvertTo-Json
$ticket = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8001/api/triage' -ContentType 'application/json' -Body $incident
$ticket | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/triage/tickets/$($ticket.ticket_id)"
Invoke-RestMethod -Uri 'http://127.0.0.1:8001/api/triage/runbooks/CMX-SCAN-001'
```

Expected: HTTP 201 with a saved UUID, `needs_review`, and reason code
`model_integration_pending`. There is no recommendation or model call yet.
The runbook lookup is independent, not a citation generated for this ticket.
Try whitespace-only input in `/docs` to see the 422 validation response.

## Verify persistence

```powershell
docker compose restart backend postgres
docker compose up -d --wait
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/triage/tickets/$($ticket.ticket_id)"
docker compose exec -T postgres psql -U triage -d creditmaxx_triage -c "SELECT t.ticket_id, t.title, r.disposition, r.provider FROM triage_tickets t JOIN triage_results r USING(ticket_id) ORDER BY t.created_at DESC;"
```

`docker compose stop` stops these services while retaining records. Avoid
`docker compose down -v` unless you deliberately want to delete this stack's
data volumes. A container restart does not erase its named volumes.

## Configuration

| Setting | Default outside Compose | Purpose |
|---|---|---|
| TRIAGE_ENABLED | false | Register support routes at startup |
| TRIAGE_DATABASE_URL | unset | Independent PostgreSQL connection for triage |
| DATABASE_URL | existing behavior | Original purchase database; empty uses SQLite |

Compose explicitly enables triage, uses PostgreSQL at `postgres:5432` within
its network, and exposes it at `127.0.0.1:55432` for local integration tests.
The `triage` user and `local_demo_only` password in Compose are public local
demo values, not production secrets. Ports bind only to loopback. Keep triage
disabled on the public app: there is no support authentication in this MVP.
Existing Gemini credentials are not forwarded into Compose during Phase 2.

Python dependencies are pinned in `backend/requirements.lock`, verified on
Windows Python 3.12 and inside the Linux image. The existing
`requirements.txt` retains its allowed ranges; use the lock for reproducible
installation. Intentional dependency updates should regenerate and review it.
Docker base images use version tags, not immutable digests; stricter image
pinning remains a release-hardening task.

## Tests from a local checkout

After the PostgreSQL container starts, run in PowerShell:

```powershell
cd backend
$env:TRIAGE_ENABLED = 'false'
$env:TRIAGE_TEST_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55432/creditmaxx_triage'
.\.venv\Scripts\python.exe -m pytest -q
```

The new integration tests create random `triage_test_*` schemas and remove only
those schemas afterwards. They do not clear the demo's triage tables. With no
test URL, PostgreSQL-specific tests explicitly skip. Existing live Gemini and
TimescaleDB tests remain separately opt-in; PostgreSQL tests do not count as
TimescaleDB or live-model verification.

For non-Docker backend development, set `TRIAGE_DATABASE_URL` to the localhost
URL above and `TRIAGE_ENABLED=true` before starting Uvicorn, then run
`python -m triage.cli migrate` and `python -m triage.cli seed` from `backend`.
Configuration is read at startup. The feature can be disabled by removing its
enable flag and restarting; this leaves its stored tickets intact.

## Inspect runbook evidence (Phase 3)

After updating the code, rebuild and apply the additive search migration:

```powershell
docker compose up -d --build --wait
docker compose exec -T backend python -m triage.cli migrate
docker compose exec -T backend python -m triage.cli search --query 'cart scan timeout'
```

Migration 2 backfills headings for already-seeded guides and adds an automatically
maintained PostgreSQL search vector and GIN index. It preserves existing tickets
and does not require reseeding. Fresh installations run migrations 1 and 2 before
seeding. Repeating migrate or seed remains safe.

Or open http://127.0.0.1:8001/docs and use **POST /api/triage/search**:

```json
{
  "title": "Cart scan timeout",
  "description": "Gemini screenshot upload returned a sample cart"
}
```

The result includes up to three exact passages, components, canonical checks,
lookup URLs, and lexical scores. Open a result's relative URL on the same server.
Search is read-only: it does not save a ticket or invoke Gemini. A score measures
word-match rank, not confidence or correctness. POST `/api/triage` continues to
save a review result until Phase 4 connects retrieval to model validation.

To search a ticket file from the backend directory:

```powershell
python -m triage.cli search --input-file incident.json
```

That file must contain only `title` and `description`, matching the API schema.
Use exactly one of `--query` and `--input-file`. Empty, punctuation-only, or
stop-word-only free-text CLI queries return no results. Oversized input fails.

Development-only diagnostic, from the repository root with the local virtual
environment and database available:

```powershell
$env:TRIAGE_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55432/creditmaxx_triage'
.\backend\.venv\Scripts\python.exe tools/retrieve_development.py --output docs/triage/my-search-experiment.json
```

The command reads only the development inputs, performs search, then joins
expected labels for reporting. It never reads held-out files and refuses to
overwrite an existing output. Keep new runs under new experiment filenames.
