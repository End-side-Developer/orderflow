"""Seed idempotent demo accounts for local OrderFlow startup.

Creates one login per role plus a populated advocate directory:
- Government reviewer, judge and citizen accounts
- Five verified advocates with full public profiles (contact details,
  office address, education, availability, notable work)
- One advocate still pending verification

All demo accounts share DEMO_PASSWORD. Names, phone numbers, addresses and
case descriptions are fictional placeholders.

Safe to re-run. Accounts this script created get their descriptive profile
data refreshed (so new demo fields reach existing databases), but passwords,
roles, account status and verification decisions are never overwritten.
Accounts created any other way are left untouched.

Usage:
    python -m scripts.seed_demo_advocates
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from orderflow_api.api import user_persistence
from orderflow_api.core.auth.passwords import hash_password
from orderflow_api.schemas.users import UserRecord


DEMO_PASSWORD = "Orderflow@123"
SEED_SOURCE = "scripts.seed_demo_advocates"


@dataclass(frozen=True)
class DemoUserSpec:
    email: str
    full_name: str
    role: str
    status: str
    phone: str | None = None
    preferred_language: str = "en"


@dataclass(frozen=True)
class DemoAdvocateSpec:
    user: DemoUserSpec
    bar_council_id: str
    registration_number: str
    bio: str
    years_of_experience: int
    languages: list[str]
    specializations: list[str]
    jurisdictions: list[dict[str, Any]]
    education: list[dict[str, Any]]
    notable_cases: list[dict[str, Any]]
    consultation_fee_min_inr: int
    consultation_fee_max_inr: int
    availability: dict[str, Any]
    office_address: str
    verification_status: str  # pending | verified
    # Verified demo advocates publish both channels so citizens can reach them.
    contact_preferences: dict[str, bool] = field(
        default_factory=lambda: {"email": True, "phone": True, "in_app": True}
    )


GOVERNMENT_REVIEWER = DemoUserSpec(
    email="gov.reviewer@orderflow.example",
    full_name="Demo Government Reviewer",
    role="government",
    status="active",
    phone="+91 90000 10001",
)

DEMO_STAFF: tuple[DemoUserSpec, ...] = (
    DemoUserSpec(
        email="judge.demo@orderflow.example",
        full_name="Justice Meera Iyer",
        role="judge",
        status="active",
        phone="+91 90000 10002",
    ),
    DemoUserSpec(
        email="citizen.demo@orderflow.example",
        full_name="Rohan Sharma",
        role="citizen",
        status="active",
        phone="+91 90000 10003",
        preferred_language="hi",
    ),
)


DEMO_ADVOCATES: tuple[DemoAdvocateSpec, ...] = (
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.approved@orderflow.example",
            full_name="Adv. Ananya Menon",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20101",
        ),
        bar_council_id="BAR/DL/2026/00101",
        registration_number="DEL-ADV-2026-00101",
        bio=(
            "Constitutional and civil litigator with a focus on compliance-driven "
            "implementation of court directives. Advises municipal bodies and "
            "residents' associations on executing High Court orders on time."
        ),
        years_of_experience=11,
        languages=["en", "hi"],
        specializations=["constitutional", "civil"],
        jurisdictions=[
            {"level": "high_court", "name": "Delhi High Court", "state": "Delhi"},
            {"level": "supreme", "name": "Supreme Court of India", "state": "Delhi"},
        ],
        education=[
            {"institution": "Faculty of Law, Delhi University", "degree": "LL.B.", "year": 2012},
            {"institution": "Jindal Global Law School", "degree": "LL.M.", "year": 2014},
        ],
        notable_cases=[
            {
                "title": "Compensation directions for displaced residents",
                "court": "Delhi High Court",
                "year": 2024,
                "outcome": "Court-monitored payout timeline secured",
            },
            {
                "title": "Public-hospital staffing compliance petition",
                "court": "Delhi High Court",
                "year": 2022,
                "outcome": "Quarterly compliance reporting ordered",
            },
        ],
        consultation_fee_min_inr=2500,
        consultation_fee_max_inr=6000,
        availability={
            "days_of_week": ["Mon", "Wed", "Fri"],
            "time_slots": ["10:00-13:00", "16:00-18:00"],
            "lead_time_days": 2,
        },
        office_address=(
            "Chamber 214, Lawyers' Chambers Block II, Delhi High Court, "
            "Sher Shah Road, New Delhi 110003"
        ),
        verification_status="verified",
    ),
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.criminal@orderflow.example",
            full_name="Adv. Farhan Qureshi",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20133",
        ),
        bar_council_id="BAR/MH/2026/00133",
        registration_number="MAH-ADV-2026-00133",
        bio=(
            "Criminal and family law practitioner at the Bombay High Court. Handles "
            "bail, quashing petitions and maintenance matters, with a strong record "
            "in time-bound enforcement of family court orders."
        ),
        years_of_experience=14,
        languages=["en", "hi", "mr", "ur"],
        specializations=["criminal", "family"],
        jurisdictions=[
            {"level": "high_court", "name": "Bombay High Court", "state": "Maharashtra"},
            {"level": "district", "name": "Family Court, Bandra", "state": "Maharashtra"},
        ],
        education=[
            {"institution": "Government Law College, Mumbai", "degree": "LL.B.", "year": 2010},
        ],
        notable_cases=[
            {
                "title": "Enforcement of interim maintenance arrears",
                "court": "Family Court, Bandra",
                "year": 2023,
                "outcome": "Attachment order executed within 60 days",
            },
        ],
        consultation_fee_min_inr=3000,
        consultation_fee_max_inr=8000,
        availability={
            "days_of_week": ["Tue", "Thu", "Sat"],
            "time_slots": ["11:00-14:00"],
            "lead_time_days": 1,
        },
        office_address="Office 7, 3rd Floor, Fort Chambers, Dr. D.N. Road, Fort, Mumbai 400001",
        verification_status="verified",
    ),
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.tax@orderflow.example",
            full_name="Adv. Priya Natarajan",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20145",
        ),
        bar_council_id="BAR/TN/2026/00145",
        registration_number="TN-ADV-2026-00145",
        bio=(
            "Tax and corporate counsel at the Madras High Court. Represents MSMEs in "
            "GST and income-tax disputes and tracks refund orders through to payment."
        ),
        years_of_experience=9,
        languages=["en", "ta"],
        specializations=["tax", "corporate"],
        jurisdictions=[
            {"level": "high_court", "name": "Madras High Court", "state": "Tamil Nadu"},
            {"level": "tribunal", "name": "Income Tax Appellate Tribunal, Chennai"},
        ],
        education=[
            {"institution": "School of Excellence in Law, Chennai", "degree": "B.Com. LL.B.", "year": 2015},
        ],
        notable_cases=[
            {
                "title": "Delayed GST refund for an export unit",
                "court": "Madras High Court",
                "year": 2024,
                "outcome": "Refund released with statutory interest",
            },
        ],
        consultation_fee_min_inr=3500,
        consultation_fee_max_inr=9000,
        availability={
            "days_of_week": ["Mon", "Tue", "Thu"],
            "time_slots": ["15:00-18:00"],
            "lead_time_days": 3,
        },
        office_address="No. 18, 2nd Floor, Law Chambers, NSC Bose Road, Parrys, Chennai 600001",
        verification_status="verified",
    ),
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.ipr@orderflow.example",
            full_name="Adv. Sandeep Banerjee",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20152",
        ),
        bar_council_id="BAR/WB/2026/00152",
        registration_number="WB-ADV-2026-00152",
        bio=(
            "Intellectual property and commercial litigator at the Calcutta High Court. "
            "Works on trademark, copyright and licensing disputes for publishers and "
            "start-ups."
        ),
        years_of_experience=12,
        languages=["en", "bn", "hi"],
        specializations=["ipr", "corporate"],
        jurisdictions=[
            {"level": "high_court", "name": "Calcutta High Court", "state": "West Bengal"},
        ],
        education=[
            {"institution": "WBNUJS Kolkata", "degree": "B.A. LL.B.", "year": 2012},
        ],
        notable_cases=[
            {
                "title": "Trademark injunction for a regional publisher",
                "court": "Calcutta High Court",
                "year": 2023,
                "outcome": "Permanent injunction and costs awarded",
            },
        ],
        consultation_fee_min_inr=4000,
        consultation_fee_max_inr=10000,
        availability={
            "days_of_week": ["Wed", "Fri"],
            "time_slots": ["10:30-13:30"],
            "lead_time_days": 2,
        },
        office_address=(
            "Room 32, Bar Library Annexe, 3 Old Post Office Street, Kolkata 700001"
        ),
        verification_status="verified",
    ),
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.family@orderflow.example",
            full_name="Adv. Kavita Rathore",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20160",
        ),
        bar_council_id="BAR/RJ/2026/00160",
        registration_number="RJ-ADV-2026-00160",
        bio=(
            "Family and consumer law advocate at the Jaipur district courts. Helps "
            "citizens with consumer complaints, tenancy and family settlements, and "
            "offers consultations in Hindi."
        ),
        years_of_experience=7,
        languages=["hi", "en"],
        specializations=["family", "consumer"],
        jurisdictions=[
            {"level": "district", "name": "District Court, Jaipur", "state": "Rajasthan"},
            {"level": "other", "name": "District Consumer Commission, Jaipur", "state": "Rajasthan"},
        ],
        education=[
            {"institution": "University of Rajasthan", "degree": "LL.B.", "year": 2017},
        ],
        notable_cases=[
            {
                "title": "Builder delay compensation for home buyers",
                "court": "District Consumer Commission, Jaipur",
                "year": 2024,
                "outcome": "Refund with 9% interest ordered",
            },
        ],
        consultation_fee_min_inr=1000,
        consultation_fee_max_inr=3000,
        availability={
            "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "time_slots": ["17:00-19:00"],
            "lead_time_days": 1,
        },
        office_address=(
            "B-12, Advocates' Chambers, District Court Complex, Bani Park, Jaipur 302016"
        ),
        verification_status="verified",
    ),
    DemoAdvocateSpec(
        user=DemoUserSpec(
            email="adv.pending@orderflow.example",
            full_name="Adv. Raghav Kulkarni",
            role="advocate",
            status="pending_verification",
            phone="+91 90000 20127",
        ),
        bar_council_id="BAR/KA/2026/00127",
        registration_number="KAR-ADV-2026-00127",
        bio=(
            "Labour and consumer law practitioner handling state-level litigation "
            "for service and compliance matters."
        ),
        years_of_experience=6,
        languages=["en", "kn", "hi"],
        specializations=["labour", "consumer"],
        jurisdictions=[
            {"level": "high_court", "name": "Karnataka High Court", "state": "Karnataka"}
        ],
        education=[
            {"institution": "NLSIU Bengaluru", "degree": "B.A. LL.B.", "year": 2018}
        ],
        notable_cases=[],
        consultation_fee_min_inr=1800,
        consultation_fee_max_inr=4200,
        availability={
            "days_of_week": ["Tue", "Thu"],
            "time_slots": ["10:00-12:00"],
        },
        office_address=(
            "No. 45, 1st Floor, Advocates' Association Building, High Court Road, "
            "Bengaluru 560001"
        ),
        verification_status="pending",
    ),
)


def _is_seeded(user: UserRecord) -> bool:
    return user.profile_metadata.get("seed_source") == SEED_SOURCE


def _ensure_user(spec: DemoUserSpec) -> tuple[UserRecord, bool]:
    found = user_persistence.get_user_by_email(spec.email)
    if found is not None:
        user = found[0]
        if _is_seeded(user):
            # Refresh descriptive fields only; never password, role or status.
            user = (
                user_persistence.update_user_fields(
                    user.id,
                    full_name=spec.full_name,
                    phone=spec.phone,
                    preferred_language=spec.preferred_language,
                )
                or user
            )
        return user, False

    user = user_persistence.insert_user(
        email=spec.email,
        password_hash=hash_password(DEMO_PASSWORD),
        role=spec.role,
        status=spec.status,
        full_name=spec.full_name,
        phone=spec.phone,
        preferred_language=spec.preferred_language,
        profile_metadata={"seed_source": SEED_SOURCE, "demo": True},
    )
    return user, True


def _ensure_advocate_profile(
    spec: DemoAdvocateSpec,
    *,
    reviewer_user_id: UUID,
) -> tuple[bool, bool]:
    """Returns (created_profile, verification_applied)."""
    user, _ = _ensure_user(spec.user)
    profile_fields: dict[str, Any] = {
        "registration_number": spec.registration_number,
        "bio": spec.bio,
        "years_of_experience": spec.years_of_experience,
        "languages": spec.languages,
        "specializations": spec.specializations,
        "jurisdictions": spec.jurisdictions,
        "education": spec.education,
        "notable_cases": spec.notable_cases,
        "consultation_fee_min_inr": spec.consultation_fee_min_inr,
        "consultation_fee_max_inr": spec.consultation_fee_max_inr,
        "availability": spec.availability,
        "contact_preferences": spec.contact_preferences,
        "office_address": spec.office_address,
    }

    if user_persistence.get_advocate_profile(user.id) is not None:
        if _is_seeded(user):
            user_persistence.update_advocate_profile(user.id, **profile_fields)
        return False, False

    user_persistence.insert_advocate_profile(
        user_id=user.id,
        bar_council_id=spec.bar_council_id,
        photo_url=None,
        **profile_fields,
    )

    # Apply the initial verification state only when the profile is first
    # created, so reruns never overwrite moderation done by reviewers.
    if spec.verification_status == "verified":
        user_persistence.set_advocate_verification(
            user.id,
            status="verified",
            verified_by_user_id=reviewer_user_id,
            rejection_reason=None,
        )
        return True, True
    return True, False


def main() -> int:
    created_users = 0
    created_profiles = 0
    applied_verification = 0

    reviewer, created = _ensure_user(GOVERNMENT_REVIEWER)
    created_users += int(created)

    for spec in DEMO_STAFF:
        _, created = _ensure_user(spec)
        created_users += int(created)

    for spec in DEMO_ADVOCATES:
        had_user = user_persistence.get_user_by_email(spec.user.email) is not None
        created_profile, verification_applied = _ensure_advocate_profile(
            spec, reviewer_user_id=reviewer.id
        )
        created_users += int(not had_user)
        created_profiles += int(created_profile)
        applied_verification += int(verification_applied)

    print(
        "Demo seeding complete: "
        f"{created_users} user(s) created, "
        f"{created_profiles} advocate profile(s) created, "
        f"{applied_verification} approval(s) applied; "
        "existing demo profiles refreshed."
    )
    print(f"All demo accounts use password: {DEMO_PASSWORD}")
    for spec in (GOVERNMENT_REVIEWER, *DEMO_STAFF, *(a.user for a in DEMO_ADVOCATES)):
        print(f"  {spec.role:<11} {spec.email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
