# Run the triage API locally

From the repository root with Docker Desktop running:

```powershell
docker compose up -d --build --wait
docker compose exec -T backend python -m triage.cli migrate
docker compose exec -T backend python -m triage.cli seed
docker compose exec -T backend python -m triage.cli check
```

Open http://127.0.0.1:8001/docs. The `triage` group contains the new routes.
The original manually started backend on port 8000 and frontend on port 5173
are independent. The frontend still targets port 8000; triage uses the API docs
as its interface and has no support screen yet.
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

With default provider mode `none`, expected: HTTP 201 with a saved UUID and
`needs_review` (`provider_not_configured` when evidence matches). Configure
Gemini below for real recommendations; search-only lookup remains independent.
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
Since Phase 4, Compose reads the optional ignored `backend/.env` at runtime.
This file is excluded from image builds. Never print resolved Compose config
when it contains a real key. Provider mode is selected separately as below.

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
$env:TRIAGE_PROVIDER = 'none'
$env:GEMINI_LIVE = '0'
$env:TRIAGE_TEST_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55432/creditmaxx_triage'
.\.venv\Scripts\python.exe -m pytest -q
```

The new integration tests create random `triage_test_*` schemas and remove only
those schemas afterwards. They do not clear the demo's triage tables. With no
test URL, PostgreSQL-specific tests explicitly skip. Existing live Gemini and
TimescaleDB tests remain separately opt-in; PostgreSQL tests do not count as
TimescaleDB or live-model verification. Routine provider tests use mocks even
when a key is saved locally; `GEMINI_LIVE=0` keeps the optional original-app live
tests disabled. The explicit `triage.smoke --provider gemini` command below is
independent of that test flag and the `TRIAGE_PROVIDER` shell setting.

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
word-match rank, not confidence or correctness. POST `/api/triage` now connects
retrieval to the explicitly configured provider and saves a validated result.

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

## Provider modes and real Gemini (Phase 4)

Use `backend/.env` (ignored by Git and excluded from the Docker build context)
for `GEMINI_API_KEY` and `GEMINI_MODEL`. Do not put keys in source, screenshots,
chat, or committed output. New-user live verification on December 8, 2026 used
`GEMINI_MODEL=gemini-3.5-flash-lite`: Google rejected the older default
`gemini-2.5-flash` with a 404 saying it is unavailable to new users. The original
app's code default is unchanged; `.env.example` shows the verified model.
Get a key at https://aistudio.google.com/apikey. API usage is subject to the
account's quota and billing configuration.

For the Compose backend, choose the mode explicitly in PowerShell:

```powershell
$env:TRIAGE_PROVIDER = 'gemini'
docker compose up -d --build --wait backend
```

Compose reads that mode from the invoking shell (or a root `.env`) and overrides
any `TRIAGE_PROVIDER` in `backend/.env`. It defaults to `none` in a new shell.
For a manually launched backend, set `TRIAGE_PROVIDER` in `backend/.env` or its
shell before starting Uvicorn. Configuration changes require a process restart.

- `none`: no model; matching evidence produces `provider_not_configured` review.
- `fake`: a deterministic scan-timeout demonstration. Responses visibly identify
  `provider=fake` and `model=deterministic-scan-demo-v1`. This is not Gemini and
  is not an accuracy baseline; it only recognizes a narrow scripted scenario.
- `gemini`: real model calls using the key and model in the local environment.
  No failure silently switches to fake mode.

Health reports database readiness, provider mode, and `provider_configured`.
Configured means settings are present, not that a live request has succeeded.
Every new result includes provider/model/prompt metadata. Old Phase 2 results
remain readable with legacy defaults. A provider outage returns a saved review
result (201); a database failure returns 503 because saving was not possible.

### Separately invoked smoke check

From `backend`, with PostgreSQL running and the key saved:

```powershell
$env:TRIAGE_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55432/creditmaxx_triage'
.\.venv\Scripts\python.exe -m triage.smoke --provider gemini --output ../docs/triage/my-live-check.json
```

This sends exactly two synthetic demo incidents through retrieval, the provider,
validation, and persistence. It records the raw model JSON and canonical saved
result, without secrets. It exits nonzero if the expected recommendation and
handoff are not obtained; provider failures do not count as correct handoffs.
It refuses to overwrite prior artifacts. Replace `gemini` with `fake` for a
clearly labeled no-network check. This is not held-out evaluation.

### Limits of grounding

The server validates the output schema, selected retrieved section, component
ownership, check ID, and a verbatim incident quote. It copies canonical check and
citation text and never executes it. Model-authored action or explanation fields
are rejected. Review responses have no action, component, or citations.

Those checks establish provenance, not semantic truth. A model could select a
real but irrelevant guide and quote an unrelated sentence from the incident.
Applicability/conflict judgments still depend on the model and require manual
citation review and the held-out evaluation in Phase 5. Prompt-injection tests
verify construction and validation boundaries, not universal attack resistance.

## Evaluate synthetic incidents (Phase 5)

From the repository root, with PostgreSQL migrated/seeded and the local Gemini
key saved, run development first. Each output directory must be new:

```powershell
$env:TRIAGE_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55432/creditmaxx_triage'
.\backend\.venv\Scripts\python.exe tools/evaluate_triage.py --split development --provider gemini --output docs/triage/experiments/my-development-v1
```

Inspect `results.json` and manually review each recommendation against the
incident, cited passage, and first check. Record that judgment in a separate
review file; do not edit predictions. After deciding which configuration to
freeze, evaluate held-out cases with that completed development directory:

```powershell
.\backend\.venv\Scripts\python.exe tools/evaluate_triage.py --split held_out --provider gemini --freeze-from docs/triage/experiments/my-development-v1 --output docs/triage/experiments/my-held-out-v1
```

The runner refuses changed prompt/search/provider settings or source/runbook
hashes. It verifies the seeded database corpus matches the source guides and
checks fixture hashes before calling the model. Labels are joined after
predictions; only title, description, and retrieved guides enter the provider.
It uses the production service but does not create support tickets. Generated
ticket IDs in evaluation outputs are therefore not retrievable through the API.

`manifest.json` records the configuration, source revision, and fingerprints
before calls begin. `predictions.jsonl` flushes every outcome to disk; a crash
can leave an incomplete experiment that must be retained. `results.json`
contains the completed cases and automatic metrics. A new experiment is
required for any rerun. The runner makes one logical attempt per case and has
no retry loop; SDK transport behavior is separate. Completion is not an
accuracy pass, and provider failures never earn correct-handoff credit.

Use `--provider fake` only for a clearly labeled scripted experiment, not a
Gemini accuracy claim. Manual citation review is separate from automatic
metrics: those retain `manual_review_pending` rather than inventing a score.
The committed [evaluation report](evaluation.md) links both raw results and
the assistant's manual review. See [the guided walkthrough](walkthrough.md)
to learn the request flow before explaining the project yourself.
