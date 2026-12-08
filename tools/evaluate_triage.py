"""Evaluate one frozen synthetic split; preserve every attempt under a new directory.

Uses the production retrieval/provider/validation path without creating support
tickets. Labels are joined only after predictions. No automatic experiment retry.
"""

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from config import settings
from schemas import TriageRequest, TriageRunbook
from triage.cli import load_runbooks
from triage.providers import FakeProvider, GeminiProvider, PROMPT_VERSION, SYSTEM_PROMPT, Proposal
from triage.service import generate_result
from triage.store import SEARCH_VERSION, Store

HANDOFF_REASONS = {"no_evidence", "insufficient_evidence", "conflicting_evidence", "out_of_scope"}
PROVIDER_FAILURES = {"provider_error", "provider_timeout", "provider_not_configured"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_new(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=True)
        handle.write("\n")


def score(cases):
    supported = [c for c in cases if c["expected"]["disposition"] == "recommended"]
    review = [c for c in cases if c["expected"]["disposition"] == "needs_review"]
    def prediction(c):
        return c.get("prediction") or {}
    return {
        "retrieval_hit_at_3": {"count": sum(bool(set(c["expected"]["acceptable_section_ids"]) &
            {e["section_id"] for e in c["retrieved"][:3]}) for c in supported), "total": len(supported)},
        "correct_component_routing": {"count": sum(prediction(c).get("disposition") == "recommended" and
            prediction(c).get("component") == c["expected"]["component"] for c in supported), "total": len(supported)},
        "correct_handoff": {"count": sum(prediction(c).get("disposition") == "needs_review" and
            prediction(c).get("reason_code") in HANDOFF_REASONS for c in review), "total": len(review)},
        "provider_failures": {"count": sum(prediction(c).get("reason_code") in PROVIDER_FAILURES for c in cases),
            "total": len(cases), "categories": dict(Counter(prediction(c).get("reason_code") for c in cases
                if prediction(c).get("reason_code") in PROVIDER_FAILURES))},
        "invalid_outputs": sum(prediction(c).get("reason_code") == "invalid_model_output" for c in cases),
        "database_failures": sum(c.get("error") == "database_error" for c in cases),
        "citation_support": {"status": "manual_review_pending", "count": None,
            "total": sum(prediction(c).get("disposition") == "recommended" for c in cases)},
    }


class RecordingProvider:
    def __init__(self, provider):
        self.inner = provider
        self.name, self.model = provider.name, provider.model
        self.called = False
        self.raw = None
        self.error_type = None
        self.status_code = None

    async def generate(self, incident, evidence):
        self.called = True
        try:
            self.raw = await self.inner.generate(incident, evidence)
            return self.raw
        except Exception as exc:
            self.error_type = type(exc).__name__
            code = getattr(exc, "code", None)
            self.status_code = code if isinstance(code, int) else None
            raise


async def predict_case(item, provider, store, timeout_s):
    # Construct a fresh request with only the two allowed fields. IDs and labels
    # cannot be passed through even if an evaluator record contains extra fields.
    incident = TriageRequest(title=item["title"], description=item["description"])
    recording = RecordingProvider(provider)
    case = {"id": item["id"], "input": incident.model_dump(), "retrieved": [],
            "prediction": None, "error": None, "cited_check_ids": [], "persisted": False}
    start = perf_counter()
    try:
        evidence = store.search(f"{incident.title} {incident.description}")
        case["retrieved"] = [e.model_dump() for e in evidence]
        result = await generate_result(incident, evidence, recording, timeout_s)
        case["prediction"] = result.model_dump(mode="json")
        ids = {c.section_id for c in result.citations}
        case["cited_check_ids"] = [e.check_id for e in evidence if e.section_id in ids]
    except psycopg.Error:
        case["error"] = "database_error"
    case.update(latency_ms=round((perf_counter() - start) * 1000, 3),
                provider_called=recording.called, raw_provider_response=recording.raw,
                provider_error_type=recording.error_type, provider_status_code=recording.status_code)
    return case


def freeze_config(provider, store):
    books = [TriageRunbook(**b).model_dump() for b in load_runbooks()]
    with store.connect() as connection:
        ids = [r["section_id"] for r in connection.execute(
            "SELECT section_id FROM triage_sections ORDER BY section_id").fetchall()]
    if ids != sorted(b["section_id"] for b in books):
        raise ValueError("Database corpus differs from the six source guides; seed before evaluation")
    for book in books:
        current = store.runbook(book["section_id"])
        if current is None or current.model_dump() != book:
            raise ValueError("Database runbook differs from source; seed before evaluation")
    sources = [ROOT / name for name in (
        "backend/triage/providers.py", "backend/triage/service.py", "backend/triage/store.py",
        "backend/triage/002_search.sql", "backend/schemas.py", "backend/requirements.lock",
        "tools/evaluate_triage.py")]
    sources += sorted((ROOT / "docs/triage/runbooks").glob("*.md"))
    return {"provider": provider.name, "model": provider.model, "prompt_version": PROMPT_VERSION,
            "system_prompt": SYSTEM_PROMPT, "proposal_schema": Proposal.model_json_schema(),
            "temperature": 0, "max_output_tokens": 1200, "timeout_s": settings.gemini_timeout_s,
            "search_version": SEARCH_VERSION, "runbooks": books,
            "source_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(
                p.read_text(encoding="utf-8").encode()).hexdigest() for p in sources}}


async def evaluate(args):
    if not settings.triage_database_url:
        raise ValueError("Set TRIAGE_DATABASE_URL")
    if args.provider == "gemini" and not settings.gemini_api_key:
        raise ValueError("Live evaluation pending: configure a local Gemini key")
    provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model) if args.provider == "gemini" else FakeProvider()
    store = Store(settings.triage_database_url)
    config = freeze_config(provider, store)
    if args.split == "held_out" and not args.freeze_from:
        raise ValueError("Held-out evaluation requires --freeze-from a completed development experiment")
    if args.freeze_from:
        previous = read_json(args.freeze_from / "manifest.json")
        completed = read_json(args.freeze_from / "results.json")
        if previous["split"] != "development" or completed["split"] != "development":
            raise ValueError("Freeze source must be a completed development experiment")
        if previous["configuration"] != config:
            raise ValueError("Frozen configuration changed; run a new development experiment first")
    fixtures = ROOT / "docs/triage/fixtures"
    manifest = read_json(fixtures / "manifest.json")
    # Validate canonical hashes before any calls. Labels are never supplied to
    # predict_case, retrieval, or the provider; scoring is a separate later join.
    for kind in ("inputs", "labels"):
        name = f"{args.split}.{kind}.json"
        if digest(read_json(fixtures / name)) != manifest["files"][name]:
            raise ValueError("Frozen fixture hash mismatch")
    inputs = read_json(fixtures / f"{args.split}.inputs.json")
    args.output.mkdir(parents=True, exist_ok=False)
    metadata = {"recorded_at": datetime.now(timezone.utc).isoformat(), "split": args.split,
                "dataset": "synthetic", "provider": provider.name, "model": provider.model,
                "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()),
                "configuration": config, "configuration_sha256": digest(config),
                "fixture_sha256": manifest["files"], "expected_case_count": len(inputs),
                "freeze_from": args.freeze_from.as_posix() if args.freeze_from else None,
                "note": "One logical provider attempt per case; no runner retries. SDK transport policy applies. No support tickets saved."}
    write_new(args.output / "manifest.json", metadata)
    cases = []
    with (args.output / "predictions.jsonl").open("x", encoding="utf-8") as journal:
        for item in inputs:
            case = await predict_case(item, provider, store, settings.gemini_timeout_s)
            journal.write(json.dumps(case, ensure_ascii=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
            cases.append(case)
            print(f"{item['id']}: {case['error'] or case['prediction']['reason_code']}", flush=True)
    labels = {row["id"]: row for row in read_json(fixtures / f"{args.split}.labels.json")}
    if set(labels) != {c["id"] for c in cases}:
        raise ValueError("Label/input IDs differ; raw predictions retained")
    for case in cases:
        case["expected"] = labels[case["id"]]
    report = {"split": args.split, "provider": provider.name, "model": provider.model,
              "configuration_sha256": digest(config), "metrics": score(cases), "cases": cases}
    write_new(args.output / "results.json", report)
    print(json.dumps(report["metrics"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", required=True, choices=["development", "held_out"])
    parser.add_argument("--provider", required=True, choices=["gemini", "fake"])
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--freeze-from", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; choose a new experiment directory")
    try:
        asyncio.run(evaluate(args))
    except (ValueError, FileExistsError) as exc:
        parser.exit(2, f"Evaluation stopped: {exc}\n")
    except psycopg.Error:
        parser.exit(2, "Evaluation stopped: database unavailable; no connection details logged\n")


if __name__ == "__main__":
    main()
