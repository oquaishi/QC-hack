# Duplicate simulated purchase records

```json
{
  "document_id": "duplicate-purchase",
  "section_id": "CMX-TXN-002",
  "component": "transactions",
  "check_id": "CHECK-TXN-KEYS",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "backend/transaction_service.py",
      "anchor": "async def record_purchase"
    },
    {
      "path": "backend/routers/transactions.py",
      "anchor": "response.status_code = 200"
    },
    {
      "path": "frontend/src/session.ts",
      "anchor": "const key = newIdempotencyKey()"
    }
  ]
}
```

## Symptom

One intended simulated purchase appears as multiple server transaction IDs.

## Applies when

Apply when there are two distinct server IDs or captured POST responses and retry keys for one intended purchase. Two visual rows without IDs are insufficient.

## Evidence

The transactions component owns duplicate saved-record investigations. A retry with the same scoped idempotency key and unchanged purchase inputs returns the existing transaction with duplicate=true and HTTP 200. Different inputs under that key produce HTTP 409. A new key represents a new attempt and can create another record. Non-demo users have their keys scoped by user before storage; two users are not the same retry scope.

## First check

Compare the captured POST responses and request idempotency_key values for the same demo user and purchase inputs; verify whether repeated submissions returned the same transaction.id with duplicate=true or distinct IDs under different keys.

## Review boundary

Never delete records or replay POST requests as the first check. Duplicate rows with no server IDs need more evidence. Real bank double charges are outside this simulated purchase flow.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
