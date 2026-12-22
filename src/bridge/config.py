"""Environment-backed application configuration."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

CLEARANCES = frozenset({"RESTRICTED", "CONFIDENTIAL", "SECRET"})
AGENCY_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")


def is_valid_agency_id(value: str) -> bool:
    """Return whether an agency identifier uses the supported safe character set."""
    return bool(AGENCY_ID_PATTERN.fullmatch(value))


@dataclass(frozen=True)
class AgencyCredential:
    key: str
    clearance: str


@dataclass(frozen=True)
class Settings:
    database_path: str
    agency_credentials: dict[str, AgencyCredential]
    max_request_bytes: int = 32_768

    @classmethod
    def from_env(cls) -> "Settings":
        raw = os.getenv("BRIDGE_AGENCY_CREDENTIALS", "")
        credentials: dict[str, AgencyCredential] = {}
        if raw:
            if len(raw) > 65_536:
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must not exceed 65536 characters")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must be valid JSON") from exc
            if not isinstance(payload, dict):
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must be a JSON object")
            if len(payload) > 100:
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must not contain more than 100 agencies")
            for agency, item in payload.items():
                if not isinstance(agency, str) or not is_valid_agency_id(agency):
                    raise ValueError(
                        "Agency identifiers must use 1-80 letters, digits, dots, underscores, colons, or hyphens"
                    )
                if not isinstance(item, dict) or set(item) != {"key", "clearance"}:
                    raise ValueError(f"Credential for {agency} must contain only key and clearance")
                key, clearance = item["key"], item["clearance"]
                if not isinstance(key, str) or len(key) < 24 or key != key.strip():
                    raise ValueError(
                        f"Credential for {agency} must contain a non-whitespace key of at least 24 characters"
                    )
                if not isinstance(clearance, str) or clearance not in CLEARANCES:
                    raise ValueError(f"Invalid clearance for agency {agency}")
                credentials[agency] = AgencyCredential(key=key, clearance=clearance)

        try:
            max_request_bytes = int(os.getenv("BRIDGE_MAX_REQUEST_BYTES", "32768"))
        except ValueError as exc:
            raise ValueError("BRIDGE_MAX_REQUEST_BYTES must be an integer") from exc
        if not 1_024 <= max_request_bytes <= 10_485_760:
            raise ValueError("BRIDGE_MAX_REQUEST_BYTES must be between 1024 and 10485760")

        database_path = os.getenv("BRIDGE_DATABASE_PATH", "./data/bridge.sqlite3")
        if (
            not database_path
            or not database_path.strip()
            or database_path != database_path.strip()
            or "\x00" in database_path
            or len(database_path) > 1_024
        ):
            raise ValueError("BRIDGE_DATABASE_PATH must be a non-empty valid path of at most 1024 characters")

        return cls(
            database_path=database_path,
            agency_credentials=credentials,
            max_request_bytes=max_request_bytes,
        )

    def ensure_database_directory(self) -> None:
        if self.database_path != ":memory:":
            Path(self.database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
