# Incorrect or unavailable store detection

```json
{
  "document_id": "store-detection",
  "section_id": "CMX-LOC-001",
  "component": "store_detection",
  "check_id": "CHECK-LOC-STATUS",
  "source_revision": "bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf",
  "sources": [
    {
      "path": "frontend/src/location.tsx",
      "anchor": "function geoOverride"
    },
    {
      "path": "frontend/src/session.ts",
      "anchor": "const setStoreId ="
    },
    {
      "path": "backend/location_detect.py",
      "anchor": "MAX_USABLE_ACCURACY_M = 200"
    }
  ]
}
```

## Symptom

The app selects an unexpected store or cannot automatically locate a demo store.

## Applies when

Apply when automatic store detection is identified with a permission/status message or a location detection response. Manual store selection is separate from automatic matching.

## Evidence

The store_detection component owns browser location and demo-store matching. The browser layer distinguishes denied permission, insecure context, unavailable location, and server errors; a geo query parameter overrides device coordinates for demos. The backend returns low_accuracy above 200 metres and otherwise selects the nearest configured store within 75 metres plus at most 50 metres of accuracy allowance. Manual selection is preserved by session state, so a selected store need not be the latest automatic match.

## First check

Inspect the existing detection status, presence of a geo URL override, manual selection state, and captured /api/locations/detect response including accuracy_m from its request; distinguish denied/insecure/low_accuracy/no_match from a matched but manually overridden store without saving coordinates.

## Review boundary

Request a detection status when the report says only that the store is wrong. Do not assume every real store exists in the demo catalog or change location permissions automatically.

## Scope

Synthetic CreditMaxx support scenario; not an observed production incident. Component ownership means code responsibility, not a real department. Checks are read-only.
