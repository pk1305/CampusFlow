from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

# Point tests to an isolated temporary SQLite database and upload directory
_TMP_DIR = tempfile.mkdtemp(prefix="campusflow_test_")
os.environ["APP_ENV"] = "testing"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR, 'test.db').as_posix()}"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(_TMP_DIR, "uploads"))

BACKEND_PATH = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_PATH))

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine
from app.main import app
from app.seed import DEMO_PASSWORD, seed_database


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    with TestClient(app) as tc:
        yield tc


def _login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_catalog(client: TestClient):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    docs = client.get("/api/v1/document-types")
    assert docs.status_code == 200
    assert len(docs.json()) >= 14


def test_invalid_login_and_student_registration(client: TestClient):
    bad = client.post("/api/v1/auth/login", json={"email": "pooja.sharma@alderwood.edu", "password": "wrong"})
    assert bad.status_code == 401

    depts = client.get("/api/v1/departments").json()
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.student@alderwood.edu",
            "full_name": "Kavya Nair",
            "password": "SafePassword@123",
            "registration_number": "AWU2026CSE999",
            "department_id": depts[0]["id"],
            "degree_programme": "B.Tech",
            "year": 1,
            "semester": 1,
        },
    )
    assert reg.status_code == 201, reg.text
    dev_token = reg.json().get("dev_verification_token")
    assert dev_token
    ver = client.post("/api/v1/auth/verify-email", json={"token": dev_token})
    assert ver.status_code == 200


def test_full_end_to_end_bonafide_lifecycle_and_privacy(client: TestClient):
    pooja_hdr = _login(client, "pooja.sharma@alderwood.edu")
    aarav_hdr = _login(client, "aarav.mehta@alderwood.edu")
    advisor_hdr = _login(client, "meera.nair@alderwood.edu")
    coord_hdr = _login(client, "arjun.menon@alderwood.edu")
    admin_hdr = _login(client, "admin@alderwood.edu")

    bona_type = [d for d in client.get("/api/v1/document-types").json() if d["code"] == "bonafide"][0]

    # 1. Create draft
    created = client.post(
        "/api/v1/requests",
        headers=pooja_hdr,
        json={
            "document_type_id": bona_type["id"],
            "purpose_summary": "Scholarship verification test",
            "field_values": {"purpose": "Scholarship verification", "addressed_to": "National Scholarship Desk"},
        },
    )
    assert created.status_code == 201, created.text
    req_id = created.json()["id"]

    # 2. Reject spoofed/invalid file upload (magic bytes mismatch)
    bad_upload = client.post(
        f"/api/v1/requests/{req_id}/documents",
        headers=pooja_hdr,
        data={"doc_key": "student_id"},
        files={"file": ("fake.pdf", b"not-a-real-pdf-content", "application/pdf")},
    )
    assert bad_upload.status_code == 400

    # 3. Upload valid minimal PDF
    valid_pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    good_upload = client.post(
        f"/api/v1/requests/{req_id}/documents",
        headers=pooja_hdr,
        data={"doc_key": "student_id"},
        files={"file": ("student_id.pdf", valid_pdf, "application/pdf")},
    )
    assert good_upload.status_code == 201, good_upload.text
    doc_id = good_upload.json()["id"]

    # 4. Submit request
    sub = client.post(f"/api/v1/requests/{req_id}/submit", headers=pooja_hdr)
    assert sub.status_code == 200, sub.text
    data = sub.json()
    assert data["status"] == "under_review"
    stage1 = data["approval_assignments"][0]
    stage2 = data["approval_assignments"][1]
    stage3 = data["approval_assignments"][2]

    # 5. Cross-student authorization check: Aarav must NOT access Pooja's request or file
    assert client.get(f"/api/v1/requests/{req_id}", headers=aarav_hdr).status_code == 403
    assert client.get(f"/api/v1/requests/{req_id}/documents/{doc_id}/download", headers=aarav_hdr).status_code == 403

    # 6. Advisor approves with a confidential internal note
    secret_note = "CONFIDENTIAL_INTERNAL_ADVISOR_NOTE_XYZ"
    adv_ok = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=advisor_hdr,
        json={
            "decision": "approve",
            "expected_version": data["version"],
            "student_visible_remarks": "Enrollment verified.",
            "internal_notes": secret_note,
        },
    )
    assert adv_ok.status_code == 200, adv_ok.text

    # Student MUST NEVER see confidential internal notes
    student_view = client.get(f"/api/v1/requests/{req_id}", headers=pooja_hdr).json()
    assert secret_note not in str(student_view)

    # Duplicate approval attempt MUST fail with 409
    dup = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=advisor_hdr,
        json={"decision": "approve"},
    )
    assert dup.status_code == 409

    # 7. Stale optimistic concurrency check MUST fail with 409
    stale = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage2['id']}/decide",
        headers=coord_hdr,
        json={"decision": "approve", "expected_version": 1},
    )
    assert stale.status_code == 409

    # 8. Department office & Admin approve
    v_now = adv_ok.json()["version"]
    s2 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage2['id']}/decide",
        headers=coord_hdr,
        json={"decision": "approve", "expected_version": v_now},
    )
    assert s2.status_code == 200, s2.text

    s3 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage3['id']}/decide",
        headers=admin_hdr,
        json={"decision": "approve", "expected_version": s2.json()["version"]},
    )
    assert s3.status_code == 200, s3.text
    assert s3.json()["status"] == "approved"

    # 9. Admin issues final PDF with QR code
    issued = client.post(
        f"/api/v1/requests/{req_id}/issue-document",
        headers=admin_hdr,
        json={
            "signatory_name": "Priya Kapoor",
            "signatory_title": "Assistant Registrar",
            "signature_status": "system_generated",
        },
    )
    assert issued.status_code == 201, issued.text
    ver_code = issued.json()["verification_code"]

    # 10. Student downloads PDF & cannot withdraw after issuance
    dl = client.get(f"/api/v1/requests/{req_id}/issued-document/download", headers=pooja_hdr)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")

    wd = client.post(f"/api/v1/requests/{req_id}/withdraw", headers=pooja_hdr, json={"reason": "Oops"})
    assert wd.status_code == 409

    # 11. Public QR verification reveals ONLY minimal info (no email, no reg no.)
    pub = client.get(f"/api/v1/verify/{ver_code}")
    assert pub.status_code == 200
    pub_json = pub.json()
    assert pub_json["valid"] is True
    assert "pooja.sharma@alderwood.edu" not in str(pub_json)
    assert "AWU2023CSE042" not in str(pub_json)


def test_correction_request_and_delegation_and_no_alternate_escalation(client: TestClient):
    pooja_hdr = _login(client, "pooja.sharma@alderwood.edu")
    aarav_hdr = _login(client, "aarav.mehta@alderwood.edu")
    advisor_hdr = _login(client, "meera.nair@alderwood.edu")

    # A) Incomplete application -> request changes -> resubmission
    leave_type = [d for d in client.get("/api/v1/document-types").json() if d["code"] == "leave_application"][0]
    today = date.today().isoformat()
    created = client.post(
        "/api/v1/requests",
        headers=pooja_hdr,
        json={
            "document_type_id": leave_type["id"],
            "purpose_summary": "Family function",
            "field_values": {
                "leave_type": "Personal leave",
                "start_date": today,
                "end_date": today,
                "duration_days": "1",
                "reason": "Attending sister's graduation.",
            },
            "submit_immediately": True,
        },
    )
    assert created.status_code == 201, created.text
    rid = created.json()["id"]
    a1 = created.json()["approval_assignments"][0]

    chg = client.post(
        f"/api/v1/requests/{rid}/assignments/{a1['id']}/decide",
        headers=advisor_hdr,
        json={
            "decision": "request_changes",
            "student_visible_remarks": "Please confirm your return date.",
            "requested_fields": ["end_date"],
        },
    )
    assert chg.status_code == 200
    assert chg.json()["status"] == "awaiting_student_action"

    resub = client.post(
        f"/api/v1/requests/{rid}/resubmit",
        headers=pooja_hdr,
        json={"field_values": {"end_date": (date.today() + timedelta(days=1)).isoformat()}},
    )
    assert resub.status_code == 200
    assert resub.json()["revision_number"] == 2
    assert resub.json()["status"] == "resubmitted"

    # B) Unavailable approver with NO alternate (Prof. Siddharth Iyer is Aarav's advisor) -> MUST escalate, NEVER auto-approve
    aarav_req = client.post(
        "/api/v1/requests",
        headers=aarav_hdr,
        json={
            "document_type_id": leave_type["id"],
            "purpose_summary": "Medical checkup",
            "field_values": {
                "leave_type": "Medical leave",
                "start_date": today,
                "end_date": today,
                "duration_days": "1",
                "reason": "Routine medical appointment.",
            },
            "submit_immediately": True,
        },
    )
    assert aarav_req.status_code == 201, aarav_req.text
    assert aarav_req.json()["status"] == "escalated"
    assert aarav_req.json()["is_escalated"] is True


def test_admin_dynamic_service_and_escalation_sweep_idempotent(client: TestClient):
    admin_hdr = _login(client, "admin@alderwood.edu")
    new_svc = client.post(
        "/api/v1/document-types",
        headers=admin_hdr,
        json={
            "code": "library_clearance_test",
            "name": "Library Clearance Test",
            "category": "Campus Life",
            "short_description": "Confirm zero pending library books.",
            "estimated_days": 2,
        },
    )
    assert new_svc.status_code == 201, new_svc.text

    s1 = client.post("/api/v1/admin/run-escalation-sweep", headers=admin_hdr)
    assert s1.status_code == 200
    # Second immediate sweep should not duplicate escalations
    s2 = client.post("/api/v1/admin/run-escalation-sweep", headers=admin_hdr)
    assert s2.status_code == 200
    assert s2.json()["escalations_created"] == 0


def test_strict_approval_authorization_and_inbox_isolation(client: TestClient):
    """Mandatory Tests 1-8 covering Bonafide & global workflow authorization."""
    pooja_hdr = _login(client, "pooja.sharma@alderwood.edu")
    advisor_hdr = _login(client, "meera.nair@alderwood.edu")  # Pooja's academic advisor
    hod_hdr = _login(client, "hod.cse@alderwood.edu")         # Dr. Kavita Rao (HOD)
    coord_hdr = _login(client, "arjun.menon@alderwood.edu")   # Dr. Arjun Menon (Dept Office)
    admin_hdr = _login(client, "admin@alderwood.edu")         # Priya Kapoor (Admin Officer)
    aarav_hdr = _login(client, "aarav.mehta@alderwood.edu")   # Unauthorized student

    bona_type = [d for d in client.get("/api/v1/document-types").json() if d["code"] == "bonafide"][0]

    # Create & submit a fresh bonafide request (with Dr. Kavita Rao specifically tested via a student assigned to her)
    created = client.post(
        "/api/v1/requests",
        headers=pooja_hdr,
        json={
            "document_type_id": bona_type["id"],
            "purpose_summary": "Strict authorization verification",
            "field_values": {"purpose": "External exam registration", "addressed_to": "Exam Board"},
        },
    )
    assert created.status_code == 201, created.text
    req_id = created.json()["id"]
    valid_pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    up = client.post(
        f"/api/v1/requests/{req_id}/documents",
        headers=pooja_hdr,
        data={"doc_key": "student_id"},
        files={"file": ("id.pdf", valid_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    sub = client.post(f"/api/v1/requests/{req_id}/submit", headers=pooja_hdr)
    assert sub.status_code == 200
    s_data = sub.json()
    stage1, stage2, stage3 = s_data["approval_assignments"]

    # Inbox visibility check: ONLY stage 1 assignee (Dr. Meera Nair) sees it in pending inbox
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=advisor_hdr).json())
    assert not any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=coord_hdr).json())
    assert not any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=admin_hdr).json())
    assert not any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=hod_hdr).json())
    # Monitoring view STILL works read-only for admin & HOD
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=all", headers=admin_hdr).json())
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=department", headers=hod_hdr).json())
    admin_mon = client.get(f"/api/v1/requests/{req_id}", headers=admin_hdr).json()
    assert admin_mon["approval_assignments"][0]["can_act"] is False

    # Test 1: Priya Kapoor (Admin) attempts to approve Academic Advisor stage -> 403 Forbidden
    r_admin_try = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=admin_hdr,
        json={"decision": "approve", "expected_version": s_data["version"]},
    )
    assert r_admin_try.status_code == 403, r_admin_try.text

    # HOD also cannot bypass and approve Academic Advisor stage -> 403 Forbidden
    r_hod_try = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=hod_hdr,
        json={"decision": "approve", "expected_version": s_data["version"]},
    )
    assert r_hod_try.status_code == 403, r_hod_try.text

    # Test 7: Unauthorized student directly calls approval API -> 403 Forbidden
    r_student_try = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=aarav_hdr,
        json={"decision": "approve"},
    )
    assert r_student_try.status_code == 403

    # Future stage cannot be approved even by its own assignee -> 409 Conflict
    r_future = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage2['id']}/decide",
        headers=coord_hdr,
        json={"decision": "approve"},
    )
    assert r_future.status_code == 409

    # Test 2: Assigned Academic Advisor approves stage 1 -> Success
    r_s1 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage1['id']}/decide",
        headers=advisor_hdr,
        json={"decision": "approve", "expected_version": s_data["version"]},
    )
    assert r_s1.status_code == 200, r_s1.text
    # Removed from advisor pending inbox, added to advisor completed, appears in Arjun's pending inbox
    assert not any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=advisor_hdr).json())
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=completed_reviews", headers=advisor_hdr).json())
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=coord_hdr).json())
    assert not any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=admin_hdr).json())

    # Test 3: Dr. Kavita Rao (HOD) attempts to approve Department Office stage assigned to Dr. Arjun Menon -> 403 Forbidden
    r_hod_stage2 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage2['id']}/decide",
        headers=hod_hdr,
        json={"decision": "approve", "expected_version": r_s1.json()["version"]},
    )
    assert r_hod_stage2.status_code == 403, r_hod_stage2.text

    # Test 4: Dr. Arjun Menon approves his assigned Department Office stage -> Success
    r_s2 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage2['id']}/decide",
        headers=coord_hdr,
        json={"decision": "approve", "expected_version": r_s1.json()["version"]},
    )
    assert r_s2.status_code == 200, r_s2.text
    assert any(r["id"] == req_id for r in client.get("/api/v1/requests?scope=inbox", headers=admin_hdr).json())

    # Test 5: Priya Kapoor approves now-active Administrative Issuance stage -> Success
    r_s3 = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage3['id']}/decide",
        headers=admin_hdr,
        json={"decision": "approve", "expected_version": r_s2.json()["version"]},
    )
    assert r_s3.status_code == 200, r_s3.text
    assert r_s3.json()["status"] == "approved"

    # Test 6: Repeat approval on already-completed stage -> 409 Conflict
    r_dup = client.post(
        f"/api/v1/requests/{req_id}/assignments/{stage3['id']}/decide",
        headers=admin_hdr,
        json={"decision": "approve"},
    )
    assert r_dup.status_code == 409

    # Test 8: Student tracking page returns accurate separated identities & verified roles
    track = client.get(f"/api/v1/requests/{req_id}", headers=pooja_hdr).json()
    stages_out = track["approval_assignments"]
    assert stages_out[0]["assigned_user_name"] == "Dr. Meera Nair"
    assert stages_out[0]["decisions"][0]["decided_by_name"] == "Dr. Meera Nair"
    assert stages_out[0]["decisions"][0]["decided_by_role"] == "Academic Advisor"
    assert stages_out[0]["decisions"][0]["is_mismatched"] is False

    assert stages_out[1]["assigned_user_name"] == "Dr. Arjun Menon"
    assert stages_out[1]["decisions"][0]["decided_by_name"] == "Dr. Arjun Menon"
    assert stages_out[1]["decisions"][0]["decided_by_role"] == "Department Office"
    assert stages_out[1]["decisions"][0]["is_mismatched"] is False

    assert stages_out[2]["assigned_user_name"] == "Priya Kapoor"
    assert stages_out[2]["decisions"][0]["decided_by_name"] == "Priya Kapoor"
    assert stages_out[2]["decisions"][0]["decided_by_role"] == "Administrative Officer"
    assert stages_out[2]["decisions"][0]["is_mismatched"] is False

    # Global enforcement check: verify Internship NOC also blocks admin bypass!
    noc_type = [d for d in client.get("/api/v1/document-types").json() if d["code"] == "internship_noc"][0]
    noc_draft = client.post(
        "/api/v1/requests",
        headers=pooja_hdr,
        json={
            "document_type_id": noc_type["id"],
            "purpose_summary": "Global auth check NOC",
            "field_values": {
                "organization": "Acme Labs",
                "role_title": "Intern",
                "start_date": date.today().isoformat(),
                "end_date": (date.today() + timedelta(days=30)).isoformat(),
                "location_mode": "Remote",
            },
        },
    ).json()
    client.post(
        f"/api/v1/requests/{noc_draft['id']}/documents",
        headers=pooja_hdr,
        data={"doc_key": "offer_letter"},
        files={"file": ("offer.pdf", valid_pdf, "application/pdf")},
    )
    noc_sub = client.post(f"/api/v1/requests/{noc_draft['id']}/submit", headers=pooja_hdr).json()
    noc_s1 = noc_sub["approval_assignments"][0]
    assert client.post(
        f"/api/v1/requests/{noc_draft['id']}/assignments/{noc_s1['id']}/decide",
        headers=admin_hdr,
        json={"decision": "approve", "expected_version": noc_sub["version"]},
    ).status_code == 403

