# Follow one incident through CreditMaxx triage

This is a practice guide, not a record that Omar has completed a code review.
On December 8, Omar said he did not yet know this flow. His independent
walkthrough remains pending; the explanation below was supplied by the assistant.

Use the synthetic cart-scan timeout example. The image upload returned a sample
cart and a warning saying Gemini took too long to answer.

1. **Receive the report.** `POST /api/triage` in `backend/routers/triage.py`
   accepts a title and description. The schema rejects blank or oversized text.
   Think of this as the support desk receiving a short problem report.
2. **Find possible guides.** `Store.search` in `backend/triage/store.py` asks
   PostgreSQL to match the report's words against the troubleshooting guides.
   It returns at most three candidates. This is a bookshelf search, not a
   diagnosis: a shared word does not establish that a guide applies.
3. **Assess the evidence.** `generate_result` in `backend/triage/service.py`
   sends the report and those candidates to the selected provider. Gemini
   chooses a guide and check ID, or says the evidence is insufficient or outside
   the app's scope. It never receives the evaluation's expected answer.
4. **Check the answer.** `validate_proposal` in that same file verifies the
   selected section was retrieved, the component and check belong to it, and the
   quoted symptom occurs in the report. It copies the official wording from
   the guide. The AI does not write or execute a new command.
5. **Save the result.** `Store.create` writes the incident and result together
   in PostgreSQL. If saving fails, the API returns an error instead of claiming
   a ticket was saved. Otherwise it returns the ticket ID and recommendation
   or human-review response.

For the timeout, the first check is to inspect the captured request flag and
response status, source, sample flag, and warning. The system suggests where
to look; it has not repaired the upload or performed that inspection.

A real citation can still be irrelevant. A guide explaining duplicate saved
records inside CreditMaxx does not explain duplicate charges on a bank statement.
CreditMaxx simulates purchases. Structural checks confirm that a guide exists
and its wording is genuine; they do not prove that its diagnosis fits the report.

## Practice with the repository open

Find each function above. Then explain, without reading this paragraph:

- What information does Gemini receive, and what information is withheld?
- Why does search return candidates instead of declaring the first match correct?
- What happens when Gemini times out? What changes if the database fails?
- Why can the duplicate-record guide be a valid citation but a wrong diagnosis?

## Omar's own walkthrough

Pending. Record Omar's explanation and any corrections after he tries the flow.
Do not present the assistant-written explanation as his personal review.
