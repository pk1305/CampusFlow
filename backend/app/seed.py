"""Development-only demo seed data for CampusFlow (fictional Alderwood University).

NEVER enable SEED_DEMO_DATA in production with real student information.
Demo password for all seeded accounts: CampusFlow@2026
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import generate_verification_code, hash_password, utcnow
from app.models import (
    ApplicationFieldValue,
    ApplicationRevision,
    ApprovalAssignment,
    ApprovalDecision,
    ApprovalWorkflow,
    AuditLog,
    DelegationRecord,
    Department,
    DocumentRequest,
    DocumentTemplate,
    DocumentType,
    EscalationRecord,
    FacultyProfile,
    FormFieldDefinition,
    InstitutionalHoliday,
    InstitutionSettings,
    IssuedDocument,
    Notification,
    Role,
    StudentProfile,
    SupportingDocRequirement,
    User,
    UserRole,
    WorkflowStage,
    WorkflowVersion,
)
from app.services.calendar_service import add_working_days
from app.services.pdf_service import render_issued_document_pdf
from app.services.storage_service import generate_storage_key, get_storage

DEMO_PASSWORD = "CampusFlow@2026"


def _doc_catalog_definitions() -> list[dict]:
    return [
        {
            "code": "bonafide",
            "name": "Bonafide Certificate",
            "category": "Certificates",
            "short_description": "Official proof of active enrollment at the university for banks, passports, or scholarships.",
            "detailed_description": "Confirms your current enrollment, degree programme, department, and academic standing.",
            "icon_name": "GraduationCap",
            "estimated_days": 3,
            "is_popular": True,
            "eligibility_notes": "Open to all currently enrolled students without pending library or fee holds.",
            "fields": [
                ("purpose", "Purpose of certificate", "select", True, ["Passport application", "Education loan / Bank account", "Scholarship verification", "External exam registration", "Other"], True),
                ("addressed_to", "Addressed to (organization / office)", "text", False, None, False),
                ("remarks", "Additional remarks", "textarea", False, None, False),
            ],
            "docs": [
                ("student_id", "University ID card copy", "Clear scan or photo of your valid student ID.", True),
            ],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "dept_office", "Department Office Check", "Department Office", "department_office", 1, None),
                (3, "admin", "Administrative Issuance", "Administrative Office", "admin_office", 1, None),
            ],
            "template_heading": "BONAFIDE STUDENT CERTIFICATE",
            "template_body": (
                "This is to certify that {student_name} (Registration No.: {registration_number}) is a bonafide full-time student "
                "enrolled in the {degree_programme} programme, Department of {department_name}, currently in Year {year}, Semester {semester} "
                "at {institution_name}.\n\n"
                "This certificate is issued upon the student's request for the purpose of: {purpose}.\n\n"
                "Addressed to: {addressed_to}."
            ),
        },
        {
            "code": "internship_noc",
            "name": "Internship NOC",
            "category": "Career & Internships",
            "short_description": "No Objection Certificate to pursue an off-campus internship during semester breaks or term.",
            "detailed_description": "Coordinates advisor, internship coordinator, and HOD approvals before final issuance.",
            "icon_name": "Briefcase",
            "estimated_days": 5,
            "is_popular": True,
            "eligibility_notes": "Students must maintain satisfactory attendance and attach an offer letter from the host organization.",
            "fields": [
                ("organization", "Host organization name", "text", True, None, True),
                ("role_title", "Internship role / domain", "text", True, None, False),
                ("start_date", "Internship start date", "date", True, None, True),
                ("end_date", "Internship end date", "date", True, None, True),
                ("location_mode", "Mode of internship", "select", True, ["On-site", "Hybrid", "Remote"], False),
                ("remarks", "Additional remarks", "textarea", False, None, False),
            ],
            "docs": [
                ("offer_letter", "Internship offer letter", "Signed offer or selection email in PDF format.", True),
                ("parent_consent", "Parent / guardian consent (optional)", "Optional consent letter for outstation internships.", False),
            ],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "coordinator", "Internship Coordinator Verification", "Internship Coordinator", "internship_coordinator", 2, None),
                (3, "hod", "HOD Approval", "Head of Department", "hod", 1, None),
                (4, "admin", "NOC Issuance", "Administrative Office", "admin_office", 1, None),
            ],
            "template_heading": "NO OBJECTION CERTIFICATE — INTERNSHIP",
            "template_body": (
                "This is to confirm that {institution_name} has no objection to {student_name} "
                "(Registration No.: {registration_number}), Department of {department_name}, Year {year}, "
                "undertaking an internship at {organization} as {role_title} from {start_date} to {end_date} ({location_mode}).\n\n"
                "Academic obligations and examination schedules remain the student's responsibility."
            ),
        },
        {
            "code": "on_duty",
            "name": "On Duty Permission",
            "category": "Academic Permissions",
            "short_description": "Attendance exemption approval for representing the university at academic or cultural events.",
            "detailed_description": "Covers symposiums, workshops, sports meets, and research presentations.",
            "icon_name": "CalendarCheck",
            "estimated_days": 3,
            "is_popular": True,
            "eligibility_notes": "Submit at least 3 working days prior to the event with official invitation proof.",
            "fields": [
                ("event_name", "Event or programme name", "text", True, None, True),
                ("host_institution", "Organizing institution / venue", "text", True, None, True),
                ("start_date", "From date", "date", True, None, True),
                ("end_date", "To date", "date", True, None, True),
                ("duration_days", "Total working days", "number", True, None, True),
                ("remarks", "Classes missed / remarks", "textarea", False, None, False),
            ],
            "docs": [
                ("invitation", "Event invitation or registration proof", "Official brochure, invite, or confirmation email.", True),
            ],
            "stages": [
                (1, "advisor", "Faculty Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "dept_coord", "Department Coordinator Check", "Department Coordinator", "department_coordinator", 1, None),
                (3, "hod", "HOD Final Approval", "Head of Department", "hod", 1, None),
            ],
        },
        {
            "code": "noc_general",
            "name": "No Objection Certificate",
            "category": "Certificates",
            "short_description": "General institutional NOC for external projects, fellowships, travel, or passport renewal.",
            "icon_name": "FileCheck2",
            "estimated_days": 4,
            "is_popular": False,
            "eligibility_notes": "Clearly state the organization and dates requiring clearance.",
            "fields": [
                ("organization", "Organization / authority", "text", True, None, True),
                ("purpose", "Reason for NOC", "textarea", True, None, True),
                ("relevant_date", "Effective date", "date", False, None, False),
            ],
            "docs": [
                ("supporting_proof", "Supporting request letter", "Reference document from the requesting organization.", True),
            ],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "hod", "HOD Approval", "Head of Department", "hod", 2, None),
                (3, "admin", "Administrative Office Issuance", "Administrative Office", "admin_office", 1, None),
            ],
        },
        {
            "code": "hackathon",
            "name": "Hackathon Participation",
            "category": "Events & Visits",
            "short_description": "Permission and OD request to attend inter-collegiate or national hackathons.",
            "icon_name": "Lightbulb",
            "estimated_days": 3,
            "is_popular": True,
            "eligibility_notes": "Attach team selection confirmation or event pass.",
            "fields": [
                ("event_name", "Hackathon name", "text", True, None, True),
                ("organizer", "Organizer & venue", "text", True, None, True),
                ("start_date", "Start date", "date", True, None, True),
                ("end_date", "End date", "date", True, None, True),
                ("team_members", "Team members (if any)", "text", False, None, False),
            ],
            "docs": [
                ("selection_proof", "Shortlist / registration confirmation", "Screenshot or PDF confirming selection.", True),
            ],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "dept_coord", "Department Coordinator Review", "Department Coordinator", "department_coordinator", 1, None),
                (3, "hod", "HOD Approval", "Head of Department", "hod", 1, None),
            ],
        },
        {
            "code": "industrial_visit",
            "name": "Industrial Visit Permission",
            "category": "Events & Visits",
            "short_description": "Approval for guided factory, lab, or industry visits coordinated with your department.",
            "icon_name": "Building2",
            "estimated_days": 4,
            "is_popular": False,
            "fields": [
                ("organization", "Company / facility name", "text", True, None, True),
                ("visit_date", "Proposed visit date", "date", True, None, True),
                ("faculty_companion", "Accompanying faculty member", "text", True, None, False),
                ("remarks", "Learning objective", "textarea", False, None, False),
            ],
            "docs": [
                ("visit_letter", "Company confirmation letter", "Confirmation email or letter from the host.", True),
            ],
            "stages": [
                (1, "subject_fac", "Coordinating Faculty Check", "Coordinating Faculty", "subject_faculty", 2, None),
                (2, "hod", "HOD Approval", "Head of Department", "hod", 2, None),
            ],
        },
        {
            "code": "retest",
            "name": "Retest Permission",
            "category": "Examinations",
            "short_description": "Request a makeup internal assessment or retest due to medical or approved reasons.",
            "icon_name": "ClipboardEdit",
            "estimated_days": 5,
            "is_popular": True,
            "eligibility_notes": "Submit within 7 days of the missed assessment with medical or valid supporting proof.",
            "fields": [
                ("course_code", "Course code & title", "text", True, None, True),
                ("exam_date", "Original assessment date", "date", True, None, True),
                ("reason", "Reason for missing assessment", "textarea", True, None, True),
            ],
            "docs": [
                ("medical_proof", "Medical or supporting certificate", "Doctor note or official proof.", True),
            ],
            "stages": [
                (1, "subject_fac", "Subject Faculty Review", "Subject Faculty", "subject_faculty", 2, None),
                (2, "advisor", "Academic Advisor Endorsement", "Academic Advisor", "academic_advisor", 1, None),
                (3, "hod", "Department Authority Review", "Head of Department", "hod", 1, None),
                (4, "exam_office", "Examination Office Scheduling", "Examination Office", "examination_office", 2, None),
            ],
        },
        {
            "code": "leave_application",
            "name": "Leave Application",
            "category": "Academic Permissions",
            "short_description": "Apply for medical, family, or personal leave during an ongoing academic term.",
            "icon_name": "SunMedium",
            "estimated_days": 2,
            "is_popular": True,
            "fields": [
                ("leave_type", "Leave category", "select", True, ["Medical leave", "Family emergency", "Personal leave", "Religious observance"], True),
                ("start_date", "From date", "date", True, None, True),
                ("end_date", "To date", "date", True, None, True),
                ("duration_days", "Number of days", "number", True, None, True),
                ("reason", "Reason for leave", "textarea", True, None, True),
            ],
            "docs": [
                ("leave_proof", "Supporting document (required for medical leave > 2 days)", "Medical certificate if applicable.", False),
            ],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 1, None),
                (2, "hod", "HOD Approval (3+ days)", "Head of Department", "hod", 1, {"field": "duration_days", "op": "gte", "value": 3}),
            ],
        },
        {
            "code": "recommendation_letter",
            "name": "Recommendation Letter",
            "category": "Career & Internships",
            "short_description": "Request a formal academic recommendation letter for graduate school or fellowships.",
            "icon_name": "Mail",
            "estimated_days": 7,
            "is_popular": False,
            "fields": [
                ("target_institution", "University / fellowship name", "text", True, None, True),
                ("deadline_date", "Application deadline", "date", True, None, False),
                ("preferred_faculty", "Preferred faculty recommender", "text", True, None, True),
                ("highlights", "Key projects / achievements to highlight", "textarea", True, None, False),
            ],
            "docs": [
                ("resume", "Updated CV / Resume", "PDF format preferred.", True),
            ],
            "stages": [
                (1, "advisor", "Faculty Recommender Review", "Faculty Member", "academic_advisor", 4, None),
                (2, "dept_office", "Department Letterhead Verification", "Department Office", "department_office", 2, None),
            ],
        },
        {
            "code": "fee_certificate",
            "name": "Fee-Related Certificate",
            "category": "Certificates",
            "short_description": "Official fee structure, payment confirmation, or tuition expenditure statement.",
            "icon_name": "Receipt",
            "estimated_days": 3,
            "is_popular": False,
            "fields": [
                ("certificate_variant", "Statement type", "select", True, ["Annual fee structure", "Fee paid confirmation", "Scholarship adjustment letter"], True),
                ("academic_year", "Academic year", "text", True, None, True),
                ("purpose", "Purpose of statement", "text", True, None, False),
            ],
            "docs": [
                ("fee_receipt", "Latest payment receipt", "Optional copy to speed up verification.", False),
            ],
            "stages": [
                (1, "dept_office", "Student Accounts Verification", "Department Office", "department_office", 1, None),
                (2, "admin", "Administrative Office Issuance", "Administrative Office", "admin_office", 2, None),
            ],
        },
        {
            "code": "transcript",
            "name": "Academic Transcript",
            "category": "Examinations",
            "short_description": "Request an official semester-wise grade transcript for applications or employer verification.",
            "icon_name": "ScrollText",
            "estimated_days": 6,
            "is_popular": False,
            "fields": [
                ("copy_type", "Format requested", "select", True, ["Digital verified copy", "Sealed physical copy", "Both digital & physical"], True),
                ("semesters", "Semesters to include", "text", True, None, True),
                ("purpose", "Purpose", "text", True, None, False),
            ],
            "docs": [
                ("grade_check", "Latest portal grade summary (optional)", "Optional reference copy.", False),
            ],
            "stages": [
                (1, "dept_office", "Department Record Verification", "Department Office", "department_office", 2, None),
                (2, "exam_office", "Examination Office Audit", "Examination Office", "examination_office", 2, None),
                (3, "admin", "Official Transcript Issuance", "Administrative Office", "admin_office", 2, None),
            ],
        },
        {
            "code": "hostel_permission",
            "name": "Hostel Permission",
            "category": "Campus Life",
            "short_description": "Late entry, weekend out-pass, room change, or hostel stay extension requests.",
            "icon_name": "Home",
            "estimated_days": 2,
            "is_popular": False,
            "fields": [
                ("request_kind", "Permission type", "select", True, ["Weekend out-pass", "Late entry permission", "Holiday stay extension", "Room transfer inquiry"], True),
                ("start_date", "From date", "date", True, None, True),
                ("end_date", "To date", "date", False, None, False),
                ("reason", "Details / emergency contact", "textarea", True, None, True),
            ],
            "docs": [],
            "stages": [
                (1, "warden", "Hostel Warden Review", "Hostel Office", "hostel_warden", 1, None),
                (2, "advisor", "Advisor Notification", "Academic Advisor", "academic_advisor", 1, None),
            ],
        },
        {
            "code": "general_academic",
            "name": "General Academic Permission",
            "category": "Academic Permissions",
            "short_description": "Special academic approvals such as credit audit, lab access, or course add/drop support.",
            "icon_name": "BookOpenCheck",
            "estimated_days": 4,
            "is_popular": False,
            "fields": [
                ("subject_title", "Permission title", "text", True, None, True),
                ("details", "Detailed request", "textarea", True, None, True),
                ("remarks", "Any supporting context", "textarea", False, None, False),
            ],
            "docs": [],
            "stages": [
                (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 2, None),
                (2, "hod", "HOD Approval", "Head of Department", "hod", 2, None),
            ],
        },
        {
            "code": "other_request",
            "name": "Other Institutional Request",
            "category": "Campus Life",
            "short_description": "Any campus document or administrative clearance not listed under standard categories.",
            "icon_name": "FolderPlus",
            "estimated_days": 5,
            "is_popular": False,
            "fields": [
                ("request_title", "Request subject", "text", True, None, True),
                ("description", "Describe what you need", "textarea", True, None, True),
                ("target_office", "Suggested office (if known)", "text", False, None, False),
            ],
            "docs": [
                ("attachment", "Optional supporting file", "Attach any relevant letter or reference.", False),
            ],
            "stages": [
                (1, "advisor", "Initial Advisor Screening", "Academic Advisor", "academic_advisor", 2, None),
                (2, "admin", "Administrative Routing", "Administrative Office", "admin_office", 3, None),
            ],
        },
    ]


def seed_database(db: Session) -> None:
    if db.execute(select(Role.id).limit(1)).scalar_one_or_none():
        return  # Already seeded

    now = utcnow()
    today = now.date()

    # 1. Institution settings
    inst = InstitutionSettings(
        institution_name="Alderwood University",
        support_email="studentservices@alderwood.edu",
        support_phone="+1 (555) 014-8200",
        office_hours="Mon–Fri, 9:00 AM – 5:00 PM",
        working_days=[0, 1, 2, 3, 4],
    )
    db.add(inst)

    # 2. Roles
    roles: dict[str, Role] = {}
    for code, name, desc in [
        ("student", "Student", "Can submit and track document requests"),
        ("faculty", "Faculty Member", "Reviews and approves assigned student requests"),
        ("department_authority", "Department Authority", "HOD / coordinator overseeing departmental workflows"),
        ("admin", "Administrative Officer", "Configures services, workflows, users, and issues documents"),
    ]:
        r = Role(code=code, name=name, description=desc)
        db.add(r)
        roles[code] = r
    db.flush()

    # 3. Departments
    depts: dict[str, Department] = {}
    for code, name, loc, email in [
        ("CSE", "Computer Science & Engineering", "Academic Block A, Floor 2", "cse.office@alderwood.edu"),
        ("ECE", "Electronics & Communication", "Academic Block B, Floor 1", "ece.office@alderwood.edu"),
        ("DES", "Design & Architecture", "Studio Pavilion, East Wing", "design.office@alderwood.edu"),
        ("MECH", "Mechanical Engineering", "Workshop Hall, Floor 1", "mech.office@alderwood.edu"),
    ]:
        d = Department(code=code, name=name, office_location=loc, contact_email=email)
        db.add(d)
        depts[code] = d
    db.flush()

    pw_hash = hash_password(DEMO_PASSWORD)

    def make_user(email: str, name: str, role_codes: list[str], phone: str = "") -> User:
        u = User(
            email=email,
            full_name=name,
            password_hash=pw_hash,
            is_active=True,
            is_email_verified=True,
            phone=phone or None,
        )
        db.add(u)
        db.flush()
        for rc in role_codes:
            db.add(UserRole(user_id=u.id, role_id=roles[rc].id))
        return u

    # 4. Faculty, Department Authorities & Admins (fictional demo people)
    admin_user = make_user("admin@alderwood.edu", "Priya Kapoor", ["admin"], "+1 555-010-1001")
    db.add(FacultyProfile(
        user_id=admin_user.id, employee_id="AWU-ADM-001", department_id=depts["CSE"].id,
        designation="Assistant Registrar (Student Services)", office_room="Admin Wing 104",
        responsibilities=["admin_office", "examination_office"],
    ))

    hod_cse = make_user("hod.cse@alderwood.edu", "Dr. Kavita Rao", ["department_authority", "faculty"], "+1 555-010-2001")
    db.add(FacultyProfile(
        user_id=hod_cse.id, employee_id="AWU-CSE-001", department_id=depts["CSE"].id,
        designation="Professor & Head of Department", office_room="Block A 201",
        responsibilities=["hod"],
    ))
    depts["CSE"].hod_user_id = hod_cse.id

    advisor_cse = make_user("meera.nair@alderwood.edu", "Dr. Meera Nair", ["faculty"], "+1 555-010-2002")
    db.add(FacultyProfile(
        user_id=advisor_cse.id, employee_id="AWU-CSE-014", department_id=depts["CSE"].id,
        designation="Associate Professor & Academic Advisor", office_room="Block A 212",
        responsibilities=["academic_advisor", "department_coordinator", "hostel_warden"],
    ))

    coord_cse = make_user("arjun.menon@alderwood.edu", "Dr. Arjun Menon", ["faculty"], "+1 555-010-2003")
    db.add(FacultyProfile(
        user_id=coord_cse.id, employee_id="AWU-CSE-019", department_id=depts["CSE"].id,
        designation="Assistant Professor & Internship Coordinator", office_room="Block A 218",
        responsibilities=["internship_coordinator", "department_office"],
    ))

    # Faculty member who is temporarily unavailable WITH an active alternate (Dr. Arjun Menon)
    unavail_with_alt = make_user("rohan.kulkarni@alderwood.edu", "Prof. Rohan Kulkarni", ["faculty"])
    db.add(FacultyProfile(
        user_id=unavail_with_alt.id, employee_id="AWU-CSE-022", department_id=depts["CSE"].id,
        designation="Assistant Professor (Distributed Systems)", office_room="Block A 224",
        responsibilities=["subject_faculty"],
    ))

    # Faculty member who is unavailable with NO alternate (triggers safe escalation to HOD)
    unavail_no_alt = make_user("siddharth.iyer@alderwood.edu", "Prof. Siddharth Iyer", ["faculty"])
    db.add(FacultyProfile(
        user_id=unavail_no_alt.id, employee_id="AWU-ECE-009", department_id=depts["ECE"].id,
        designation="Associate Professor", office_room="Block B 108",
        responsibilities=["subject_faculty", "academic_advisor"],
    ))
    depts["ECE"].hod_user_id = hod_cse.id

    # 5. Students (fictional)
    pooja = make_user("pooja.sharma@alderwood.edu", "Pooja Sharma", ["student"], "+1 555-019-4001")
    pooja_prof = StudentProfile(
        user_id=pooja.id, registration_number="AWU2023CSE042", department_id=depts["CSE"].id,
        degree_programme="B.Tech in Computer Science", year=3, semester=6, section="A",
        batch="2023–2027", academic_advisor_id=advisor_cse.id, hostel_name="Maple Residence Hall",
    )
    db.add(pooja_prof)

    aarav = make_user("aarav.mehta@alderwood.edu", "Aarav Mehta", ["student"], "+1 555-019-4002")
    db.add(StudentProfile(
        user_id=aarav.id, registration_number="AWU2024ECE018", department_id=depts["ECE"].id,
        degree_programme="B.Tech in Electronics", year=2, semester=4, section="B",
        batch="2024–2028", academic_advisor_id=unavail_no_alt.id, hostel_name="Cedar Residence Hall",
    ))

    # 6. Delegations (unavailable approver scenarios)
    db.add(DelegationRecord(
        unavailable_user_id=unavail_with_alt.id,
        alternate_user_id=coord_cse.id,
        start_date=today - timedelta(days=2),
        end_date=today + timedelta(days=7),
        reason="Attending academic research symposium",
        delegation_permissions="approve_and_review",
        created_by_user_id=unavail_with_alt.id,
    ))
    db.add(DelegationRecord(
        unavailable_user_id=unavail_no_alt.id,
        alternate_user_id=None,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=5),
        reason="Unexpected medical leave (alternate pending HOD assignment)",
        delegation_permissions="approve_and_review",
        created_by_user_id=hod_cse.id,
    ))

    # 7. Institutional Holidays
    for offset_days, name, htype in [
        (5, "Mid-Semester Reading Day", "institutional"),
        (18, "Founders' Convocation Day", "institutional"),
        (34, "Spring Public Holiday", "public"),
        (55, "End-Semester Preparation Break", "exam_break"),
    ]:
        db.add(InstitutionalHoliday(
            holiday_date=today + timedelta(days=offset_days),
            name=name,
            holiday_type=htype,
        ))

    # 8. Document Types, Form Fields, Workflows, Templates
    doc_types: dict[str, DocumentType] = {}
    wf_versions: dict[str, WorkflowVersion] = {}
    templates: dict[str, DocumentTemplate] = {}

    for idx, spec in enumerate(_doc_catalog_definitions(), start=1):
        dt = DocumentType(
            code=spec["code"],
            name=spec["name"],
            category=spec["category"],
            short_description=spec["short_description"],
            detailed_description=spec.get("detailed_description"),
            icon_name=spec["icon_name"],
            estimated_days=spec["estimated_days"],
            eligibility_notes=spec.get("eligibility_notes"),
            is_popular=spec.get("is_popular", False),
            display_order=idx,
        )
        db.add(dt)
        db.flush()
        doc_types[spec["code"]] = dt

        for f_idx, fspec in enumerate(spec.get("fields", []), start=1):
            key, label, ftype, req, opts, affects = fspec
            db.add(FormFieldDefinition(
                document_type_id=dt.id, field_key=key, label=label, field_type=ftype,
                is_required=req, options=opts, affects_approval=affects, display_order=f_idx,
            ))

        for d_idx, dspec in enumerate(spec.get("docs", []), start=1):
            dkey, dname, ddesc, dreq = dspec
            db.add(SupportingDocRequirement(
                document_type_id=dt.id, doc_key=dkey, name=dname, description=ddesc,
                is_required=dreq, display_order=d_idx,
            ))

        wf = ApprovalWorkflow(
            document_type_id=dt.id, name=f"{dt.name} Workflow",
            description=f"Standard institutional routing for {dt.name}.",
            is_active=True, active_version_number=1,
        )
        db.add(wf)
        db.flush()
        ver = WorkflowVersion(
            workflow_id=wf.id, version_number=1, is_published=True,
            change_summary="Initial institutional policy version",
            created_by_user_id=admin_user.id,
        )
        db.add(ver)
        db.flush()
        wf_versions[spec["code"]] = ver

        for s_order, s_key, s_name, s_office, s_role, s_sla, s_cond in spec["stages"]:
            db.add(WorkflowStage(
                workflow_version_id=ver.id, stage_order=s_order, stage_key=s_key,
                stage_name=s_name, office_label=s_office, approver_role_type=s_role,
                sla_working_days=s_sla, condition_json=s_cond,
            ))

        tpl = DocumentTemplate(
            document_type_id=dt.id,
            name=f"{dt.name} Standard Template",
            title_heading=spec.get("template_heading", dt.name.upper()),
            body_template=spec.get(
                "template_body",
                (
                    "This is to certify that {student_name} (Registration No.: {registration_number}), "
                    "Department of {department_name}, Year {year}, Semester {semester}, has been granted approval "
                    "for {reference_number} regarding: {purpose_summary}."
                ),
            ),
            signatory_title="Assistant Registrar, Student Services",
        )
        db.add(tpl)
        db.flush()
        templates[spec["code"]] = tpl

    db.flush()

    # 9. Rich sample requests spanning every key workflow state & edge case
    def add_req(
        ref: str, student: User, dept: Department, code: str, status: str, purpose: str,
        fields: dict[str, str], days_ago: int, office: str | None = None,
        is_escalated: bool = False, priority: str = "normal",
    ) -> DocumentRequest:
        sub_at = now - timedelta(days=days_ago) if status != "draft" else None
        req = DocumentRequest(
            reference_number=ref,
            student_id=student.id,
            department_id=dept.id,
            document_type_id=doc_types[code].id,
            workflow_version_id=wf_versions[code].id if status != "draft" else None,
            status=status,
            priority=priority,
            purpose_summary=purpose,
            submitted_at=sub_at,
            estimated_completion_date=add_working_days(sub_at or now, doc_types[code].estimated_days, db) if sub_at else None,
            current_office_label=office,
            is_escalated=is_escalated,
        )
        db.add(req)
        db.flush()
        for k, v in fields.items():
            db.add(ApplicationFieldValue(request_id=req.id, field_key=k, value_text=v))
        if status != "draft":
            db.add(ApplicationRevision(
                request_id=req.id, revision_number=1,
                snapshot_json={"purpose_summary": purpose, "field_values": fields},
                change_note="Initial application submitted", created_by_user_id=student.id,
            ))
        return req

    # A) Completed & Issued Bonafide Certificate (with real PDF & QR verification!)
    r_bona = add_req(
        "CF-2026-BONA-1042", pooja, depts["CSE"], "bonafide", "document_ready",
        "Passport application",
        {"purpose": "Passport application", "addressed_to": "Regional Passport Office", "remarks": "Needed for renewal appointment next month."},
        days_ago=6, office="Ready to download",
    )
    r_bona.completed_at = now - timedelta(days=2)
    bona_assignments = [
        (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", advisor_cse, 5, "Approved — active enrollment verified."),
        (2, "dept_office", "Department Office Check", "Department Office", "department_office", coord_cse, 4, "No pending department dues."),
        (3, "admin", "Administrative Issuance", "Administrative Office", "admin_office", admin_user, 2, "Ready for certificate generation."),
    ]
    hist_for_pdf = []
    for order, key, name, office, rtype, assignee, d_ago, msg in bona_assignments:
        a = ApprovalAssignment(
            request_id=r_bona.id, stage_order=order, stage_key=key, stage_name=name,
            office_label=office, approver_role_type=rtype, assigned_user_id=assignee.id,
            status="approved", sla_working_days=1, activated_at=now - timedelta(days=d_ago + 1),
            decided_at=now - timedelta(days=d_ago), student_visible_message=msg,
        )
        db.add(a)
        db.flush()
        verified_role = {"academic_advisor": "Academic Advisor", "department_office": "Department Office", "admin_office": "Administrative Officer"}.get(rtype, office)
        db.add(ApprovalDecision(
            assignment_id=a.id, request_id=r_bona.id,
            assigned_user_id=assignee.id, required_role_type=rtype,
            decided_by_user_id=assignee.id, decided_by_role=verified_role,
            is_delegated=False,
            decision="approved", student_visible_remarks=msg,
            internal_notes="Verified against semester 6 enrollment ledger.",
        ))
        hist_for_pdf.append({"stage_name": name, "office_label": office, "decided_at": a.decided_at.strftime("%d %b %Y")})

    # Render actual PDF for demo issued document
    ver_code = "CFV-AWU6-2026-DEMO"
    doc_ref = "DOC-2026-BONA-1042"
    pdf_bytes = render_issued_document_pdf(
        request=r_bona, student=pooja, student_profile=pooja_prof,
        department=depts["CSE"], doc_type=doc_types["bonafide"],
        template=templates["bonafide"], institution=inst,
        document_reference_number=doc_ref, verification_code=ver_code,
        signatory_name=admin_user.full_name, signatory_title="Assistant Registrar, Student Services",
        signature_status="system_generated", issued_at=r_bona.completed_at,
        approval_history=hist_for_pdf,
    )
    storage = get_storage()
    skey = generate_storage_key(f"issued/{r_bona.id}", "pdf")
    storage.save(skey, pdf_bytes, "application/pdf")
    db.add(IssuedDocument(
        request_id=r_bona.id, template_id=templates["bonafide"].id,
        document_reference_number=doc_ref, verification_code=ver_code,
        storage_key=skey, storage_backend=storage.name,
        signature_status="system_generated", signatory_name=admin_user.full_name,
        signatory_title="Assistant Registrar, Student Services",
        issued_by_user_id=admin_user.id, issued_at=r_bona.completed_at,
        sha256_checksum=hashlib.sha256(pdf_bytes).hexdigest(), download_count=1,
    ))

    # B) Internship NOC — Currently at HOD Approval
    r_noc = add_req(
        "CF-2026-INTE-2084", pooja, depts["CSE"], "internship_noc", "awaiting_approval",
        "Summer software engineering internship at Verdant Systems",
        {
            "organization": "Verdant Systems Labs", "role_title": "Product Engineering Intern",
            "start_date": (today + timedelta(days=25)).isoformat(),
            "end_date": (today + timedelta(days=85)).isoformat(),
            "location_mode": "Hybrid",
        },
        days_ago=3, office="Head of Department", priority="urgent",
    )
    r_noc.current_stage_order = 3
    for order, key, name, office, rtype, assignee, st, msg, d_due in [
        (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", advisor_cse, "approved", "Your academic advisor has approved your request.", -2),
        (2, "coordinator", "Internship Coordinator Verification", "Internship Coordinator", "internship_coordinator", coord_cse, "approved", "Offer letter and dates verified by Internship Office.", -1),
        (3, "hod", "HOD Approval", "Head of Department", "hod", hod_cse, "pending", "Your application is currently with the Head of Department.", 1),
        (4, "admin", "NOC Issuance", "Administrative Office", "admin_office", admin_user, "upcoming", None, 2),
    ]:
        a = ApprovalAssignment(
            request_id=r_noc.id, stage_order=order, stage_key=key, stage_name=name,
            office_label=office, approver_role_type=rtype, assigned_user_id=assignee.id,
            status=st, sla_working_days=1,
            activated_at=now - timedelta(days=max(0, 3 - order)) if st != "upcoming" else None,
            decided_at=now - timedelta(days=abs(d_due)) if st == "approved" else None,
            due_at=now + timedelta(days=d_due) if st == "pending" else None,
            student_visible_message=msg,
        )
        db.add(a)
        db.flush()
        if st == "approved":
            verified_role = {"academic_advisor": "Academic Advisor", "internship_coordinator": "Internship Coordinator", "hod": "Head of Department", "admin_office": "Administrative Officer"}.get(rtype, office)
            db.add(ApprovalDecision(
                assignment_id=a.id, request_id=r_noc.id,
                assigned_user_id=assignee.id, required_role_type=rtype,
                decided_by_user_id=assignee.id, decided_by_role=verified_role,
                is_delegated=False,
                decision="approved", student_visible_remarks=msg,
                internal_notes="GPA meets department threshold for summer internship.",
            ))

    # C) On Duty Permission — Awaiting Student Action (incomplete application scenario!)
    r_od = add_req(
        "CF-2026-ONDU-3115", pooja, depts["CSE"], "on_duty", "awaiting_student_action",
        "National Women in Computing Symposium",
        {
            "event_name": "National Women in Computing Symposium",
            "host_institution": "Central Science Institute",
            "start_date": (today + timedelta(days=14)).isoformat(),
            "end_date": (today + timedelta(days=16)).isoformat(),
            "duration_days": "3",
            "remarks": "Presenting poster on accessibility in rural telehealth.",
        },
        days_ago=2, office="Academic Advisor",
    )
    r_od.current_stage_order = 1
    r_od.correction_notes = "Could you please add the specific course codes you will miss during these three days so faculty can record attendance smoothly?"
    r_od.correction_requested_fields = ["remarks"]
    a_od1 = ApprovalAssignment(
        request_id=r_od.id, stage_order=1, stage_key="advisor", stage_name="Faculty Advisor Review",
        office_label="Academic Advisor", approver_role_type="academic_advisor", assigned_user_id=advisor_cse.id,
        status="changes_requested", sla_working_days=1, activated_at=now - timedelta(days=2),
        decided_at=now - timedelta(days=1), student_visible_message=r_od.correction_notes,
    )
    db.add(a_od1)
    db.flush()
    db.add(ApprovalDecision(
        assignment_id=a_od1.id, request_id=r_od.id,
        assigned_user_id=advisor_cse.id, required_role_type="academic_advisor",
        decided_by_user_id=advisor_cse.id, decided_by_role="Academic Advisor",
        is_delegated=False,
        decision="changes_requested", student_visible_remarks=r_od.correction_notes,
        internal_notes="Poster acceptance looks great — just need affected course codes.",
    ))
    db.add(ApprovalAssignment(
        request_id=r_od.id, stage_order=2, stage_key="dept_coord", stage_name="Department Coordinator Check",
        office_label="Department Coordinator", approver_role_type="department_coordinator", assigned_user_id=advisor_cse.id,
        status="upcoming", sla_working_days=1,
    ))
    db.add(ApprovalAssignment(
        request_id=r_od.id, stage_order=3, stage_key="hod", stage_name="HOD Final Approval",
        office_label="Head of Department", approver_role_type="hod", assigned_user_id=hod_cse.id,
        status="upcoming", sla_working_days=1,
    ))

    # D) Hackathon Participation — Escalated (overdue SLA scenario!)
    r_hack = add_req(
        "CF-2026-HACK-4029", pooja, depts["CSE"], "hackathon", "escalated",
        "GreenGrid Sustainability Hackathon",
        {
            "event_name": "GreenGrid Sustainability Hackathon",
            "organizer": "CivicTech Foundation",
            "start_date": (today + timedelta(days=10)).isoformat(),
            "end_date": (today + timedelta(days=12)).isoformat(),
            "team_members": "Pooja Sharma, Dev Patel, Nisha Rao",
        },
        days_ago=5, office="Department Coordinator", is_escalated=True, priority="urgent",
    )
    r_hack.current_stage_order = 2
    db.add(ApprovalAssignment(
        request_id=r_hack.id, stage_order=1, stage_key="advisor", stage_name="Academic Advisor Review",
        office_label="Academic Advisor", approver_role_type="academic_advisor", assigned_user_id=advisor_cse.id,
        status="approved", sla_working_days=1, activated_at=now - timedelta(days=5), decided_at=now - timedelta(days=4),
        student_visible_message="Advisor endorsed participation.",
    ))
    a_hack2 = ApprovalAssignment(
        request_id=r_hack.id, stage_order=2, stage_key="dept_coord", stage_name="Department Coordinator Review",
        office_label="Department Coordinator", approver_role_type="department_coordinator", assigned_user_id=advisor_cse.id,
        status="escalated", sla_working_days=1, activated_at=now - timedelta(days=4),
        due_at=now - timedelta(days=2), escalated_at=now - timedelta(hours=18),
        student_visible_message="Your request is taking a little longer than expected. The concerned office has been notified.",
    )
    db.add(a_hack2)
    db.flush()
    db.add(EscalationRecord(
        request_id=r_hack.id, assignment_id=a_hack2.id, trigger_type="overdue_sla",
        reason="Stage exceeded the 1-working-day SLA deadline.", status="open",
        assigned_to_user_id=hod_cse.id,
    ))
    db.add(ApprovalAssignment(
        request_id=r_hack.id, stage_order=3, stage_key="hod", stage_name="HOD Approval",
        office_label="Head of Department", approver_role_type="hod", assigned_user_id=hod_cse.id,
        status="upcoming", sla_working_days=1,
    ))

    # E) Industrial Visit — Delegated Approver Scenario!
    r_iv = add_req(
        "CF-2026-INDU-5012", pooja, depts["CSE"], "industrial_visit", "under_review",
        "Visit to Meridian Robotics Assembly Lab",
        {
            "organization": "Meridian Robotics Lab",
            "visit_date": (today + timedelta(days=20)).isoformat(),
            "faculty_companion": "Prof. Rohan Kulkarni",
        },
        days_ago=1, office="Coordinating Faculty",
    )
    r_iv.current_stage_order = 1
    db.add(ApprovalAssignment(
        request_id=r_iv.id, stage_order=1, stage_key="subject_fac", stage_name="Coordinating Faculty Check",
        office_label="Coordinating Faculty", approver_role_type="subject_faculty",
        assigned_user_id=coord_cse.id, delegated_from_user_id=unavail_with_alt.id,
        status="pending", sla_working_days=2, activated_at=now - timedelta(days=1),
        due_at=now + timedelta(days=1),
        student_visible_message="Your request has been forwarded to an alternate approver (Dr. Arjun Menon) while Prof. Rohan Kulkarni is unavailable.",
    ))
    db.add(ApprovalAssignment(
        request_id=r_iv.id, stage_order=2, stage_key="hod", stage_name="HOD Approval",
        office_label="Head of Department", approver_role_type="hod", assigned_user_id=hod_cse.id,
        status="upcoming", sla_working_days=2,
    ))

    # F) Draft Recommendation Letter
    add_req(
        "CF-2026-RECO-6004", pooja, depts["CSE"], "recommendation_letter", "draft",
        "Graduate research fellowship application",
        {
            "target_institution": "Nordic Computing Fellowship",
            "deadline_date": (today + timedelta(days=45)).isoformat(),
            "preferred_faculty": "Dr. Meera Nair",
        },
        days_ago=0, office="Draft (not submitted)",
    )

    # G) Approved Fee Certificate awaiting Admin PDF issuance!
    r_fee = add_req(
        "CF-2026-FEEC-7011", pooja, depts["CSE"], "fee_certificate", "approved",
        "Annual tuition statement for scholarship renewal",
        {"certificate_variant": "Fee paid confirmation", "academic_year": "2025–2026", "purpose": "Merit scholarship renewal"},
        days_ago=4, office="Administrative Office (Issuance)",
    )
    for order, key, name, office, rtype, assignee in [
        (1, "dept_office", "Student Accounts Verification", "Department Office", "department_office", coord_cse),
        (2, "admin", "Administrative Office Issuance", "Administrative Office", "admin_office", admin_user),
    ]:
        db.add(ApprovalAssignment(
            request_id=r_fee.id, stage_order=order, stage_key=key, stage_name=name,
            office_label=office, approver_role_type=rtype, assigned_user_id=assignee.id,
            status="approved", sla_working_days=1, decided_at=now - timedelta(days=2 - (order - 1)),
            student_visible_message="Verified and cleared.",
        ))

    # H) Another student's request (for cross-student privacy / auth testing)
    r_aarav = add_req(
        "CF-2026-RETE-8099", aarav, depts["ECE"], "retest", "rejected",
        "Missed Signals & Systems mid-term quiz",
        {"course_code": "EC204 Signals & Systems", "exam_date": (today - timedelta(days=12)).isoformat(), "reason": "Travel delay returning from hometown."},
        days_ago=8, office="Subject Faculty",
    )
    r_aarav.rejection_reason = "Per examination policy, personal travel delays without medical or university duty documentation are not eligible for a makeup quiz."
    r_aarav.completed_at = now - timedelta(days=6)
    db.add(ApprovalAssignment(
        request_id=r_aarav.id, stage_order=1, stage_key="subject_fac", stage_name="Subject Faculty Review",
        office_label="Subject Faculty", approver_role_type="subject_faculty", assigned_user_id=unavail_no_alt.id,
        status="rejected", sla_working_days=2, decided_at=now - timedelta(days=6),
        student_visible_message=r_aarav.rejection_reason,
    ))

    # 10. Friendly notifications
    db.add_all([
        Notification(
            user_id=pooja.id, request_id=r_bona.id, category="document_ready",
            title="Your bonafide certificate is ready",
            message="DOC-2026-BONA-1042 has been issued and is ready to download from My Documents.",
            is_read=False,
        ),
        Notification(
            user_id=pooja.id, request_id=r_od.id, category="correction_requested",
            title="A quick update is needed",
            message="Your academic advisor requested the specific course codes you'll miss for CF-2026-ONDU-3115.",
            is_read=False,
        ),
        Notification(
            user_id=pooja.id, request_id=r_noc.id, category="approved",
            title="Your Internship NOC moved to the HOD",
            message="The Internship Coordinator verified your offer letter for CF-2026-INTE-2084.",
            is_read=True,
        ),
        Notification(
            user_id=pooja.id, request_id=r_iv.id, category="forwarded",
            title="Request routed to an alternate approver",
            message="CF-2026-INDU-5012 has been forwarded to Dr. Arjun Menon while Prof. Rohan Kulkarni is unavailable.",
            is_read=False,
        ),
        Notification(
            user_id=hod_cse.id, request_id=r_hack.id, category="escalated",
            title="Overdue hackathon permission escalated",
            message="CF-2026-HACK-4029 has passed its SLA deadline and needs your attention.",
            is_read=False,
        ),
        Notification(
            user_id=hod_cse.id, request_id=r_noc.id, category="submitted",
            title="Internship NOC awaiting HOD approval",
            message="Pooja Sharma's request CF-2026-INTE-2084 is ready for your final department approval.",
            is_read=False,
        ),
        Notification(
            user_id=admin_user.id, request_id=r_fee.id, category="approved",
            title="Fee certificate ready for issuance",
            message="All approvals are complete for CF-2026-FEEC-7011. You can now issue the final PDF.",
            is_read=False,
        ),
    ])

    db.add(AuditLog(
        actor_user_id=admin_user.id, actor_email=admin_user.email,
        action="system.seeded", entity_type="institution", entity_id="alderwood",
        summary="Initialized fictional Alderwood University demo environment for development.",
    ))

    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        print("CampusFlow demo database seeded successfully.")
    finally:
        db.close()
