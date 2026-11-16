from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status

from orderflow_api.api import user_persistence
from orderflow_api.api.dependencies.auth import require_permission
from orderflow_api.api.document_persistence import get_persisted_document
from orderflow_api.api.response import success
from orderflow_api.core.auth import service as auth_service
from orderflow_api.core.auth.permissions import Permission, Role
from orderflow_api.schemas.case_clients import (
    CaseClientAddEnvelope,
    CaseClientAddRequest,
    CaseClientsEnvelope,
)
from orderflow_api.schemas.users import UserRecord

router = APIRouter(tags=["case-clients"])


def _require_case_owner(document_id: UUID, user: UserRecord) -> None:
    """Only the advocate who created a case manages its clients."""
    document = get_persisted_document(document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "document_not_found", "message": "case not found"},
        )
    if document.created_by_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "not_case_owner",
                "message": "only the advocate who created this case can manage its clients",
            },
        )


@router.get("/cases/{document_id}/clients", response_model=CaseClientsEnvelope)
async def list_case_clients_route(
    request: Request,
    document_id: UUID,
    _user=Depends(require_permission(Permission.CASE_READ)),
) -> dict[str, object]:
    request_id = getattr(request.state, "request_id", None)
    items = user_persistence.list_case_clients(document_id)
    return success(
        data={"document_id": document_id, "total": len(items), "items": items},
        request_id=request_id,
    )


@router.post(
    "/cases/{document_id}/clients",
    response_model=CaseClientAddEnvelope,
    status_code=status.HTTP_201_CREATED,
)
async def add_case_client_route(
    request: Request,
    document_id: UUID,
    payload: CaseClientAddRequest,
    user=Depends(require_permission(Permission.CASE_CLIENT_MANAGE)),
) -> dict[str, object]:
    request_id = getattr(request.state, "request_id", None)
    _require_case_owner(document_id, user)

    temporary_password: str | None = None
    found = user_persistence.get_user_by_email(payload.email)
    if found is not None:
        client, _ = found
        if client.role != Role.CITIZEN.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "not_a_citizen",
                    "message": "this email belongs to a non-citizen account",
                },
            )
        if client.status in ("suspended", "disabled"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "account_inactive",
                    "message": "this citizen account is suspended or disabled",
                },
            )
    else:
        if payload.full_name is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "full_name_required",
                    "message": "no account uses this email; give the client's name to create one",
                },
            )
        try:
            client, temporary_password = auth_service.create_client_account(
                email=payload.email,
                full_name=payload.full_name,
                phone=payload.phone,
                preferred_language=payload.preferred_language,
                created_by_user_id=user.id,
            )
        except user_persistence.EmailAlreadyRegistered as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "email_taken", "message": "email already registered"},
            ) from exc

    item = user_persistence.add_case_client(
        document_id=document_id,
        citizen_user_id=client.id,
        added_by_user_id=user.id,
    )
    return success(
        data={
            "item": item,
            "account_created": temporary_password is not None,
            "temporary_password": temporary_password,
        },
        request_id=request_id,
        message="case_client_added",
    )


@router.delete("/cases/{document_id}/clients/{citizen_user_id}")
async def remove_case_client_route(
    request: Request,
    document_id: UUID,
    citizen_user_id: UUID,
    user=Depends(require_permission(Permission.CASE_CLIENT_MANAGE)),
) -> dict[str, object]:
    request_id = getattr(request.state, "request_id", None)
    _require_case_owner(document_id, user)

    removed = user_persistence.remove_case_client(
        document_id=document_id,
        citizen_user_id=citizen_user_id,
    )
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "case_client_not_found", "message": "not a client on this case"},
        )
    return success(
        data={"document_id": str(document_id), "citizen_user_id": str(citizen_user_id)},
        request_id=request_id,
        message="case_client_removed",
    )
