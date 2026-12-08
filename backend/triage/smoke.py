"""Explicit two-case smoke check, saving raw synthetic proposals separately from results.

python -m triage.smoke --provider gemini --output ../docs/triage/phase4-live.json
Requires a seeded TRIAGE_DATABASE_URL. Never reads held-out cases.
"""

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

import psycopg

from config import settings
from schemas import TriageRequest
from triage.providers import FakeProvider, GeminiProvider
from triage.service import generate_result
from triage.store import Store

CASES = [
    TriageRequest(title="Cart scan timeout", description=(
        "Synthetic screenshot upload returned source=sample, is_sample=true, "
        "with a Gemini timeout warning: Gemini took too long to answer.")),
    TriageRequest(title="Charged twice", description=(
        "My bank statement has two card charges. I do not have any CreditMaxx simulated purchase IDs.")),
]


class RecordingProvider:
    def __init__(self, inner):
        self.inner = inner
        self.name, self.model = inner.name, inner.model
        self.raw = None

    async def generate(self, incident, evidence):
        self.raw = await self.inner.generate(incident, evidence)
        return self.raw


async def run(provider, store):
    outcomes = []
    for incident in CASES:
        evidence = store.search(f"{incident.title} {incident.description}")
        recording = RecordingProvider(provider)
        response = await generate_result(incident, evidence, recording, settings.gemini_timeout_s)
        store.create(incident, response)
        assert store.result(response.ticket_id) == response
        outcomes.append({"request": incident.model_dump(),
                         "retrieved_sections": [e.section_id for e in evidence],
                         "raw_provider_response": recording.raw,
                         "response": response.model_dump(mode="json")})
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["gemini", "fake"], default="gemini")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; use a new experiment filename")
    if not settings.triage_database_url:
        parser.error("Set TRIAGE_DATABASE_URL")
    if args.provider == "gemini" and not settings.gemini_api_key:
        parser.exit(2, "LIVE CHECK PENDING: set GEMINI_API_KEY in backend/.env; no model was called.\n")
    provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model) if args.provider == "gemini" else FakeProvider()
    try:
        outcomes = asyncio.run(run(provider, Store(settings.triage_database_url)))
    except psycopg.Error:
        parser.exit(1, "Database check failed; verify configuration and migrate/seed first.\n")
    passed = (outcomes[0]["response"]["disposition"] == "recommended"
              and outcomes[0]["response"]["component"] == "cart_scan"
              and outcomes[1]["response"]["reason_code"] in {"out_of_scope", "insufficient_evidence", "no_evidence"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({"recorded_at": datetime.now(timezone.utc).isoformat(),
                   "provider": provider.name, "model": provider.model, "passed": passed,
                   "scope": "Two synthetic demo cases, not held-out evaluation", "cases": outcomes}, handle, indent=2)
        handle.write("\n")
    print(f"{provider.name} smoke {'passed' if passed else 'FAILED'}; saved {args.output}")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
