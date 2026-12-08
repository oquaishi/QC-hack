# How the triage extension fits CreditMaxx

```mermaid
flowchart LR
    A[Local API docs or support client] --> B[FastAPI triage router]
    B --> C[PostgreSQL runbook search]
    C --> D[Gemini or explicit fake provider]
    D --> E[Schema and grounding validation]
    E --> F[Atomic ticket and result storage]
    F --> A
    A --> G[Canonical runbook lookup]
    G --> C
```

The opt-in router shares the existing FastAPI application. `TRIAGE_ENABLED`
defaults to false; disabled routes are absent. The original purchase store
retains its SQLite/Tiger Data behavior, while triage has a separate PostgreSQL
connection and dedicated tables. Compose gives each store its own volume.

Migration 1 creates documents, sections, tickets, results, and migration records.
Migration 2 adds weighted full-text search and its GIN index. Seeding updates
six guides by stable ID. Setup is explicit rather than a startup side effect.

Search returns at most three canonical candidates. The provider receives only
the incident and those guides. It selects IDs and a supporting incident quote;
the server validates provenance and copies canonical wording. Model calls run
outside database transactions. The async route delegates synchronous database
work to a thread pool and commits the ticket/result together after generation.

The response includes provider, model, and prompt metadata. Evidence/scope
handoffs differ from technical failure reasons. A model failure can still
produce a saved, action-free review result; database failure returns 503
because persistence was not confirmed. The service never runs a diagnostic
command or charges a card.

The evaluation runner uses the same retrieval and generation service but does
not persist support tickets. It freezes configuration and records every case,
then joins expected labels for scoring. Manual citation applicability is
recorded separately from structural validation and automatic metrics.

This remains a local prototype: no support authentication, production access
controls, measured customer time savings, or triage deployment is claimed.
Keep support routes disabled on the public app. See [evaluation](evaluation.md)
for provider failures, an applicability error, and an overly broad check.
