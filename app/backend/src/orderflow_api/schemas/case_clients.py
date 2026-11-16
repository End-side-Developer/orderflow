from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from orderflow_api.schemas.common import SuccessResponse


class CaseClientRecord(BaseModel):
    document_id: UUID
    citizen_user_id: UUID
    full_name: str
    email: EmailStr
    phone: str | None = None
    added_by_user_id: UUID | None = None
    created_at: datetime


class CaseClientAddRequest(BaseModel):
    email: EmailStr
    # Only needed when the email has no account yet; the advocate then opens
    # a citizen account for their client.
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    preferred_language: str | None = Field(default=None, max_length=8)


class CaseClientAddData(BaseModel):
    item: CaseClientRecord
    account_created: bool = False
    # Returned once, only when a new account was opened, so the advocate can
    # hand the login to their client.
    temporary_password: str | None = None


class CaseClientsData(BaseModel):
    document_id: UUID
    total: int
    items: list[CaseClientRecord]


class CaseClientAddEnvelope(SuccessResponse):
    data: CaseClientAddData


class CaseClientsEnvelope(SuccessResponse):
    data: CaseClientsData
