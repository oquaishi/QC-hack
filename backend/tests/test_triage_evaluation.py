"""Evaluation checks focus on leakage, denominators, and preserving failed runs."""

import asyncio
import importlib.util
from pathlib import Path

import psycopg
import pytest

from schemas import TriageEvidence

spec = importlib.util.spec_from_file_location("evaluate_triage", Path(__file__).resolve().parents[2] / "tools/evaluate_triage.py")
evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluation)


def case(disposition, prediction, retrieved=None, error=None):
    return {"expected": {"disposition": disposition, "component": "cart_scan" if disposition == "recommended" else None,
                         "acceptable_section_ids": ["SCAN"] if disposition == "recommended" else []},
            "prediction": prediction, "retrieved": retrieved or [], "error": error}


def test_metrics_keep_failures_in_denominators_and_do_not_credit_technical_handoffs():
    cases = [
        case("recommended", {"disposition": "recommended", "component": "cart_scan", "reason_code": "supported"}, [{"section_id": "SCAN"}]),
        case("recommended", {"disposition": "needs_review", "reason_code": "provider_timeout"}, [{"section_id": "SCAN"}]),
        case("recommended", None, error="database_error"),
        case("needs_review", {"disposition": "needs_review", "reason_code": "out_of_scope"}),
        case("needs_review", {"disposition": "needs_review", "reason_code": "provider_error"}),
        case("needs_review", {"disposition": "needs_review", "reason_code": "invalid_model_output"}),
    ]
    result = evaluation.score(cases)
    assert result["retrieval_hit_at_3"] == {"count": 2, "total": 3}
    assert result["correct_component_routing"] == {"count": 1, "total": 3}
    assert result["correct_handoff"] == {"count": 1, "total": 3}
    assert result["provider_failures"]["count"] == 2
    assert result["provider_failures"]["total"] == 6
    assert result["database_failures"] == result["invalid_outputs"] == 1
    assert result["citation_support"] == {"status": "manual_review_pending", "count": None, "total": 1}


def test_labels_and_ids_never_reach_retrieval_or_provider():
    observed = {}
    evidence = TriageEvidence(section_id="SCAN", component="cart_scan", check_id="CHECK",
        excerpt="Sample scan guide", first_check="Inspect response", symptom="timeout",
        applies_when="captured timeout", review_boundary="missing details", score=1, url="/guide")

    class Store:
        def search(self, query):
            observed["query"] = query
            return [evidence]

    class Provider:
        name, model = "fake", "leakage-test"

        async def generate(self, incident, guides):
            observed["incident"] = incident.model_dump()
            return '{"assessment":"insufficient_evidence","component":null,"section_ids":[],"check_id":null,"incident_quote":""}'

    result = asyncio.run(evaluation.predict_case({"id": "SECRET_LABEL_ID", "title": "Scan", "description": "A synthetic timeout",
        "expected": "SECRET_EXPECTED_ANSWER"}, Provider(), Store(), 1))
    assert observed == {"query": "Scan A synthetic timeout", "incident": {"title": "Scan", "description": "A synthetic timeout"}}
    assert result["provider_called"] and result["persisted"] is False
    assert result["prediction"]["reason_code"] == "insufficient_evidence"


def test_database_failure_is_retained_without_sensitive_details():
    class Store:
        def search(self, query):
            raise psycopg.OperationalError("SECRET_DSN")
    result = asyncio.run(evaluation.predict_case({"id": "X", "title": "Scan", "description": "Failure"},
        evaluation.FakeProvider(), Store(), 1))
    assert result["error"] == "database_error"
    assert result["prediction"] is None and result["provider_called"] is False
    assert "SECRET_DSN" not in str(result)


def test_artifacts_refuse_overwrite(tmp_path):
    path = tmp_path / "result.json"
    evaluation.write_new(path, {"failed": True})
    with pytest.raises(FileExistsError):
        evaluation.write_new(path, {"failed": False})
    assert evaluation.read_json(path) == {"failed": True}
