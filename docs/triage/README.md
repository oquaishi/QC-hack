# CreditMaxx triage: Phases 1–6

This is an opt-in internal support extension. The API retrieves runbook evidence,
asks the explicitly configured provider to assess it, validates the selected
guide/check, and persists a recommendation or human-review result. Search also
exposes candidate evidence through a separate endpoint and CLI. Existing
CreditMaxx behavior is preserved when the feature is disabled. See
[setup and demo commands](setup.md).
All incidents below are synthetic; none establishes an observed production bug.

## Runbooks

| Section | Component | Guide |
|---|---|---|
| CMX-TXN-001 | transactions | [Missing purchase](runbooks/missing-purchase.md) |
| CMX-TXN-002 | transactions | [Duplicate records](runbooks/duplicate-purchase.md) |
| CMX-REC-001 | recommendations | [Unsupported card](runbooks/unsupported-card.md) |
| CMX-SCAN-001 | cart_scan | [Cart scan](runbooks/cart-scan.md) |
| CMX-LOC-001 | store_detection | [Store detection](runbooks/store-detection.md) |
| CMX-REW-001 | rewards | [Reward calculation](runbooks/reward-estimate.md) |

Each Markdown document contains one JSON metadata block and one section with
applicability conditions, an exact evidence passage, a canonical read-only check,
and a boundary for human review. A component means a code responsibility, not an
invented department. Metadata references source paths and anchors at revision
`bde25a4e02dad19bf6321f7cf337c9d1d25bb5cf`.

## Validate from the repository root

```powershell
.\backend\.venv\Scripts\python.exe tools/validate_triage.py
.\backend\.venv\Scripts\python.exe -m unittest discover -s tools/tests -v
```

Both commands use the standard library; on other platforms use `python` from
your Python environment. Neither command starts the application, calls a model,
or touches the demo database. Tests mutate temporary copies only.

## Frozen evaluation split

| Split | Recommended | Needs review | Total |
|---|---:|---:|---:|
| Development | 8 | 4 | 12 |
| Held-out | 5 | 3 | 8 |

`fixtures/*.inputs.json` contains only incident ID, title, and description.
`fixtures/*.labels.json` contains expected answers and adjudication rationales.
The later evaluation runner may join them for scoring, but retrieval and the
provider must receive only title/description. Fixture IDs are bookkeeping, not
model features. Do not use held-out cases for prompt or retrieval tuning.

`fixtures/manifest.json` freezes all four files using SHA-256 of canonical JSON
(sorted keys, compact separators, ASCII escaping, UTF-8). Whitespace and Git
line-ending conversions do not change the digest; content/order changes do.
The validator never rewrites this manifest. A deliberate dataset revision must
be a new version/experiment retaining the old baseline and recording its reason.
Hashes detect accidental drift; they do not prevent someone editing both data
and manifest, so Git review remains part of the freeze procedure.

The validator checks normalized exact duplicate incident descriptions, including
across splits. It does not prove semantic independence. The authored cases were
reviewed for overlapping wording and deliberately vary symptoms within the same
six-topic domain. Repeated topics are expected. The small synthetic sample is
not a claim of real-world reliability.

## Demo pair (development cases only)

Use D01 from `fixtures/development.inputs.json`: an uploaded cart returns a
sample with the explicit timeout warning. Expected evidence: `CMX-SCAN-001`,
component `cart_scan`, check `CHECK-SCAN-RESPONSE`.

Use D09 from that same input file: a real bank double-charge complaint with no
simulated transaction evidence. Expected: `needs_review`, no component/check.

Phase 4's separate two-case synthetic smoke checks demonstrate this
supported/handoff distinction with live Gemini. Their exact requests, raw
proposals, citations, and persisted outputs are linked in [Phase 4](phases/04.md).
Default provider mode `none` returns review; `fake` is a labeled scripted demo.

## What comes next

Phase 2 added transactional persistence while preserving SQLite demo behavior.
Phase 3 added lexical search: acceptable evidence was in the top three for 8/8
supported development cases. This is a synthetic development retrieval result,
not held-out evaluation or model accuracy. False-positive matches and a paraphrase
miss are recorded in [Phase 3](phases/03.md). Phase 4 adds validated model output
and passed two live smoke cases. An earlier model-availability failure and a
provider error are retained alongside the successful runs. Phase 5 measured
the first live held-out baseline: 5/5 retrieval, 2/5 routing, 3/3 correct handoff,
and 3/8 provider failures. Full-check citation support was 1/2 on assistant
manual review. See [evaluation](evaluation.md) for all cases and limitations.
Phase 6 adds a verified [fresh-clone demo](fresh-start.md),
[architecture](architecture.md), [interview notes](interview.md), and green
GitHub CI in the [draft PR](https://github.com/oquaishi/QC-hack/pull/1).
Omar's personal walkthrough remains pending in the [practice guide](walkthrough.md).

See [the full plan](../../MVP_PLAN.md) and [Phase 1 evidence](phases/01.md).
See also [Phase 2 evidence](phases/02.md).
See [Phase 3 evidence](phases/03.md) for retrieval results and limitations.
See [Phase 4 evidence](phases/04.md) for live generation and failure handling.
See [Phase 5 evidence](phases/05.md) for evaluation and the review record.
See [Phase 6 evidence](phases/06.md) for fresh-checkout and CI results.
