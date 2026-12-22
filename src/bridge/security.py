"""Agency authentication and classification policy."""
from __future__ import annotations

import hmac
from dataclasses import dataclass

from fastapi import Header, HTTPException, status

from .config import AgencyCredential, Settings

CLEARANCE_RANK = {"RESTRICTED": 1, "CONFIDENTIAL": 2, "SECRET": 3}


@dataclass(frozen=True)
class Principal:
    agency_id: str
    clearance: str


def authenticate(settings: Settings, agency_id: str | None, api_key: str | None) -> Principal:
    if not agency_id or not api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Agency credentials required")
    credential: AgencyCredential | None = settings.agency_credentials.get(agency_id)
    if credential is None or not hmac.compare_digest(credential.key, api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid agency credentials")
    return Principal(agency_id=agency_id, clearance=credential.clearance)


def can_access(principal: Principal, classification: str, allowed_agencies: list[str]) -> bool:
    return (
        principal.agency_id in allowed_agencies
        and CLEARANCE_RANK[principal.clearance] >= CLEARANCE_RANK[classification]
    )


def get_principal(
    settings: Settings,
    x_agency_id: str | None = Header(default=None),
    x_agency_key: str | None = Header(default=None),
) -> Principal:
    return authenticate(settings, x_agency_id, x_agency_key)
