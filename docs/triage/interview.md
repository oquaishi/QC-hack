# Explain the project using verified evidence

## A short project story

CreditMaxx began as a team hackathon card-optimization demo. This extension adds
an internal troubleshooting assistant for the same application's features. A
synthetic support report goes through PostgreSQL runbook search, Gemini
assessment, server-side validation, and atomic ticket/result storage. The
response names a component and first read-only check with evidence, or requests
human review. It never charges a card or executes the diagnostic check.

The first eight-case live held-out evaluation found the expected guide for 5/5
supported reports, successfully routed 2/5, and correctly handed off 3/3
unsupported reports. Three Gemini requests returned 503. Manual assistant
review found 1/2 returned checks fully applicable. These counts demonstrate a
prototype's behavior and limitations, not customer impact or production accuracy.

## Explain the choices

**Why integrate with CreditMaxx?** The runbooks refer to actual code paths for
transactions, recommendations, scan parsing, store detection, and reward math.
That makes each suggested investigation traceable. The incidents are authored
synthetic examples, not claims that those bugs happened to real users.

**Why PostgreSQL search first?** The corpus has only six guides and tickets
already need persistence. Weighted full-text search is simple to inspect.
It retrieved expected guides in this small set but missed a separate paraphrase
probe, so a new measured retrieval experiment would be needed before adding
embeddings. Search success is not proof of a correct diagnosis.

**How do you constrain the model?** It selects known section/component/check
IDs and quotes the report. The server validates those choices, returns canonical
wording, and rejects arbitrary model-written action fields. A real but irrelevant
guide can still pass, which is why manual applicability review matters.

**What fails, and how?** Provider errors/timeouts produce action-free human-review
results. A database failure returns 503 instead of claiming a saved ticket.
The evaluation keeps provider failures in its denominators instead of counting
all human-review outputs as successful handoffs.

**What did Docker and CI add?** A fresh clone can build the backend, start its
own PostgreSQL and SQLite volumes, migrate/seed repeatedly, submit two labeled
fake-provider examples, and reload them after restart. GitHub Actions verifies
backend tests, frontend tests/build, focused browser behavior, and the Docker
HTTP cycle. This is CI and a reproducible local demo, not a triage deployment.

**What would you improve next?** The observed 503 failures justify investigating
bounded retry behavior in a new experiment. H04 shows that the location check
should branch when browser permission denial prevents any server request.
D06 shows a supported rewards question incorrectly treated as out of scope.
Preserve the baseline and use new unseen cases after tuning.

## Credit and personal understanding

The repository README records the original five-person team and ownership.
Preserve that attribution. Codex generated this extension's implementation,
tests, workflow, and documentation under Omar's direction and ran the reported
verification. Phase 4 included an agent review; Phase 5 citation review was by
the assistant. Neither is an independent human validation.

Omar's own walkthrough remains pending. Before saying “I understand this code,”
complete [the practice guide](walkthrough.md) and explain one success and one
failure with the repository closed. Add personal decisions and reviewed code
only after actually doing that work; do not present this assistant-written
document as an account of a completed personal review.

## Demo outline

1. Show CreditMaxx and label the incident synthetic.
2. Submit the scan-timeout example, identify provider mode, and open its citation.
3. Submit the bank-charge complaint and explain why it needs human review.
4. Show the [evaluation](evaluation.md), including the 503 failures and partial
   check, then the [draft PR](https://github.com/oquaishi/QC-hack/pull/1) and
   [verified CI run](https://github.com/oquaishi/QC-hack/actions/runs/48082710414).

Use [fresh-start commands](fresh-start.md) for a repeatable fake demo. Live
Gemini behavior is separately recorded in the evaluation artifacts. No video
recording, production deployment, image publishing, adoption, or time savings
is claimed by these documents.
