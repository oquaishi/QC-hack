# Run the integrated demo from a fresh clone

Requires Git, Docker Desktop running Linux containers, and Python 3.12 for the
HTTP verification script. Node.js 22.14+ is needed only for frontend/browser
checks. A Gemini key is not needed: this reproducibility demo uses the explicit
fake provider. Live model evaluation is recorded separately.

## PowerShell: isolated stack

```powershell
git clone --branch codex/creditmaxx-triage https://github.com/oquaishi/QC-hack.git QC-hack-fresh
cd QC-hack-fresh
$env:TRIAGE_PROVIDER = 'fake'
$env:TRIAGE_API_PORT = '8002'
$env:TRIAGE_POSTGRES_PORT = '55433'
docker compose -p creditmaxx-triage-fresh up -d --build --wait
docker compose -p creditmaxx-triage-fresh exec -T backend python -m triage.cli migrate
docker compose -p creditmaxx-triage-fresh exec -T backend python -m triage.cli seed
docker compose -p creditmaxx-triage-fresh exec -T backend python -m triage.cli check
python tools/smoke_triage_http.py --base-url http://127.0.0.1:8002 --output reports/triage-http.json
```

Use a new clone directory and an unused project name/ports if those are already
in use. The `-p` name scopes containers, networks, and volumes independently of
the development stack. No local key or existing database is copied. The default
Compose ports remain 8001/55432 when the override variables are absent.

The smoke command submits two synthetic incidents, verifies the expected fake
recommendation and handoff, reloads both saved tickets, and opens the canonical
citation. It refuses to overwrite an existing report. The fake handoff reason
is `insufficient_evidence`; live Gemini may use another supported review reason.

Open http://127.0.0.1:8002/docs. Under **triage**, expand **POST /api/triage**, click
**Try it out**, paste either example below, and click **Execute**:

```json
{"title":"Cart scan timeout","description":"Synthetic screenshot upload returned source=sample, is_sample=true, with a Gemini timeout warning: Gemini took too long to answer."}
```

```json
{"title":"Charged twice","description":"My bank statement has two card charges. I do not have any CreditMaxx simulated purchase IDs."}
```

The first response recommends `cart_scan`; open its citation at
http://127.0.0.1:8002/api/triage/runbooks/CMX-SCAN-001 to compare exact wording.
The second response has no component/check and requests human review. Both are
labeled `provider=fake`. They demonstrate integration, not Gemini accuracy.

Verify the same saved tickets after restarting:

```powershell
docker compose -p creditmaxx-triage-fresh restart backend postgres
docker compose -p creditmaxx-triage-fresh up -d --wait
python tools/smoke_triage_http.py --base-url http://127.0.0.1:8002 --verify-existing reports/triage-http.json
```

Migrate and seed can be repeated. Stop the isolated services while retaining
their records with `docker compose -p creditmaxx-triage-fresh stop`. Do not use
`down -v` against a project whose records you need to keep.

## Backend regression checks

From the fresh clone root, in the same shell:

```powershell
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
.\backend\.venv\Scripts\python.exe tools/validate_triage.py
.\backend\.venv\Scripts\python.exe -m unittest discover -s tools/tests -v
$env:TRIAGE_TEST_DATABASE_URL = 'postgresql://triage:local_demo_only@127.0.0.1:55433/creditmaxx_triage'
$env:TRIAGE_ENABLED = 'false'
$env:GEMINI_LIVE = '0'
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Tests create and remove only randomly named test schemas. The original app's
tests use temporary SQLite files; they do not erase the demo's purchase history.
The general app stays usable with triage disabled. Live Gemini and TimescaleDB
tests are optional and are not counted as verified by this no-key run.

## Frontend and browser regression checks

```powershell
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
npm ci --prefix e2e
Push-Location e2e
npx playwright install chromium
$env:E2E_BROWSER_CHANNEL = 'chromium'
npm run test:triage
Pop-Location
```

The focused browser check starts its own backend/frontend on 8078/5178, sets
the Gemini key empty in the child process, and uses a temporary SQLite file.
It verifies card recommendation, simulated purchase logging, and rewards
display against API records. It closes those processes afterwards. Screenshots
and a JSON result go to `e2e/artifacts/triage-regression/`. The existing full-app
runner (`npm test` in `e2e`) remains available separately; CI uses the focused
regression and does not claim the full live-upload suite passed.

## Bash equivalents

Use the same clone and Compose commands; replace PowerShell assignments with:

```bash
export TRIAGE_PROVIDER=fake TRIAGE_API_PORT=8002 TRIAGE_POSTGRES_PORT=55433
export TRIAGE_TEST_DATABASE_URL=postgresql://triage:local_demo_only@127.0.0.1:55433/creditmaxx_triage
export TRIAGE_ENABLED=false GEMINI_LIVE=0 E2E_BROWSER_CHANNEL=chromium
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.lock
```

Use `backend/.venv/bin/python` in place of the Windows executable path,
`(cd backend && .venv/bin/python -m pytest -q)` for backend tests, and
`(cd e2e && npx playwright install --with-deps chromium && npm run test:triage)`
for Linux browser checks after the npm installs. The GitHub workflow runs the
Linux equivalents in isolated runners.

## What CI proves

`.github/workflows/ci.yml` runs on pull requests, pushes to `main`, and manual
dispatch. It checks frozen fixtures, backend tests against PostgreSQL,
frontend tests/build, the focused browser regression, and an actual Docker
build/start/migrate/seed/HTTP/restart cycle. It requires no application secrets
and publishes only verification artifacts, not an image or deployment.

The workflow follows the official [GitHub PostgreSQL service example](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
and [Playwright CI setup](https://playwright.dev/docs/ci-intro). Version-tagged
base images/actions are used; digest/SHA pinning is future release hardening.
