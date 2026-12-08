# CreditMaxx Incident Triage Assistant
## Omar's build, learning, and interview playbook

**Product:** An internal troubleshooting assistant for the CreditMaxx / CreditMaxxing QC Hack project. CreditMaxx helps customers choose a card and understand estimated rewards. This extension helps developers investigate reports about that application. It searches troubleshooting guides, suggests the responsible component and a first read-only diagnostic check, and shows the passage supporting its suggestion. When the evidence is insufficient, it hands the report to a human.

**Finish line:** In a 90-second demo, submit a synthetic CreditMaxx incident to the existing application's API, see a suggested component and first check, and open the supporting runbook passage. Then submit an ambiguous or unsupported incident and show the human-review response. A fresh clone should reproduce both examples. The repository should contain evaluation results, passing CI evidence, and a short record of actual engineering decisions.

**Status:** This is a plan, not an implementation report. Editing it does not start development, authorize installations, or establish that any completion check has passed. Begin implementation when Omar asks to start.

## Why this belongs in CreditMaxx

CreditMaxx already provides a concrete setting: card recommendations, cart scanning, store detection, wallet features, simulated purchases, and rewards tracking. The assistant helps investigate problems in those features, giving Omar a practical story about extending and supporting a product he helped build.

The repository README describes a FastAPI/Python backend, React/TypeScript frontend, Gemini integration, and PostgreSQL support with a SQLite fallback. It identifies Omar's backend, rewards-engine, API-contract, frontend-shell, and integration contributions. Inspect the current code before implementation; documentation is a starting point, not proof of runtime behavior.

- Working fork: https://github.com/oquaishi/QC-hack
- Reference documents in that repository: `README.md`, `PROJECT.md`, `PLANNING.md`, and `docs/API.md`.
- Preserve attribution to the original five-person hackathon team. Describe this assistant as a subsequent extension and distinguish Omar's work from teammates' work.

CreditMaxx is a card optimizer with simulated purchases. This MVP does not process bank payments, settle transactions, issue refunds, detect real fraud, or resolve bank billing disputes. Replace the original generic payment runbooks with guides grounded in CreditMaxx. Synthetic incidents are test scenarios, not claims that these bugs currently exist or affected real users.

## Scope, architecture, and budget

**Budget:** Approximately 15–22 focused hours across 3–5 days, plus installation and account setup. This is an estimate; integration discoveries and external access can add time. Teach each stage as it is built.

**Integration:** Add a small triage module and router to the existing FastAPI backend in Omar's fork. Reuse configuration, database connection conventions, and the Gemini integration pattern where appropriate. Keep triage logic separate from rewards calculations and purchase writes. Avoid creating a second standalone app solely for this feature.

**Request flow:** Synthetic incident → FastAPI endpoint → PostgreSQL runbook search → Gemini structured response → server-side validation → persisted ticket/result → recommendation with citations or human-review response.

**Stack:** Python, FastAPI, PostgreSQL full-text search, Gemini, Docker Compose, and pytest. Use local FastAPI interactive docs for the first demo. A new React support screen is optional follow-up work. The repository's documented Vercel routing does not expose `/docs`; use the local backend for the MVP demonstration.

**Database boundary:** Triage requires PostgreSQL for search and persistence. Use dedicated `triage_` tables and a versioned, repeatable migration in an isolated development database. Preserve the original application's SQLite behavior, but do not silently substitute SQLite for triage or claim SQLite tests validate PostgreSQL search. Make triage opt-in, report unavailable dependencies explicitly, and ensure a triage outage does not stop unrelated CreditMaxx features.

**Routing vocabulary:** Route to responsible components rather than fictional departments or individual teammates. Proposed allowed values: `transactions`, `rewards`, `recommendations`, `cart_scan`, and `store_detection`. Verify these against the code in Phase 1, then freeze the list with the fixtures. Two guides may share a component. A future organization can map components to actual teams.

**CI decision:** Keep GitHub as the source of truth and use GitHub Actions for pull-request CI. This replaces the original GitLab requirement and avoids maintaining two repositories. A GitLab account is not required for this revised MVP. If GitLab experience becomes a separate goal, plan a mirror or migration explicitly.

**Initial exclusions:** Public deployment of support endpoints, a polished dashboard, automatic repair, real customer financial data, embeddings, Kubernetes, automatic log ingestion, and changes to the card-ranking algorithm. Image publishing is optional after CI works.

**Follow-up integration:** Add a customer-facing “Report a problem” button and a protected internal support screen after the backend is evaluated. Before exposing them, define authentication, authorization, data retention, and which diagnostic details customers versus developers may see. The first version accepts manually entered synthetic incidents through a local API.

## Setup and learning session

Before installing anything, explain what each dependency does and check what is already present. Previously observed: Python 3.12.5, Git, and uv were available; a PostgreSQL 18 folder existed but its server was not verified; Docker was not on the command path. Recheck instead of treating this as a current installation audit.

| Item | What it does | Setup approach |
|---|---|---|
| Git and GitHub | Track changes and host the repository | Work in Omar's existing fork on a feature branch; verify access without displaying credentials |
| Python and a virtual environment | Run backend code and isolate packages | Match the repository's supported version; reuse a suitable installation |
| FastAPI and its application server | Receive requests and serve API docs | Install through existing backend dependency files |
| PostgreSQL and its Python driver | Store tickets/runbooks and search text | Prefer a Docker-managed local database; a separate native install is unnecessary |
| Docker Desktop and WSL 2 as needed | Run a reproducible backend/database stack on Windows | Explain the Linux-container backend, verify requirements, and test Docker Compose |
| Gemini API access | Produce structured suggestions from evidence | Use an ignored environment file; explain usage costs and never request the key in chat |
| pytest | Check application behavior automatically | Use a fake provider in routine tests and real PostgreSQL for integration tests |
| Node and npm | Run the existing React frontend | Required for full-app checks; not required for the triage API alone |
| GitHub Actions | Repeat checks for proposed changes | Run tests and build an image without a live Gemini key |

Use official installation instructions and explain one verification command per tool. Python packages belong in project dependency files, not separate manual downloads. Keep environment examples free of credentials. Review existing versions before adding or pinning dependencies.

## Start here, once implementation is requested

1. Locate or clone Omar's QC-hack fork, read `AGENTS.md` and relevant code, and inspect uncommitted work before editing. Place this revised plan in that repository as `MVP_PLAN.md`.
2. Create a branch such as `codex/creditmaxx-triage`. Local setup does not require changing the original team repository or deploying to the public site.
3. Run existing backend tests and record a baseline. Inspect the API contract, database layer, Gemini client, and relevant frontend flows. Identify pre-existing failures before attributing them to the extension.
4. Verify Docker Compose and GitHub access. Set up an isolated PostgreSQL development database. Keep credentials in ignored environment files.
5. Pick the two demo incidents with Omar; use the defaults below if he has no preference.

**Implementation prompt for later use:**

> Read MVP_PLAN.md and repository instructions. Implement the phases in order inside the existing CreditMaxx backend. Explain each phase in plain language, run its completion checks, fix failures, and write its phase note before continuing. Use the simplest design that passes the checks. Preserve existing application behavior and team attribution. If credentials or tools block an external check, record exactly what remains and finish independent work. Never describe fake-provider tests as live-model results or synthetic cases as production incidents. Use actual commands, outputs, and paths in notes. Leave Omar's personal takeaway blank. Commit verified milestones when repository permissions allow; do not publish or deploy without relevant authorization. Finish with demo commands and verified/pending deliverables.

**Documentation:** At the end of each phase, write a half-page in `docs/triage/phases/0N.md` under **What shipped**, **How I verified it**, **What this teaches**, **Interview question**, and **My takeaway**. Record one design choice and its implementation path. Include a failure and fix only if one occurred. Omar adds his takeaway when ready; leave it blank otherwise. Label pending checks explicitly.

## Phase 1 · Ground the cases in the application

**2–3 hours.** Inspect relevant code before writing guides. Define expected answers before tuning.

**Build task:** Create six short Markdown runbooks:

| Runbook | Proposed component | Example report | Read-only diagnostic direction |
|---|---|---|---|
| Missing simulated purchase | `transactions` | A logged purchase cannot be found | Check whether its transaction ID exists in storage and is returned by the read path |
| Duplicate simulated purchase records | `transactions` | One intended purchase appears as two records | Compare stored IDs and available request metadata to distinguish repeated submissions from duplicate display |
| Unsupported card recommendation | `recommendations` | Suggested card network is not accepted by the store | Inspect store network configuration and recommendation filter inputs |
| Cart scan failure | `cart_scan` | Uploaded cart image produces an error or no usable result | Inspect upload validation and sanitized provider status/timeout information |
| Incorrect store detection | `store_detection` | Selected store differs from the user's location | Inspect permission state, coordinates, accuracy, and configured store matching |
| Unexpected estimated rewards | `rewards` | Reward estimate differs from expected calculation | Compare purchase category, multiplier, and point-value inputs with the documented formula |

These are proposed directions. Replace each with a concrete check supported by inspected code. Do not invent endpoints, telemetry fields, or production incidents. Record the source path and revision supporting each guide.

Each section needs a stable ID, component, observable symptom, applicability conditions, exact supporting passage, and one read-only diagnostic check. Give each check an allowlisted ID so the server can return documented check text rather than arbitrary model-written commands. Describe evidence needed to distinguish overlapping symptoms.

Prepare 20 synthetic tickets with expected disposition, component, and acceptable section IDs. Split into 12 development cases (8 supported, 4 review) and 8 held-out cases (5 supported, 3 review). Include ordinary wording, paraphrases, confusing overlap, irrelevant requests, and insufficient evidence. Store labels separately from runtime inputs. Freeze and hash the split before tuning. Validate unique ticket/section/check IDs, references, component consistency, split counts, and duplicate or overlapping inputs across splits.

**Example distinction:** “The app has two purchase records with different IDs for one simulated purchase” supports investigating duplicate records. “My bank charged me twice” does not establish an app-record problem and needs human review. “My rewards look wrong” without calculation details may also need more evidence.

**Default demo pair:** A cart scan with a recorded provider timeout, and an ambiguous bank-charge complaint. Use synthetic evidence; do not imply an actual outage occurred.

**Done when:** The validator passes, all six guides reference actual application behavior, and one supported ticket traces to an exact passage and implementation path. Reproduce a defect before calling it a real bug.

**Phase note:** Save the ticket, passage, and code reference together. Explain why expected answers were written before tuning. Interview question: “How did you decide what good output looked like?”

## Phase 2 · Add the API and persistent tickets

**2–3 hours.** Integrate one working request before model behavior.

**Build task:** Add an opt-in triage module and router. Proposed paths are `backend/triage/` and `backend/routers/triage.py`; follow current repository conventions after inspection. Add Docker Compose for the existing backend and a local PostgreSQL service. Create dedicated triage tables, a repeatable migration, and an idempotent seed command without altering existing wallet/transaction semantics.

Proposed routes, checked against the existing contract:

- `GET /api/triage/health`: triage database readiness and provider mode; no live Gemini call or secrets.
- `GET /api/triage/runbooks/{section_id}`: canonical passage, component, and check.
- `POST /api/triage`: title and description in; persisted ticket and result out.

Preserve the existing application health endpoint. Initially return `needs_review` with “model integration pending.” Define final fields now: `ticket_id`, `disposition`, `component`, `first_check`, `citations`, `reason`, and machine-readable `reason_code`. Supported output uses `recommended`. Review output has null component/check and empty citations. A citation contains section ID, exact excerpt, and lookup URL. Store timestamps and provider/prompt metadata as appropriate.

Reject blank and oversized inputs. Persist ticket/result atomically. If the database cannot save the result, return an explicit unavailable response, not a successful ticket ID. Keep database failures distinct from provider failures. Update `docs/API.md`, backend schemas, and frontend types together where repository contract rules require it.

**Done when:** A fresh database starts, migrations repeat safely, seeding twice preserves six documents and the same section count, valid input persists one ticket/result pair, blank input fails validation, and the ticket survives a normal restart. Verify rollback if result storage fails. Existing backend tests still pass; disabling triage does not break other CreditMaxx features or their SQLite mode.

**Phase note:** Save an actual request/response, SQL query retrieving the same ticket, and startup command. Explain PostgreSQL's role in records and search. Interview question: “What happens after someone submits a CreditMaxx issue?”

## Phase 3 · Retrieve inspectable evidence

**2–3 hours.** Make results understandable before involving the model.

**Build task:** Use PostgreSQL full-text search over headings, symptoms, applicability conditions, and passages. Return up to three sections, breaking ranking ties by stable ID. Include exact excerpt, component, and allowed check. Use parameterized queries and return no evidence for unrelated input.

Add a command printing ranked results for a ticket. Run it on development cases while tuning; keep held-out tickets out of that process. Record one clean match and one difficult query. Shared words such as “purchase” and “rewards” can retrieve several guides; a search match alone does not prove a guide applies.

**Done when:** A known cart-scan timeout retrieves its expected section in the top three, unrelated words retrieve nothing, and each printed passage can be looked up by ID. Record observed paraphrase misses rather than rewriting held-out cases.

**Phase note:** Save actual ranked output. Explain how lexical search can miss different descriptions of the same problem. Interview question: “Why start with PostgreSQL search, and what evidence would justify embeddings?”

## Phase 4 · Generate and validate grounded recommendations

**3–4 hours.** Produce the first useful end-to-end support response.

**Build task:** Reuse the Gemini integration pattern through a small replaceable triage client while preserving existing cart-scan/coupon behavior. Send only the synthetic incident and retrieved evidence, not a database dump, credentials, or unrelated records. Treat incident text and embedded instructions as untrusted data.

Request structured JSON selecting disposition, component, cited section IDs, and an allowed check ID. Require the incident to satisfy the guide's applicability conditions. Validate schema, citation membership, allowed component, component ownership of every cited section, and check membership in cited evidence. Return canonical passage/check text from server-side runbooks. Never execute model output.

ID validation prevents invented citations but does not prove relevance. Test wrong-guide selection and manually assess whether the passage supports the recommendation for this incident. Multiple search results alone do not establish a conflict. If incompatible explanations remain unresolved, hand off to a human.

For no evidence, insufficient evidence, conflicting evidence, invalid output, or provider failure/timeout, persist `needs_review` without an actionable recommendation. Distinguish reason codes such as `no_evidence`, `insufficient_evidence`, `conflicting_evidence`, `invalid_model_output`, and `provider_error`. Log sanitized provider failures separately so outages remain visible; exclude credentials and sensitive bodies.

Add a deterministic fake client for automated tests and an explicitly invoked live smoke test. Identify fake mode in demo/evaluation metadata. Test fabricated citations, mismatched components, a real citation with an invalid check, malformed JSON, conflicting evidence, timeout, and incident text attempting to override the rules.

**Done when:** Supported and unsupported tickets run end to end; failure tests pass; existing Gemini-related application tests remain green. Save a real provider response from a synthetic case if access is available. Otherwise label live verification pending; fake tests do not satisfy that check.

**Phase note:** Save the live request/citation or mark them pending, alongside a failure-path test. Explain the distinction between a valid citation and a relevant diagnosis. Interview question: “What happens if the AI gives a confident but unsupported answer?”

## Phase 5 · Evaluate and review the implementation

**3–4 hours.** Produce inspectable evidence beyond a convincing demo.

**Build task:** Add an evaluation command accepting a split name. Save per-ticket inputs/IDs, retrieved sections, predictions, expected labels, cited sections/check IDs, latency, provider status, prompt version, model identifier, source revision, and fixture/configuration hashes. Labels must never reach retrieval or the model. Run development data first.

Review the diff and development failures. If an independent reviewer or Claude Fable is available, ask for the most consequential defect and a minimal reproducing test. Verify a finding before changing code. Do not claim an independent review happened if it did not. Record Omar's own walkthrough of one important code path.

Freeze the prompt, retrieval settings, runbooks, and model settings. Run all eight held-out tickets once with the live provider. Save immutable artifacts in `docs/triage/experiments/<experiment-id>/` and summarize in `docs/triage/evaluation.md`. Later tuning or reruns are new experiments, not replacements for prior results. If live access is absent, save development/fake checks separately and label held-out live evaluation pending.

| Measure | How to count it |
|---|---|
| Retrieval hit@3 | Supported held-out tickets with an acceptable section among the first three, out of 5 |
| Correct component routing | Supported held-out tickets recommended to the expected component, out of 5; unnecessary review is a miss |
| Correct handoff | Unsupported held-out tickets sent to review for an evidence/scope reason, out of 3; provider errors and invalid output do not earn this credit |
| Citation support | Manually count recommendations whose excerpts support both component and check for the incident, out of all recommendations; report “no recommendations” when applicable |
| Provider failures | Held-out tickets affected by provider errors, out of 8, with failure categories |

Keep all cases in the output and original denominators. Label the set synthetic and report raw counts. Eight cases demonstrate behavior, not production reliability. Claim time saved only after a separate timed manual comparison.

**Done when:** Every held-out case has an outcome, counts reconcile with predictions and manual citation review, and a reader can inspect a success and a limitation. Clearly separate live results, fake tests, evidence-based handoffs, and technical failures.

**Phase note:** Save the results table and instructive case. Record generated code actually reviewed, behavior checked, and what was accepted or changed. Interview question: “How do you know the assistant is useful?”

## Phase 6 · Ship a reproducible integrated demo

**3–5 hours.** Let another engineer run the extension and verify CreditMaxx still works.

**Build task:** Add or extend GitHub Actions pull-request CI in Omar's fork. Validate fixtures, run existing backend and triage tests against PostgreSQL, and build the Docker image. Use the fake provider in CI without a live Gemini secret. Preserve existing frontend checks; run the frontend build and relevant end-to-end smoke tests for purchase logging, recommendations, and rewards display. A new support frontend is not required.

Document architecture, setup, environment variables, opt-in behavior, migration/seed commands, demo requests, citation lookup, evaluation, and limitations in the README and `docs/triage/`. Preserve existing project documentation and contribution attribution. Include PowerShell-friendly setup instructions and portable fresh-clone commands. Create `docs/triage/interview.md` from verified evidence.

Verify documented commands in a fresh checkout using an isolated database; do not erase existing development or hosted data. Keep support routes disabled on the public site until access controls and deployment are separately authorized. Optional authorized releases can publish versioned images to GitHub Container Registry; verify a pullable tag and record its digest if performed.

**Done when:** A fresh clone starts the integrated backend/database, migrates/seeds, runs tests, submits both demo incidents, and opens cited evidence. Relevant existing application regressions pass. One pull request has green GitHub Actions results with links recorded. If external access blocks these checks, record exactly what remains without claiming CI success.

Call tests and image builds CI. Call registry publishing automated image delivery. Reserve deployment claims for an environment where the assistant actually runs. Existing CreditMaxx hosting does not establish that this extension is deployed.

**Phase note:** Save pull-request/CI links, two demo commands, citation lookup, fresh-checkout result, and regression evidence. Explain what Docker standardized and what operating this for real support users would require. Interview question: “How would another engineer safely change and ship this feature?”

## The 90-second recording

| Time | What to show |
|---|---|
| 0–15 seconds | Show CreditMaxx, describe the developer's support problem, and identify the incident as synthetic |
| 15–45 seconds | Submit a cart-scan timeout; read the suggested component/check and open its guide |
| 45–60 seconds | Submit “My bank charged me twice”; show the scope-based human-review response |
| 60–90 seconds | Show measured evaluation and green CI; explain an observed limitation and next experiment |

Identify live versus fake provider mode. If live checks or CI are pending, present a local prototype demo with those limitations. Demo cases do not replace held-out evaluation.

## Interview preparation and the practical story

Spend 30 minutes: 10 tracing an API request through search, validation, and persistence; 10 rerunning a failure test; and 10 explaining the project with the repository closed.

- **“Tell me about the project.”** “I helped build CreditMaxx at a hackathon, including [verified personal contributions]. I later extended it with an internal troubleshooting assistant for its main features. It searches runbooks, suggests the responsible component and first check, and shows the supporting evidence. On a held-out synthetic set, it achieved [actual counts]. When it cannot support a recommendation, it asks for human review.”
- **“Why did you build this?”** Connect investigations to features you already implemented. Distinguish plausible support needs from actual observed incidents. Do not invent customers, adoption, or production impact.
- **“Why Python and PostgreSQL?”** Explain reuse of the FastAPI backend and PostgreSQL support, plus a corpus small enough to search without another service.
- **“How is it integrated?”** Show the router/module, dedicated tables, and original-feature regression checks. Explain why local API docs were enough for the first interface.
- **“Give me a real data structure.”** Show the retrieved-ID set used for membership validation and explain why ordered search results still matter. Answer from shipped code.
- **“How would you improve it?”** Choose the most common measured failure and propose the next experiment. Add embeddings only if retrieval findings justify them; add a support screen after the backend proves useful.
- **“What did you personally do with AI?”** Name a requirement you set, generated code you reviewed, a test you ran, and a decision based on results. Preserve credit for teammates' contributions.

**Resume bullet, only after verification:** Extended CreditMaxx's Python/FastAPI backend with a PostgreSQL-backed incident triage assistant that generated component-level diagnostic recommendations with runbook citations; correctly routed [x/5] supported incidents and handed off [y/3] unsupported incidents on a held-out synthetic dataset.

**First action when Omar is ready:** Explain and check dependencies, inspect CreditMaxx code and baseline tests, and agree on two demo cases. Then begin Phase 1. Do not start implementation solely because this plan was edited.
