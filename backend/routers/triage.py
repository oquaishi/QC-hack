"""Opt-in local support endpoints. No provider calls in Phase 2."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Response
import psycopg

from config import settings
from errors import ApiError
from schemas import TriageHealth, TriageRequest, TriageResponse, TriageRunbook, TriageSearchResponse
from triage.store import Store, SEARCH_VERSION

router = APIRouter(prefix="/api/triage", tags=["triage"])
log = logging.getLogger("uvicorn.error")


def get_store() -> Store:
    if not settings.triage_database_url:
        raise ApiError(503, "triage_unavailable", "Triage PostgreSQL is not configured.")
    return Store(settings.triage_database_url)


def unavailable():
    # Do not expose connection strings, SQL, incident text, or exception details.
    log.error("triage_database_failure")
    return ApiError(503, "triage_unavailable", "Triage database is unavailable; check its setup.")


@router.get("/health", response_model=TriageHealth)
def health(response: Response) -> TriageHealth:
    ready = False
    if settings.triage_database_url:
        try:
            ready = Store(settings.triage_database_url).readiness()
        except psycopg.Error:
            log.error("triage_database_failure")
    response.status_code = 200 if ready else 503
    return TriageHealth(status="ok" if ready else "unavailable", database_ready=ready,
                        provider="none")


@router.get("/runbooks/{section_id}", response_model=TriageRunbook)
def runbook(section_id: str, store: Store = Depends(get_store)) -> TriageRunbook:
    try:
        result = store.runbook(section_id)
    except psycopg.Error:
        raise unavailable() from None
    if result is None:
        raise ApiError(404, "runbook_not_found", "Unknown runbook section.")
    return result


@router.post("", response_model=TriageResponse, status_code=201)
def triage(incident: TriageRequest, store: Store = Depends(get_store)) -> TriageResponse:
    try:
        return store.create(incident)
    except psycopg.Error:
        raise unavailable() from None


@router.post("/search", response_model=TriageSearchResponse)
def search(incident: TriageRequest, store: Store = Depends(get_store)) -> TriageSearchResponse:
    try:
        results = store.search(f"{incident.title} {incident.description}")
    except psycopg.Error:
        raise unavailable() from None
    return TriageSearchResponse(search_version=SEARCH_VERSION, results=results)


@router.get("/tickets/{ticket_id}", response_model=TriageResponse)
def ticket(ticket_id: UUID, store: Store = Depends(get_store)) -> TriageResponse:
    try:
        result = store.result(ticket_id)
    except psycopg.Error:
        raise unavailable() from None
    if result is None:
        raise ApiError(404, "ticket_not_found", "Unknown triage ticket.")
    return result
