# Missing simulated purchase

```json
{
  "document_id": "missing-purchase",
  "section_id": "CMX-TXN-001",
  "component": "transactions",
  "check_id": "CHECK-TXN-READ",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "backend/routers/transactions.py",
      "anchor": "create_transaction"
    },
    {
      "path": "backend/routers/missed.py",
      "anchor": "get_missed"
    },
    {
      "path": "backend/db.py",
      "anchor": "def aggregate"
    },
    {
      "path": "frontend/src/session.ts",
      "anchor": "const save ="
    }
  ]
}
```

## Symptom

A simulated purchase disappears after the Pay animation or is absent from Rewards.

## Applies when

Apply when the report concerns an app purchase and includes a save response, transaction ID, or explicit save failure. A success animation alone is not evidence of persistence.

## Evidence

The transactions component owns the save-to-history investigation. The frontend displays an optimistic preview before POST /api/transactions succeeds. On failure it removes that preview and offers a retry; on success it replaces the preview with the server transaction and refreshes history. GET /api/missed returns recent records within its requested time window and limit. Absence from that bounded list alone does not prove a record was never saved.

## First check

Inspect the existing POST /api/transactions response and compare its transaction.id with GET /api/missed?days=30&limit=200 recent IDs, accounting for the record timestamp and list limit; distinguish a failed save from a saved record missing only in the screen.

## Review boundary

If only the animation is reported, request the save response and timestamp. If the ID is present in the response history but absent on screen, investigate session refresh/display as a follow-up; do not declare a database loss. Do not replay a purchase to diagnose it.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
