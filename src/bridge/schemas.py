"""Validated API request and response models."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import is_valid_agency_id

Classification = Literal["RESTRICTED", "CONFIDENTIAL", "SECRET"]


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(min_length=10, max_length=4_000)
    category: str = Field(min_length=2, max_length=60, pattern=r"^[A-Za-z0-9 _-]+$")
    classification: Classification = "RESTRICTED"
    allowed_agencies: list[str] = Field(min_length=1, max_length=20)
    purpose: str = Field(min_length=5, max_length=240)

    @field_validator("title", "summary", "purpose")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field must not be blank")
        return value.strip()

    @field_validator("allowed_agencies")
    @classmethod
    def validate_agencies(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not is_valid_agency_id(value) for value in normalized):
            raise ValueError("Agency identifiers must use 1-80 letters, digits, dots, underscores, colons, or hyphens")
        if len(set(normalized)) != len(normalized):
            raise ValueError("Agency identifiers must be unique")
        return normalized


class ReportRead(BaseModel):
    id: str
    title: str
    summary: str
    category: str
    classification: Classification
    source_agency: str
    allowed_agencies: list[str]
    purpose: str
    created_at: datetime


class HealthRead(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
