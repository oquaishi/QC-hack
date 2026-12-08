# Unsupported card recommendation

```json
{
  "document_id": "unsupported-card",
  "section_id": "CMX-REC-001",
  "component": "recommendations",
  "check_id": "CHECK-REC-NETWORK",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "backend/engine.py",
      "anchor": "def rank_cards"
    },
    {
      "path": "backend/engine.py",
      "anchor": "accepted = card.network in merchant.accepts"
    },
    {
      "path": "backend/routers/recommend.py",
      "anchor": "def recommend"
    }
  ]
}
```

## Symptom

A selected-store recommendation names a card network that the store does not accept.

## Applies when

Apply when the selected merchant and card/network or recommendation response are identified. A decline at a real terminal is not proof of this condition.

## Evidence

The recommendations component owns network eligibility and card ranking. evaluate_card checks the card network against merchant.accepts; rank_cards gives rejected cards no rank, so they cannot win. GET /api/recommend returns the merchant, ranking acceptance flags, and winner_card_id for the current user wallet. A card being visible in the wallet is not the same as being recommended.

## First check

Inspect GET /api/recommend?merchant_id=costco for the same demo user, comparing merchant.accepts, winner_card_id, and each ranking entry accepted flag with the card network in GET /api/wallet; for other merchants substitute the reported merchant_id.

## Review boundary

Confirm merchant and selected user before declaring a ranking bug. Ask for the selected store and recommendation if absent. External card declines and bank eligibility decisions require human review.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
