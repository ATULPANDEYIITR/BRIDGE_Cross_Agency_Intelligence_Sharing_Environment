"""BRIDGE API application factory."""
from __future__ import annotations

import sqlite3
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status

from . import __version__
from .config import Settings
from .middleware import RequestSizeLimitMiddleware
from .schemas import HealthRead, ReportCreate, ReportRead
from .security import Principal, authenticate, can_access
from .store import Store


def create_app(settings: Settings | None = None, store: Store | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.ensure_database_directory()
    store = store or Store(settings.database_path)
    app = FastAPI(
        title="BRIDGE Cross-Agency Intelligence Sharing Environment",
        version=__version__,
        description=(
            "A controlled reference API for purpose-bound, audited intelligence sharing between authorized agencies."
        ),
        docs_url="/docs",
        redoc_url=None,
    )
    app.add_middleware(RequestSizeLimitMiddleware, max_request_bytes=settings.max_request_bytes)
    app.state.settings = settings
    app.state.store = store

    def principal_dependency(
        x_agency_id: str | None = Header(default=None),
        x_agency_key: str | None = Header(default=None),
    ) -> Principal:
        return authenticate(settings, x_agency_id, x_agency_key)

    @app.get("/health", response_model=HealthRead, tags=["Operations"])
    def health() -> HealthRead:
        """Liveness endpoint; it does not depend on database availability."""
        return HealthRead(status="ok", service="bridge-api", version=__version__)

    @app.get("/ready", response_model=HealthRead, tags=["Operations"])
    def readiness() -> HealthRead:
        """Readiness endpoint that confirms the configured database is reachable."""
        try:
            store.ping()
        except sqlite3.Error as exc:
            raise HTTPException(status_code=503, detail="Database unavailable") from exc
        return HealthRead(status="ok", service="bridge-api", version=__version__)

    @app.post("/api/v1/reports", response_model=ReportRead, status_code=status.HTTP_201_CREATED, tags=["Intelligence"])
    def create_report(payload: ReportCreate, principal: Principal = Depends(principal_dependency)) -> ReportRead:
        if principal.agency_id not in payload.allowed_agencies:
            store.audit(principal.agency_id, "report.create", None, "denied_sharing_scope")
            raise HTTPException(status_code=403, detail="Source agency must be included in allowed_agencies")
        if not can_access(principal, payload.classification, [principal.agency_id]):
            store.audit(principal.agency_id, "report.create", None, "denied_clearance")
            raise HTTPException(status_code=403, detail="Agency clearance is insufficient")
        record = store.create_report(str(uuid4()), payload.model_dump(), principal.agency_id)
        return ReportRead(**record)

    @app.get("/api/v1/reports", response_model=list[ReportRead], tags=["Intelligence"])
    def list_reports(
        limit: int = Query(default=50, ge=1, le=100),
        principal: Principal = Depends(principal_dependency),
    ) -> list[ReportRead]:
        records = store.list_reports(limit, principal.agency_id, principal.clearance)
        store.audit(principal.agency_id, "report.list", None, "allowed")
        return [ReportRead(**record) for record in records]

    @app.get("/api/v1/reports/{report_id}", response_model=ReportRead, tags=["Intelligence"])
    def get_report(report_id: str, principal: Principal = Depends(principal_dependency)) -> ReportRead:
        record = store.get_report(report_id)
        if record is None:
            store.audit(principal.agency_id, "report.read", report_id, "not_found")
            raise HTTPException(status_code=404, detail="Report not found")
        if not can_access(principal, record["classification"], record["allowed_agencies"]):
            store.audit(principal.agency_id, "report.read", report_id, "denied")
            raise HTTPException(status_code=404, detail="Report not found")
        store.audit(principal.agency_id, "report.read", report_id, "allowed")
        return ReportRead(**record)

    @app.get("/api/v1/audit", tags=["Governance"])
    def read_audit(
        limit: int = Query(default=100, ge=1, le=500),
        principal: Principal = Depends(principal_dependency),
    ) -> list[dict[str, str | None]]:
        if principal.clearance != "SECRET":
            store.audit(principal.agency_id, "audit.read", None, "denied_clearance")
            raise HTTPException(status_code=403, detail="SECRET clearance is required for audit access")
        store.audit(principal.agency_id, "audit.read", None, "allowed")
        return store.audit_events(principal.agency_id, limit)

    return app
