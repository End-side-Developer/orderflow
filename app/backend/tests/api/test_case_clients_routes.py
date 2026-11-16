"""Tests for case clients: advocates attaching citizens to the cases they
created, and citizens reading only those cases.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

import orderflow_api.api.user_persistence as user_persistence
from orderflow_api.api.routes import case_clients as case_client_routes
from orderflow_api.api.routes import documents as document_routes
from orderflow_api.core.auth import service as auth_service
from orderflow_api.core.config import settings
from orderflow_api.main import app
from orderflow_api.schemas.case_clients import CaseClientRecord
from orderflow_api.schemas.documents import DocumentRecord
from tests.conftest import bearer, make_user

_client = TestClient(app)

_FIXED_NOW = datetime(2026, 10, 12, 12, 0, 0, tzinfo=UTC)
_ADVOCATE_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
_OTHER_ADVOCATE_ID = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"
_CITIZEN_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
_DOCUMENT_ID = UUID("dddddddd-dddd-dddd-dddd-dddddddddddd")
_OTHER_DOCUMENT_ID = UUID("ffffffff-ffff-ffff-ffff-ffffffffffff")
_CLIENTS_URL = f"/api/v1/cases/{_DOCUMENT_ID}/clients"


def _make_document(
    document_id: UUID = _DOCUMENT_ID,
    *,
    created_by: str | None = _ADVOCATE_ID,
) -> DocumentRecord:
    return DocumentRecord(
        id=document_id,
        source_file_name="judgment.pdf",
        status="uploaded",
        created_by_user_id=UUID(created_by) if created_by else None,
        created_at=_FIXED_NOW,
        updated_at=_FIXED_NOW,
    )


def _make_client_record(citizen_id: str = _CITIZEN_ID) -> CaseClientRecord:
    return CaseClientRecord(
        document_id=_DOCUMENT_ID,
        citizen_user_id=UUID(citizen_id),
        full_name="Client Citizen",
        email="client@example.com",
        added_by_user_id=UUID(_ADVOCATE_ID),
        created_at=_FIXED_NOW,
    )


@pytest.fixture(autouse=True)
def _auth_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "orderflow_auth_required", True)


def _login_as(monkeypatch: pytest.MonkeyPatch, user) -> dict[str, str]:
    monkeypatch.setattr(user_persistence, "get_user_by_id", MagicMock(return_value=user))
    return bearer(user)


def _stub_case(monkeypatch: pytest.MonkeyPatch, document: DocumentRecord) -> None:
    monkeypatch.setattr(
        case_client_routes, "get_persisted_document", MagicMock(return_value=document)
    )


# ──── Adding clients ──────────────────────────────────────────────────────────


def test_owner_advocate_adds_existing_citizen(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen", email="client@example.com")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(
        user_persistence, "get_user_by_email", MagicMock(return_value=(citizen, "hash"))
    )
    add_mock = MagicMock(return_value=_make_client_record())
    monkeypatch.setattr(user_persistence, "add_case_client", add_mock)

    resp = _client.post(_CLIENTS_URL, json={"email": "client@example.com"}, headers=headers)

    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["account_created"] is False
    assert data["temporary_password"] is None
    add_mock.assert_called_once_with(
        document_id=_DOCUMENT_ID,
        citizen_user_id=citizen.id,
        added_by_user_id=advocate.id,
    )


def test_owner_advocate_creates_account_for_new_client(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    new_citizen = make_user(user_id=_CITIZEN_ID, role="citizen", email="new@example.com")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(user_persistence, "get_user_by_email", MagicMock(return_value=None))
    create_mock = MagicMock(return_value=(new_citizen, "temp-pass-123"))
    monkeypatch.setattr(auth_service, "create_client_account", create_mock)
    monkeypatch.setattr(
        user_persistence, "add_case_client", MagicMock(return_value=_make_client_record())
    )

    resp = _client.post(
        _CLIENTS_URL,
        json={"email": "new@example.com", "full_name": "New Client"},
        headers=headers,
    )

    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["account_created"] is True
    assert data["temporary_password"] == "temp-pass-123"
    assert create_mock.call_args.kwargs["created_by_user_id"] == advocate.id


def test_new_client_without_name_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(user_persistence, "get_user_by_email", MagicMock(return_value=None))

    resp = _client.post(_CLIENTS_URL, json={"email": "new@example.com"}, headers=headers)

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "full_name_required"


def test_non_citizen_email_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    other = make_user(user_id=_OTHER_ADVOCATE_ID, role="advocate", email="adv@example.com")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(
        user_persistence, "get_user_by_email", MagicMock(return_value=(other, "hash"))
    )

    resp = _client.post(_CLIENTS_URL, json={"email": "adv@example.com"}, headers=headers)

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "not_a_citizen"


def test_advocate_cannot_add_clients_to_case_they_did_not_create(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document(created_by=_OTHER_ADVOCATE_ID))

    resp = _client.post(_CLIENTS_URL, json={"email": "client@example.com"}, headers=headers)

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "not_case_owner"


@pytest.mark.parametrize("role", ["judge", "government", "citizen"])
def test_only_advocates_can_add_clients(monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    user = make_user(user_id=_ADVOCATE_ID, role=role)
    headers = _login_as(monkeypatch, user)
    _stub_case(monkeypatch, _make_document())

    resp = _client.post(_CLIENTS_URL, json={"email": "client@example.com"}, headers=headers)

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "permission_denied"


def test_pending_advocate_cannot_add_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate", status="pending_verification")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())

    resp = _client.post(_CLIENTS_URL, json={"email": "client@example.com"}, headers=headers)

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "advocate_not_verified"


# ──── Removing and listing clients ────────────────────────────────────────────


def test_owner_advocate_removes_client(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(user_persistence, "remove_case_client", MagicMock(return_value=True))

    resp = _client.delete(f"{_CLIENTS_URL}/{_CITIZEN_ID}", headers=headers)

    assert resp.status_code == 200


def test_removing_unknown_client_returns_404(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    headers = _login_as(monkeypatch, advocate)
    _stub_case(monkeypatch, _make_document())
    monkeypatch.setattr(user_persistence, "remove_case_client", MagicMock(return_value=False))

    resp = _client.delete(f"{_CLIENTS_URL}/{_CITIZEN_ID}", headers=headers)

    assert resp.status_code == 404


def test_judge_can_list_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    judge = make_user(role="judge")
    headers = _login_as(monkeypatch, judge)
    monkeypatch.setattr(
        user_persistence, "list_case_clients", MagicMock(return_value=[_make_client_record()])
    )

    resp = _client.get(_CLIENTS_URL, headers=headers)

    assert resp.status_code == 200
    assert resp.json()["data"]["total"] == 1


def test_citizen_cannot_list_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)

    resp = _client.get(_CLIENTS_URL, headers=headers)

    assert resp.status_code == 403


# ──── Citizen case access ─────────────────────────────────────────────────────


def test_client_citizen_can_read_their_case(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)
    monkeypatch.setattr(user_persistence, "is_case_client", MagicMock(return_value=True))
    monkeypatch.setattr(document_routes, "get_document", MagicMock(return_value=_make_document()))

    resp = _client.get(f"/api/v1/documents/{_DOCUMENT_ID}", headers=headers)

    assert resp.status_code == 200


def test_citizen_cannot_read_other_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)
    monkeypatch.setattr(user_persistence, "is_case_client", MagicMock(return_value=False))

    resp = _client.get(f"/api/v1/documents/{_OTHER_DOCUMENT_ID}", headers=headers)

    assert resp.status_code == 403
    assert "case_read" in resp.json()["error"]["message"]


def test_citizen_document_list_only_shows_their_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)
    monkeypatch.setattr(document_routes, "_use_stub_repository", lambda: False)
    monkeypatch.setattr(
        document_routes,
        "list_all_persisted_documents",
        MagicMock(return_value=[_make_document(), _make_document(_OTHER_DOCUMENT_ID)]),
    )
    monkeypatch.setattr(
        user_persistence, "list_client_document_ids", MagicMock(return_value=[_DOCUMENT_ID])
    )

    resp = _client.get("/api/v1/documents", headers=headers)

    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert [item["id"] for item in items] == [str(_DOCUMENT_ID)]


def test_client_citizen_cannot_run_ai_on_their_case(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)
    monkeypatch.setattr(user_persistence, "is_case_client", MagicMock(return_value=True))

    resp = _client.post(f"/api/v1/cases/{_DOCUMENT_ID}/summary/generate", headers=headers)

    assert resp.status_code == 403


def test_client_citizen_cannot_read_audit_trail(monkeypatch: pytest.MonkeyPatch) -> None:
    citizen = make_user(user_id=_CITIZEN_ID, role="citizen")
    headers = _login_as(monkeypatch, citizen)
    monkeypatch.setattr(user_persistence, "is_case_client", MagicMock(return_value=True))

    resp = _client.get(
        "/api/v1/obligations/00000000-0000-0000-0000-000000000001/audit", headers=headers
    )

    assert resp.status_code == 403


def test_pending_advocate_cannot_read_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate", status="pending_verification")
    headers = _login_as(monkeypatch, advocate)

    resp = _client.get(f"/api/v1/documents/{_DOCUMENT_ID}", headers=headers)

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "advocate_not_verified"


# ──── Bulk delete ─────────────────────────────────────────────────────────────


def test_advocate_cannot_delete_all_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    advocate = make_user(user_id=_ADVOCATE_ID, role="advocate")
    headers = _login_as(monkeypatch, advocate)

    resp = _client.delete("/api/v1/documents", headers=headers)

    assert resp.status_code == 403
