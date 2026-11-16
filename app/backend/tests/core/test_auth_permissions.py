"""Unit tests for the core permission/role matrix."""

from __future__ import annotations

from orderflow_api.core.auth.permissions import (
    Permission,
    Role,
    effective_permissions,
    has_permission,
    role_permissions,
)


# ──── Citizen ────────────────────────────────────────────────────────────────


def test_citizen_has_self_read() -> None:
    assert has_permission(Role.CITIZEN, Permission.SELF_READ)


def test_citizen_has_self_write() -> None:
    assert has_permission(Role.CITIZEN, Permission.SELF_WRITE)


def test_citizen_has_proof_submit() -> None:
    assert has_permission(Role.CITIZEN, Permission.PROOF_SUBMIT)


def test_citizen_has_advocate_directory_read() -> None:
    assert has_permission(Role.CITIZEN, Permission.ADVOCATE_DIRECTORY_READ)


def test_citizen_has_public_obligations_read() -> None:
    assert has_permission(Role.CITIZEN, Permission.PUBLIC_OBLIGATIONS_READ)


def test_citizen_cannot_read_cases() -> None:
    assert not has_permission(Role.CITIZEN, Permission.CASE_READ)


def test_citizen_cannot_upload_documents() -> None:
    assert not has_permission(Role.CITIZEN, Permission.DOCUMENT_UPLOAD)


def test_citizen_cannot_write_obligations() -> None:
    assert not has_permission(Role.CITIZEN, Permission.OBLIGATION_WRITE)


def test_citizen_cannot_run_extraction() -> None:
    assert not has_permission(Role.CITIZEN, Permission.EXTRACTION_RUN)


def test_citizen_cannot_manage_users() -> None:
    assert not has_permission(Role.CITIZEN, Permission.USER_MANAGE)


def test_citizen_cannot_verify_advocates() -> None:
    assert not has_permission(Role.CITIZEN, Permission.ADVOCATE_VERIFY)


# ──── Advocate ───────────────────────────────────────────────────────────────


def test_advocate_has_case_read() -> None:
    assert has_permission(Role.ADVOCATE, Permission.CASE_READ)


def test_advocate_has_inquiries_read() -> None:
    assert has_permission(Role.ADVOCATE, Permission.INQUIRIES_READ)


def test_advocate_has_self_profile_write() -> None:
    assert has_permission(Role.ADVOCATE, Permission.ADVOCATE_SELF_PROFILE_WRITE)


def test_advocate_inherits_all_citizen_permissions() -> None:
    citizen_perms = role_permissions(Role.CITIZEN)
    advocate_perms = role_permissions(Role.ADVOCATE)
    assert citizen_perms.issubset(advocate_perms)


def test_advocate_has_document_upload() -> None:
    assert has_permission(Role.ADVOCATE, Permission.DOCUMENT_UPLOAD)


def test_advocate_has_obligation_write() -> None:
    assert has_permission(Role.ADVOCATE, Permission.OBLIGATION_WRITE)


def test_advocate_has_extraction_run() -> None:
    assert has_permission(Role.ADVOCATE, Permission.EXTRACTION_RUN)


def test_advocate_can_manage_case_clients() -> None:
    assert has_permission(Role.ADVOCATE, Permission.CASE_CLIENT_MANAGE)


def test_advocate_cannot_verify_advocates() -> None:
    assert not has_permission(Role.ADVOCATE, Permission.ADVOCATE_VERIFY)


def test_advocate_cannot_manage_users() -> None:
    assert not has_permission(Role.ADVOCATE, Permission.USER_MANAGE)


# ──── Judge ──────────────────────────────────────────────────────────────────


def test_judge_has_obligation_write() -> None:
    assert has_permission(Role.JUDGE, Permission.OBLIGATION_WRITE)


def test_judge_has_document_upload() -> None:
    assert has_permission(Role.JUDGE, Permission.DOCUMENT_UPLOAD)


def test_judge_has_extraction_run() -> None:
    assert has_permission(Role.JUDGE, Permission.EXTRACTION_RUN)


def test_judge_has_audit_read() -> None:
    assert has_permission(Role.JUDGE, Permission.AUDIT_READ)


def test_judge_has_department_manage() -> None:
    assert has_permission(Role.JUDGE, Permission.DEPARTMENT_MANAGE)


def test_judge_can_verify_advocates() -> None:
    assert has_permission(Role.JUDGE, Permission.ADVOCATE_VERIFY)


def test_judge_shares_advocate_case_work() -> None:
    advocate_perms = role_permissions(Role.ADVOCATE)
    judge_perms = role_permissions(Role.JUDGE)
    case_work = {
        Permission.CASE_READ,
        Permission.DOCUMENT_UPLOAD,
        Permission.EXTRACTION_RUN,
        Permission.OBLIGATION_WRITE,
        Permission.AUDIT_READ,
        Permission.DEPARTMENT_MANAGE,
    }
    assert case_work <= advocate_perms
    assert case_work <= judge_perms


def test_judge_cannot_manage_case_clients() -> None:
    assert not has_permission(Role.JUDGE, Permission.CASE_CLIENT_MANAGE)


def test_judge_cannot_manage_users() -> None:
    assert not has_permission(Role.JUDGE, Permission.USER_MANAGE)


# ──── Government ─────────────────────────────────────────────────────────────


def test_government_has_user_manage() -> None:
    assert has_permission(Role.GOVERNMENT, Permission.USER_MANAGE)


def test_government_inherits_all_judge_permissions() -> None:
    judge_perms = role_permissions(Role.JUDGE)
    gov_perms = role_permissions(Role.GOVERNMENT)
    assert judge_perms.issubset(gov_perms)


def test_government_cannot_manage_case_clients() -> None:
    assert not has_permission(Role.GOVERNMENT, Permission.CASE_CLIENT_MANAGE)


def test_government_has_every_non_advocate_permission() -> None:
    gov_perms = role_permissions(Role.GOVERNMENT)
    advocate_only = {Permission.CASE_CLIENT_MANAGE, Permission.ADVOCATE_SELF_PROFILE_WRITE}
    for perm in Permission:
        if perm in advocate_only:
            continue
        assert perm in gov_perms, f"Government should have {perm}"


# ──── Pending advocates ───────────────────────────────────────────────────────


def test_pending_advocate_has_no_case_work() -> None:
    perms = effective_permissions(Role.ADVOCATE, "pending_verification")
    assert Permission.CASE_READ not in perms
    assert Permission.DOCUMENT_UPLOAD not in perms
    assert Permission.CASE_CLIENT_MANAGE not in perms
    assert Permission.ADVOCATE_SELF_PROFILE_WRITE in perms
    assert role_permissions(Role.CITIZEN) <= perms


def test_active_advocate_has_full_role_permissions() -> None:
    assert effective_permissions(Role.ADVOCATE, "active") == role_permissions(Role.ADVOCATE)


def test_account_status_does_not_narrow_other_roles() -> None:
    assert effective_permissions("judge", "pending_verification") == role_permissions(Role.JUDGE)


def test_has_permission_accepts_string_role() -> None:
    assert has_permission("judge", Permission.OBLIGATION_WRITE)
    assert not has_permission("citizen", Permission.OBLIGATION_WRITE)


def test_unknown_role_returns_false() -> None:
    assert not has_permission("superadmin", Permission.SELF_READ)
