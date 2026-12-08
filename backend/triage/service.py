"""Conservative grounding checks; semantic applicability still needs evaluation."""

import asyncio
import logging
from uuid import uuid4

from pydantic import ValidationError

from schemas import TriageCitation, TriageEvidence, TriageRequest, TriageResponse
from triage.providers import PROMPT_VERSION, Proposal, Provider, ProviderUnavailable

log = logging.getLogger("uvicorn.error")
REASONS = {
    "no_evidence": "No runbook evidence matched. A human must review this incident.",
    "insufficient_evidence": "The incident lacks enough supporting evidence. A human must review it.",
    "conflicting_evidence": "The evidence leaves conflicting explanations unresolved. A human must review it.",
    "out_of_scope": "This report is outside the supported CreditMaxx runbooks. A human must review it.",
    "invalid_model_output": "The proposed answer failed grounding checks. A human must review this incident.",
    "provider_not_configured": "The triage model is not configured. A human must review this incident.",
    "provider_timeout": "The triage model timed out. A human must review this incident.",
    "provider_error": "The triage model request failed. A human must review this incident.",
}


def review(code: str, provider: Provider) -> TriageResponse:
    return TriageResponse(ticket_id=uuid4(), disposition="needs_review", component=None,
                          first_check=None, citations=[], reason=REASONS[code], reason_code=code,
                          provider=provider.name, model=provider.model, prompt_version=PROMPT_VERSION)


def validate_proposal(raw: str, incident: TriageRequest, evidence: list[TriageEvidence],
                      provider: Provider) -> TriageResponse:
    proposal = Proposal.model_validate_json(raw)
    if proposal.assessment != "supported":
        if proposal.component is not None or proposal.check_id is not None or proposal.section_ids or proposal.incident_quote:
            raise ValueError("Review proposal included actionable fields")
        return review(proposal.assessment, provider)
    retrieved = {item.section_id: item for item in evidence}
    if len(proposal.section_ids) != 1 or proposal.section_ids[0] not in retrieved:
        raise ValueError("Recommendation must select exactly one retrieved section")
    chosen = retrieved[proposal.section_ids[0]]
    if proposal.component != chosen.component or proposal.check_id != chosen.check_id:
        raise ValueError("Component or check does not belong to the selected evidence")
    quote = proposal.incident_quote
    if len(quote.strip()) < 12 or quote not in f"{incident.title}\n{incident.description}":
        raise ValueError("Recommendation lacks a verbatim incident observation")
    # This is a provenance check, NOT proof that the quote entails applicability.
    # Return only server-owned wording; model-generated text never becomes an action.
    return TriageResponse(
        ticket_id=uuid4(), disposition="recommended", component=chosen.component,
        first_check=chosen.first_check,
        citations=[TriageCitation(section_id=chosen.section_id, excerpt=chosen.excerpt,
                                  url=f"/api/triage/runbooks/{chosen.section_id}")],
        reason="The selected runbook provides this component and read-only diagnostic check.",
        reason_code="supported", provider=provider.name, model=provider.model,
        prompt_version=PROMPT_VERSION)


async def generate_result(incident: TriageRequest, evidence: list[TriageEvidence],
                          provider: Provider, timeout_s: float = 20) -> TriageResponse:
    if not evidence:
        return review("no_evidence", provider)
    try:
        raw = await asyncio.wait_for(provider.generate(incident, evidence), timeout=timeout_s)
    except ProviderUnavailable:
        log.warning("triage_provider_not_configured provider=%s", provider.name)
        return review("provider_not_configured", provider)
    except TimeoutError:
        log.error("triage_provider_timeout provider=%s", provider.name)
        return review("provider_timeout", provider)
    except Exception as exc:
        # Deliberately no traceback/exception text: SDK messages can contain secrets.
        status = getattr(exc, "code", None)
        log.error("triage_provider_error provider=%s error_type=%s status=%s",
                  provider.name, type(exc).__name__, status if isinstance(status, int) else None)
        return review("provider_error", provider)
    try:
        return validate_proposal(raw, incident, evidence, provider)
    except (ValidationError, ValueError, TypeError):
        log.warning("triage_invalid_model_output provider=%s", provider.name)
        return review("invalid_model_output", provider)
