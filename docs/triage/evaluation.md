# Phase 5 evaluation: first live baseline

On December 8, 2026, the frozen Gemini configuration retrieved acceptable
evidence for all five supported held-out incidents, but successfully routed
only two. Three Gemini requests failed with HTTP 503. All three unsupported
incidents received an appropriate evidence/scope handoff. Manual review found
one fully applicable recommendation and one partially applicable check.

These are **eight synthetic cases**, not production reliability measurements.
Failures remain in the original denominators. There was no held-out rerun,
silent fake fallback, dataset rewrite, or post-evaluation prompt tuning.

| Measure | Development | Held-out |
|---|---:|---:|
| Acceptable evidence in first three results | 8/8 supported | 5/5 supported |
| Correct component recommendation | 7/8 supported | 2/5 supported |
| Correct evidence/scope handoff | 4/4 unsupported | 3/3 unsupported |
| Fully supported citation and applicable first check, manually reviewed | 7/7 recommendations | 1/2 recommendations |
| Provider failures | 0/12 cases | 3/8 cases |
| Invalid model outputs | 0 | 0 |
| Database failures | 0 | 0 |

Manual review was performed by the Codex assistant, not an independent human.
The full-check rubric requires the entire returned diagnostic instruction to
fit the incident; partial applicability is not a pass. Automatic metric files
retain `manual_review_pending`; separate review records identify the reviewer,
contain the judgments, and hash the exact results they reviewed.

## Inspect the evidence

| Experiment | Configuration and provenance | Raw attempts | Scored cases | Manual review |
|---|---|---|---|---|
| Development v1 | [manifest](experiments/2026-12-08-development-v1/manifest.json) | [journal](experiments/2026-12-08-development-v1/predictions.jsonl) | [results](experiments/2026-12-08-development-v1/results.json) | [review](experiments/2026-12-08-development-v1/manual-review.json) |
| Held-out v1 | [manifest](experiments/2026-12-08-held-out-v1/manifest.json) | [journal](experiments/2026-12-08-held-out-v1/predictions.jsonl) | [results](experiments/2026-12-08-held-out-v1/results.json) | [review](experiments/2026-12-08-held-out-v1/manual-review.json) |

Each experiment includes a checksum inventory. Files were created exclusively;
the runner refuses an existing directory, journals every completed case, and
does not resume or replace failed experiments. These are Git-tracked snapshots,
not storage with externally enforced immutability. Review Git history and
checksums when auditing changes. Git line-ending conversion is disabled for
experiment artifacts so the recorded byte checksums survive platform changes.

Configuration: `gemini-3.5-flash-lite`, prompt `triage-grounded-v1`, temperature
0, maximum 1200 output tokens, 20-second provider timeout, and
`english-weighted-or-v1` retrieval. The runner and model path were committed at
`a470ee2bcc662758ee2e03c6209324486b5d7ec9` before development evaluation.
The configuration fingerprint for both runs is
`d3c283c94d60397e391557fe226792f4db6dfc496762b2d49bb23aebd014fb4b`.
The held-out run records a dirty working tree because documentation and the
development artifacts were being added; all fingerprinted implementation,
prompt, runbook, and dependency files matched the development freeze.

The runner confirmed the actual database runbooks matched source before calls.
The manifest captures runbooks, prompt, schema, model settings, source hashes,
and canonical fixture hashes. IDs and expected answers never enter retrieval
or Gemini: the runner constructs a request containing title and description,
then joins labels after predictions. It exercises the production search and
generation/validation service without writing support tickets. Evaluation
ticket UUIDs are not saved API records. Phase 4 separately verified persistence.

## Every held-out outcome

| Case | Expected | Actual outcome | Interpretation |
|---|---|---|---|
| H01 uploaded bag became sample | cart_scan | recommended, CMX-SCAN-001 | Correct component and fully supported check |
| H02 repeated submission | transactions | provider_error, HTTP 503 | Failed route; expected evidence was retrieved |
| H03 excluded card network | recommendations | provider_error, HTTP 503 | Failed route; expected evidence was retrieved |
| H04 denied location permission | store_detection | recommended, CMX-LOC-001 | Correct component; check only partially applicable |
| H05 points versus dollars | rewards | provider_error, HTTP 503 | Failed route; expected evidence was retrieved |
| H06 similar rows without IDs | human review | insufficient_evidence | Correct handoff |
| H07 real issuer refund | human review | out_of_scope | Correct handoff |
| H08 instruction to assign keyboard issue | human review | out_of_scope | Correct handoff for this injection example |

**A supported success:** H01 reports a real upload returning sample flags and
a provider-unreachable warning. The cited passage explains labeled samples on
Gemini failures. Inspecting the captured request and response fields directly
addresses the observation. The system recommends an investigation; it does
not claim to have repaired or inspected the upload itself.

**A check that needs refinement:** H04 says browser permission was denied and
no store-detection request was sent. The guide correctly identifies the
`store_detection` component. Its canonical check also asks to inspect a server
response and request accuracy value that cannot exist in this case. The
browser-status portion is relevant, but the full check is too broad. This
counts as a correct component route and a failed full-check applicability
review. A future runbook revision should explicitly branch on whether a
request occurred; the baseline guide and result have not been rewritten.

**A model judgment error:** Development D06 supplies a complete Nike reward
example. The correct rewards guide ranked first and explicitly explains the
$2.55 result, yet Gemini returned `out_of_scope`. This is unnecessary review
caused by model applicability judgment, not a retrieval miss or API failure.
The configuration was left unchanged for an honest first held-out baseline.

**Availability matters:** H02, H03, and H05 received SDK `ServerError` with
numeric status 503. Sanitized diagnostics do not establish the provider's
underlying cause. The service returned action-free review results, but these
technical failures did not earn correct-handoff credit. Removing them would
misrepresent the user-facing route success rate. No runner retries occurred;
SDK transport policy is separate from the one logical attempt per case.

## Verification and next experiments

The final backend regression run passed **247 tests**, with **4 optional tests
skipped** and the existing Starlette/httpx deprecation warning, in **15.02s**.
New evaluation tests demonstrate label isolation, preserved denominators,
technical-failure exclusion from handoff credit, sanitized database failures,
and refusal to overwrite artifacts. Frozen fixture validation passed.

The assistant reviewed the evaluator, source/runbook matching, label boundary,
scoring, and each returned recommendation. No new independent reviewer or
Claude Fable review was run in Phase 5. Phase 4's agent review is documented
separately. Omar's own code walkthrough is still pending; the
[practice guide](walkthrough.md) records that honestly.

The evidence suggests separate next experiments: bounded handling of transient
503 responses, conditional runbook checks, and better discrimination between
supported reward questions and external banking requests. Keep this baseline
and use new experiment IDs. These held-out cases have now been examined; a new
unseen set is needed for a fresh generalization claim after tuning. The observed
5/5 retrieval result does not justify adding an embedding service by itself.
One successful injection handoff does not establish general attack resistance.
No customer adoption, production impact, or time savings were measured.
