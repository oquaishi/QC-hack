# Unexpected estimated rewards

```json
{
  "document_id": "reward-estimate",
  "section_id": "CMX-REW-001",
  "component": "rewards",
  "check_id": "CHECK-REW-MATH",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "backend/engine.py",
      "anchor": "def lookup_rate"
    },
    {
      "path": "backend/engine.py",
      "anchor": "def evaluate_card"
    },
    {
      "path": "backend/engine.py",
      "anchor": "def triple_stack"
    },
    {
      "path": "backend/transaction_service.py",
      "anchor": "def build_transaction"
    }
  ]
}
```

## Symptom

A simulated purchase or stack reports an unexpected number of points or reward cents.

## Applies when

Apply when merchant, card, amount, coupon/shipping context, and an observed or expected calculation are available. Missing history is a transaction issue; a bare statement that rewards are wrong lacks evidence.

## Evidence

The rewards component owns reward calculation. Merchant-specific rates override category rates, which override the base rate. Reward yield is multiplier times cents per point. Rewards apply to the charge after coupons, including known shipping, using integer cents and half-up rounding. For a $100 Nike subtotal with SAVE15, no shipping, and Apple Card at 3%, the $85 charge earns $2.55; combined coupon savings and rewards are $17.55, not $18.

## First check

Compare the captured stack or transaction charge_cents (amount_cents on a transaction), coupon savings, card multiplier, and cents-per-point value with engine.lookup_rate and evaluate_card; recompute on the post-coupon charge using half-up rounding.

## Review boundary

Request missing calculation inputs instead of guessing. Estimates are demo valuations, not bank-posted rewards. Conflicting reports about both missing records and calculation errors without supporting responses require human review.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
