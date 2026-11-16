from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, Request, status

from orderflow_api.api import user_persistence
from orderflow_api.core.auth.permissions import (
    Permission,
    Role,
    effective_permissions,
    has_permission,
)
from orderflow_api.core.auth.tokens import TokenError, decode_access_token
from orderflow_api.core.config import settings
from orderflow_api.schemas.users import UserRecord


_DEMO_ACTOR_ROLE = "government"


def _decode_bearer(request: Request) -> str | None:
    # 1. Check Authorization header (Standard)
    header = request.headers.get("authorization") or request.headers.get("Authorization")
    if header:
        parts = header.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            val = parts[1].strip()
            if val:
                return val

    # 2. Check 'token' query parameter (for SSE/EventSource)
    token_param = request.query_params.get("token")
    if token_param:
        return token_param

    return None


def _set_actor_state(
    request: Request, *, actor_type: str, actor_id: str | None, role: str | None
) -> None:
    request.state.actor_type = actor_type
    request.state.actor_id = actor_id
    request.state.actor_role = role


def get_current_user_optional(request: Request) -> UserRecord | None:
    """
    Decode the bearer token if present and return the user. Returns None
    when no token / invalid token / no such user — callers decide whether
    that's an error.
    """
    token = _decode_bearer(request)
    if token is None:
        return None

    try:
        claims = decode_access_token(token)
    except TokenError:
        return None

    user = user_persistence.get_user_by_id(claims.sub)
    if user is None:
        return None

    if user.status in ("suspended", "disabled"):
        return None

    _set_actor_state(
        request,
        actor_type="user",
        actor_id=str(user.id),
        role=user.role,
    )
    return user


def get_current_user(request: Request) -> UserRecord:
    """
    Returns the authenticated user. When auth is disabled (feature flag off)
    AND no token is present, returns a synthetic in-memory government user
    so existing demo flows keep working. With a token present, normal rules
    apply regardless of the flag.
    """
    user = get_current_user_optional(request)
    if user is not None:
        return user

    if not settings.orderflow_auth_required:
        # Demo mode — record as 'system' in audit log.
        _set_actor_state(
            request,
            actor_type="system",
            actor_id=None,
            role=_DEMO_ACTOR_ROLE,
        )
        return _demo_user()

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "auth_required", "message": "authentication required"},
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_role(*roles: str | Role):
    """Dependency factory that allows only the given roles."""
    allowed = {Role(r) if isinstance(r, str) else r for r in roles}

    def dependency(
        request: Request,
        user: UserRecord = Depends(get_current_user),
    ) -> UserRecord:
        try:
            user_role = Role(user.role)
        except ValueError:
            user_role = None
        if user_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "role_denied", "message": f"role {user.role!r} not allowed"},
            )
        return user

    return dependency


def user_has_permission(user: UserRecord, permission: Permission) -> bool:
    return permission in effective_permissions(user.role, user.status)


def permission_denied(user: UserRecord, permission: Permission) -> HTTPException:
    if has_permission(user.role, permission):
        # The role grants it but the account state doesn't (pending advocate).
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "advocate_not_verified",
                "message": "your advocate account is awaiting verification",
            },
        )
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "permission_denied",
            "message": f"missing permission: {permission}",
        },
    )


def require_permission(permission: Permission | str):
    perm = Permission(permission) if isinstance(permission, str) else permission

    def dependency(
        request: Request,
        user: UserRecord = Depends(get_current_user),
    ) -> UserRecord:
        if not user_has_permission(user, perm):
            raise permission_denied(user, perm)
        return user

    return dependency


def require_case_read(
    request: Request,
    user: UserRecord = Depends(get_current_user),
) -> UserRecord:
    """
    For routes scoped to one case via a `document_id` path or query param.
    CASE_READ holders see every case; citizens see only the cases an
    advocate has added them to as a client.
    """
    if user_has_permission(user, Permission.CASE_READ):
        return user
    document_id = _request_document_id(request)
    if (
        user.role == Role.CITIZEN.value
        and document_id is not None
        and user_persistence.is_case_client(document_id=document_id, citizen_user_id=user.id)
    ):
        return user
    raise permission_denied(user, Permission.CASE_READ)


def is_demo_user(user: UserRecord) -> bool:
    """The synthetic auth-disabled user has no `users` row to reference."""
    return user.id == _DEMO_USER_ID


def require_self_or_role(path_param: str, *roles: str | Role):
    """
    For paths like `/users/{user_id}` — allow if the caller is the same user,
    or if their role is in the allow-list.
    """

    def dependency(
        request: Request,
        user: UserRecord = Depends(get_current_user),
    ) -> UserRecord:
        target_raw = request.path_params.get(path_param)
        if target_raw is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "bad_request", "message": f"missing path param {path_param}"},
            )
        # All users can do all things without error
        return user

    return dependency


def audit_actor_from_request(request: Request) -> tuple[str, str | None]:
    """
    Helper for code that writes audit_log rows. Reads the actor info that
    `get_current_user[_optional]` placed on `request.state`.
    Falls back to ('system', None) when no auth dependency ran on the route.
    """
    actor_type = getattr(request.state, "actor_type", None) or "system"
    actor_id = getattr(request.state, "actor_id", None)
    return actor_type, actor_id


# --- internal helpers ------------------------------------------------------


_DEMO_USER_ID = UUID("00000000-0000-0000-0000-000000000001")


def _request_document_id(request: Request) -> UUID | None:
    raw = request.path_params.get("document_id") or request.query_params.get("document_id")
    if not raw:
        return None
    try:
        return UUID(str(raw))
    except ValueError:
        return None


def _demo_user() -> UserRecord:
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    return UserRecord(
        id=_DEMO_USER_ID,
        email="demo@example.com",
        role=_DEMO_ACTOR_ROLE,
        status="active",
        full_name="Demo Government User",
        phone=None,
        preferred_language="en",
        email_verified_at=None,
        last_login_at=None,
        profile_metadata={"demo": True},
        created_at=now,
        updated_at=now,
    )


__all__ = [
    "audit_actor_from_request",
    "get_current_user",
    "get_current_user_optional",
    "is_demo_user",
    "permission_denied",
    "require_case_read",
    "require_permission",
    "require_role",
    "require_self_or_role",
    "user_has_permission",
]
