"""Environment-backed application configuration."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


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
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must be valid JSON") from exc
            if not isinstance(payload, dict):
                raise ValueError("BRIDGE_AGENCY_CREDENTIALS must be a JSON object")
            for agency, item in payload.items():
                if not isinstance(agency, str) or not agency.strip() or not isinstance(item, dict):
                    raise ValueError("Each agency credential must be an object")
                key, clearance = item.get("key"), item.get("clearance")
                if not isinstance(key, str) or len(key) < 24:
                    raise ValueError(f"Credential for {agency} must contain a key of at least 24 characters")
                if clearance not in {"RESTRICTED", "CONFIDENTIAL", "SECRET"}:
                    raise ValueError(f"Invalid clearance for agency {agency}")
                credentials[agency] = AgencyCredential(key=key, clearance=clearance)

        try:
            max_request_bytes = int(os.getenv("BRIDGE_MAX_REQUEST_BYTES", "32768"))
        except ValueError as exc:
            raise ValueError("BRIDGE_MAX_REQUEST_BYTES must be an integer") from exc
        if not 1_024 <= max_request_bytes <= 10_485_760:
            raise ValueError("BRIDGE_MAX_REQUEST_BYTES must be between 1024 and 10485760")

        return cls(
            database_path=os.getenv("BRIDGE_DATABASE_PATH", "./data/bridge.sqlite3"),
            agency_credentials=credentials,
            max_request_bytes=max_request_bytes,
        )

    def ensure_database_directory(self) -> None:
        if self.database_path != ":memory:":
            Path(self.database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
