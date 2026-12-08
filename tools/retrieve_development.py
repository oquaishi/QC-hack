"""Record development-only retrieval, without submitting tickets or calling an LLM.

Run with TRIAGE_DATABASE_URL set. The output file must not already exist.
This is a search diagnostic, not the Phase 5 end-to-end evaluation.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from config import settings
from triage.store import SEARCH_VERSION, Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/triage/phase3-development.json")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; choose a new experiment path")
    if not settings.triage_database_url:
        parser.error("Set TRIAGE_DATABASE_URL")
    fixture_dir = ROOT / "docs/triage/fixtures"
    inputs = json.loads((fixture_dir / "development.inputs.json").read_text())
    store = Store(settings.triage_database_url)
    predictions = []
    for incident in inputs:
        start = perf_counter()
        # No labels, IDs, or rationales enter the retrieval query.
        results = store.search(f"{incident['title']} {incident['description']}")
        predictions.append({"id": incident["id"], "input": incident,
                            "latency_ms": round((perf_counter() - start) * 1000, 3),
                            "results": [r.model_dump() for r in results]})
    labels = {r["id"]: r for r in json.loads((fixture_dir / "development.labels.json").read_text())}
    hits = 0
    for prediction in predictions:
        expected = labels[prediction["id"]]
        prediction["expected"] = expected
        supported = expected["disposition"] == "recommended"
        hit = bool(set(expected["acceptable_section_ids"]) & {r["section_id"] for r in prediction["results"]})
        prediction["retrieval_hit_at_3"] = hit if supported else None
        hits += int(supported and hit)
    sources = [ROOT / "backend/triage/store.py", ROOT / "backend/triage/002_search.sql",
               *sorted((ROOT / "docs/triage/runbooks").glob("*.md"))]
    fingerprints = {p.relative_to(ROOT).as_posix(): hashlib.sha256(
        p.read_text(encoding="utf-8").encode()).hexdigest() for p in sources}
    output = {"recorded_at": datetime.now(timezone.utc).isoformat(), "split": "development",
              "dataset": "synthetic", "provider": "none", "search_version": SEARCH_VERSION,
              "source_sha256": fingerprints,
              "retrieval_hit_at_3": {"hits": hits, "supported_cases": 8},
              "note": "Search only; retrieved candidates are not recommendations. Held-out data was not evaluated.",
              "cases": predictions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output_file:
        json.dump(output, output_file, indent=2)
        output_file.write("\n")
    print(f"Development retrieval hit@3: {hits}/8 supported cases. Saved {args.output}")


if __name__ == "__main__":
    main()
