# Cart scan failure and sample fallback

```json
{
  "document_id": "cart-scan",
  "section_id": "CMX-SCAN-001",
  "component": "cart_scan",
  "check_id": "CHECK-SCAN-RESPONSE",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "backend/routers/cart.py",
      "anchor": "async def parse_cart"
    },
    {
      "path": "backend/gemini.py",
      "anchor": "Gemini took too long to answer."
    },
    {
      "path": "backend/config.py",
      "anchor": "max_upload_bytes"
    }
  ]
}
```

## Symptom

A screenshot upload is rejected, times out, or returns a sample cart instead of the uploaded items.

## Applies when

Apply when the report identifies cart upload/parse and includes an HTTP error, response warning, or sample flag. A sample cart explicitly requested with use_sample=true is normal behavior, not evidence of provider failure.

## Evidence

The cart_scan component owns upload validation and Gemini parsing. POST /api/cart/parse rejects oversized uploads with 413 and unsupported image bytes with 415 before calling Gemini. Gemini errors, including timeouts, instead return a labeled sample with source=sample, is_sample=true, and a warning. A timeout warning says Gemini took too long to answer. HTTP 200 alone therefore does not establish a successful live scan.

## First check

Inspect the captured POST /api/cart/parse request use_sample flag and response status, source, is_sample, and warning to distinguish an explicit sample, upload rejection, and Gemini fallback; do not include image contents or API keys.

## Review boundary

If no response evidence is available, request the status and warning. Do not infer a Gemini outage from a 413 or 415. No provider call or configuration change is needed for this first check.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
