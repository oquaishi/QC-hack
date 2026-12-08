"""Exercise an explicitly fake local demo through HTTP; no Gemini key needed.

Use --verify-existing REPORT after a restart to recheck the same saved tickets.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import Request, urlopen

CASES = [
    {"title": "Cart scan timeout", "description": "Synthetic screenshot upload returned source=sample, is_sample=true, with a Gemini timeout warning: Gemini took too long to answer."},
    {"title": "Charged twice", "description": "My bank statement has two card charges. I do not have any CreditMaxx simulated purchase IDs."},
]


def request(base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return response.status, json.load(response)


def verify(base, result):
    status, saved = request(base, "/api/triage/tickets/" + result["ticket_id"])
    assert status == 200 and saved == result, "Saved result differs"
    for citation in result["citations"]:
        assert citation["url"] == "/api/triage/runbooks/" + citation["section_id"]
        status, guide = request(base, citation["url"])
        assert status == 200 and guide["excerpt"] == citation["excerpt"]
        assert guide["first_check"] == result["first_check"]
        assert guide["component"] == result["component"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify-existing", type=Path)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    if args.output and args.output.exists():
        parser.error("Output exists; choose a new filename")
    _, health = request(base, "/api/triage/health")
    assert health == {"status": "ok", "database_ready": True, "provider": "fake", "provider_configured": True}, health
    if args.verify_existing:
        report = json.loads(args.verify_existing.read_text(encoding="utf-8"))
        assert report["provider"] == "fake" and len(report["cases"]) == 2
        for case in report["cases"]:
            verify(base, case["response"])
        print("Both original tickets and canonical citations survived restart.")
        return
    report = {"recorded_at": datetime.now(timezone.utc).isoformat(), "provider": "fake", "health": health, "cases": []}
    for incident in CASES:
        status, result = request(base, "/api/triage", incident)
        assert status == 201 and result["provider"] == "fake"
        verify(base, result)
        report["cases"].append({"request": incident, "response": result})
    supported, handoff = [c["response"] for c in report["cases"]]
    assert supported["disposition"] == "recommended" and supported["component"] == "cart_scan"
    assert supported["citations"][0]["section_id"] == "CMX-SCAN-001"
    assert handoff["disposition"] == "needs_review" and handoff["reason_code"] == "insufficient_evidence"
    assert handoff["component"] is None and handoff["first_check"] is None and handoff["citations"] == []
    report["passed"] = True
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print("Fake HTTP demo passed: recommendation, handoff, persistence, canonical citations.")


if __name__ == "__main__":
    main()
