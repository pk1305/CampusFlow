from __future__ import annotations

from collections import Counter
from datetime import timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles, serialize_user
from app.core.database import get_db
from app.core.security import hash_password, utcnow
from app.models import (
    ApprovalAssignment,
    AuditLog,
    Department,
    DocumentRequest,
    DocumentTemplate,
    DocumentType,
    EscalationRecord,
    FacultyProfile,
    InstitutionalHoliday,
    InstitutionSettings,
    Role,
    StudentProfile,
    User,
    UserRole,
)
from app.schemas import (
    AdminCreateUserIn,
    AuditLogOut,
    DepartmentBrief,
    DepartmentCreateIn,
    HolidayIn,
    HolidayOut,
    TemplateIn,
    TemplateOut,
    UserOut,
)
from app.services.audit_service import record_audit
from app.services.workflow_engine import run_escalation_sweep

router = APIRouter(prefix="/admin", tags=["Administration & Analytics"])


@router.get("/analytics")
def get_analytics(
    user: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    roles = set(user.role_codes)
    stmt = select(DocumentRequest).options(
        joinedload(DocumentRequest.document_type),
        joinedload(DocumentRequest.department),
        joinedload(DocumentRequest.approval_assignments),
    )
    if "admin" not in roles and user.faculty_profile:
        stmt = stmt.where(DocumentRequest.department_id == user.faculty_profile.department_id)

    requests = db.execute(stmt).unique().scalars().all()
    now = utcnow()

    total = len(requests)
    pending_statuses = {"submitted", "under_review", "awaiting_approval", "resubmitted", "escalated"}
    pending_count = sum(1 for r in requests if r.status in pending_statuses)
    completed_count = sum(1 for r in requests if r.status in {"document_ready", "completed", "approved"})
    rejected_count = sum(1 for r in requests if r.status == "rejected")

    overdue_count = 0
    stage_bottlenecks: Counter[str] = Counter()
    for r in requests:
        for a in r.approval_assignments:
            if a.status in ("pending", "in_review", "escalated"):
                stage_bottlenecks[a.office_label] += 1
                if a.due_at:
                    due = a.due_at if a.due_at.tzinfo else a.due_at.replace(tzinfo=timezone.utc)
                    if due < now:
                        overdue_count += 1

    durations_days: list[float] = []
    for r in requests:
        if r.submitted_at and r.completed_at:
            s = r.submitted_at if r.submitted_at.tzinfo else r.submitted_at.replace(tzinfo=timezone.utc)
            c = r.completed_at if r.completed_at.tzinfo else r.completed_at.replace(tzinfo=timezone.utc)
            durations_days.append(max(0.1, (c - s).total_seconds() / 86400))
    avg_processing_days = round(sum(durations_days) / len(durations_days), 1) if durations_days else 0.0

    doc_counts = Counter(r.document_type.name for r in requests if r.document_type)
    dept_counts = Counter(r.department.name for r in requests if r.department)
    status_counts = Counter(r.status for r in requests)

    open_escalations = db.execute(
        select(EscalationRecord).where(EscalationRecord.status == "open")
    ).scalars().all()

    return {
        "summary": {
            "total_requests": total,
            "pending_requests": pending_count,
            "overdue_requests": overdue_count,
            "completed_requests": completed_count,
            "rejected_requests": rejected_count,
            "open_escalations": len(open_escalations),
            "avg_processing_days": avg_processing_days,
        },
        "most_requested_documents": [
            {"name": name, "count": count} for name, count in doc_counts.most_common(6)
        ],
        "department_statistics": [
            {"name": name, "count": count} for name, count in dept_counts.most_common(6)
        ],
        "stage_bottlenecks": [
            {"office": office, "count": count} for office, count in stage_bottlenecks.most_common(5)
        ],
        "status_breakdown": [
            {"status": st, "count": count} for st, count in status_counts.items()
        ],
    }


@router.get("/users", response_model=list[UserOut])
def list_users(
    role_filter: Optional[str] = Query(default=None),
    user: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.student_profile).joinedload(StudentProfile.department),
            joinedload(User.student_profile).joinedload(StudentProfile.academic_advisor),
            joinedload(User.faculty_profile).joinedload(FacultyProfile.department),
        )
        .order_by(User.full_name)
    ).unique().scalars().all()
    if role_filter:
        rows = [u for u in rows if role_filter in u.role_codes]
    if "admin" not in set(user.role_codes) and user.faculty_profile:
        dept_id = user.faculty_profile.department_id
        rows = [
            u for u in rows
            if (u.student_profile and u.student_profile.department_id == dept_id)
            or (u.faculty_profile and u.faculty_profile.department_id == dept_id)
        ]
    return [serialize_user(u, db) for u in rows]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user_admin(
    payload: AdminCreateUserIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.role_code not in ("student", "faculty", "department_authority", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role specified.")
    email_norm = payload.email.strip().lower()
    if db.execute(select(User.id).where(User.email == email_norm)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email is already registered.")

    role = db.execute(select(Role).where(Role.code == payload.role_code)).scalar_one_or_none()
    if not role:
        role = Role(code=payload.role_code, name=payload.role_code.replace("_", " ").title())
        db.add(role)
        db.flush()

    new_user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_email_verified=True,
    )
    db.add(new_user)
    db.flush()
    db.add(UserRole(user_id=new_user.id, role_id=role.id))

    if payload.role_code == "student" and payload.department_id:
        db.add(
            StudentProfile(
                user_id=new_user.id,
                registration_number=(payload.registration_number or f"REG-{new_user.id[:6].upper()}").upper(),
                department_id=payload.department_id,
                degree_programme=payload.degree_programme or "B.Tech",
                year=payload.year,
                semester=payload.semester,
            )
        )
    elif payload.role_code in ("faculty", "department_authority", "admin") and payload.department_id:
        db.add(
            FacultyProfile(
                user_id=new_user.id,
                employee_id=(payload.employee_id or f"EMP-{new_user.id[:6].upper()}").upper(),
                department_id=payload.department_id,
                designation=payload.designation or payload.role_code.replace("_", " ").title(),
                responsibilities=payload.responsibilities,
            )
        )

    record_audit(
        db,
        actor=admin,
        action="user.created",
        entity_type="user",
        entity_id=new_user.id,
        summary=f"Created user {new_user.email} with role '{payload.role_code}'.",
    )
    db.commit()
    loaded = db.execute(
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.student_profile).joinedload(StudentProfile.department),
            joinedload(User.faculty_profile).joinedload(FacultyProfile.department),
        )
        .where(User.id == new_user.id)
    ).unique().scalar_one()
    return serialize_user(loaded, db)


@router.patch("/users/{user_id}/toggle-active", response_model=UserOut)
def toggle_user_active(
    user_id: str,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.is_active = not target.is_active
    record_audit(
        db,
        actor=admin,
        action="user.status_changed",
        entity_type="user",
        entity_id=target.id,
        summary=f"Set account '{target.email}' active={target.is_active}.",
    )
    db.commit()
    loaded = db.execute(
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.student_profile).joinedload(StudentProfile.department),
            joinedload(User.faculty_profile).joinedload(FacultyProfile.department),
        )
        .where(User.id == target.id)
    ).unique().scalar_one()
    return serialize_user(loaded, db)


@router.post("/departments", response_model=DepartmentBrief, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreateIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.execute(select(Department.id).where(Department.code == code)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Department code already exists.")
    dept = Department(
        code=code,
        name=payload.name.strip(),
        office_location=payload.office_location,
        contact_email=payload.contact_email,
        hod_user_id=payload.hod_user_id,
    )
    db.add(dept)
    record_audit(
        db,
        actor=admin,
        action="department.created",
        entity_type="department",
        entity_id=code,
        summary=f"Created department '{dept.name}'.",
    )
    db.commit()
    db.refresh(dept)
    return DepartmentBrief.model_validate(dept)


@router.get("/holidays", response_model=list[HolidayOut])
def list_holidays(
    db: Session = Depends(get_db),
):
    rows = db.execute(select(InstitutionalHoliday).order_by(InstitutionalHoliday.holiday_date)).scalars().all()
    return [HolidayOut.model_validate(h) for h in rows]


@router.post("/holidays", response_model=HolidayOut, status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.execute(select(InstitutionalHoliday.id).where(InstitutionalHoliday.holiday_date == payload.holiday_date)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A holiday is already listed on that date.")
    h = InstitutionalHoliday(
        holiday_date=payload.holiday_date,
        name=payload.name.strip(),
        holiday_type=payload.holiday_type,
        notes=payload.notes,
    )
    db.add(h)
    record_audit(
        db,
        actor=admin,
        action="holiday.created",
        entity_type="institutional_holiday",
        entity_id=str(payload.holiday_date),
        summary=f"Added holiday '{h.name}' on {payload.holiday_date}.",
    )
    db.commit()
    db.refresh(h)
    return HolidayOut.model_validate(h)


@router.delete("/holidays/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_holiday(
    holiday_id: str,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    h = db.get(InstitutionalHoliday, holiday_id)
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found.")
    db.delete(h)
    db.commit()


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(
    _: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(DocumentTemplate).options(joinedload(DocumentTemplate.document_type)).order_by(DocumentTemplate.name)
    ).unique().scalars().all()
    return [
        TemplateOut(
            id=t.id,
            document_type_id=t.document_type_id,
            document_type_name=t.document_type.name if t.document_type else None,
            name=t.name,
            title_heading=t.title_heading,
            body_template=t.body_template,
            signatory_title=t.signatory_title,
            issuance_notice=t.issuance_notice,
            is_active=t.is_active,
        )
        for t in rows
    ]


@router.post("/templates", response_model=TemplateOut, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: TemplateIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    dt = db.get(DocumentType, payload.document_type_id)
    if not dt:
        raise HTTPException(status_code=404, detail="Document type not found.")
    tpl = DocumentTemplate(
        document_type_id=payload.document_type_id,
        name=payload.name.strip(),
        title_heading=payload.title_heading.strip(),
        body_template=payload.body_template,
        signatory_title=payload.signatory_title.strip(),
        issuance_notice=payload.issuance_notice.strip(),
    )
    db.add(tpl)
    record_audit(
        db,
        actor=admin,
        action="template.created",
        entity_type="document_template",
        entity_id=dt.id,
        summary=f"Created PDF template '{tpl.name}' for {dt.name}.",
    )
    db.commit()
    db.refresh(tpl)
    return TemplateOut(
        id=tpl.id,
        document_type_id=tpl.document_type_id,
        document_type_name=dt.name,
        name=tpl.name,
        title_heading=tpl.title_heading,
        body_template=tpl.body_template,
        signatory_title=tpl.signatory_title,
        issuance_notice=tpl.issuance_notice,
        is_active=tpl.is_active,
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    rows = db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)).scalars().all()
    return [AuditLogOut.model_validate(a) for a in rows]


@router.post("/run-escalation-sweep")
def trigger_escalation_sweep(
    admin: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    result = run_escalation_sweep(db, actor=admin)
    return result


@router.get("/settings")
def get_institution_settings(db: Session = Depends(get_db)):
    s = db.execute(select(InstitutionSettings).limit(1)).scalar_one_or_none()
    if not s:
        return {
            "institution_name": "Alderwood University",
            "support_email": "studentservices@alderwood.edu",
            "support_phone": "+1 (555) 014-8200",
            "office_hours": "Mon–Fri, 9:00 AM – 5:00 PM",
            "working_days": [0, 1, 2, 3, 4],
        }
    return {
        "institution_name": s.institution_name,
        "support_email": s.support_email,
        "support_phone": s.support_phone,
        "office_hours": s.office_hours,
        "working_days": s.working_days,
        "data_retention_days": s.data_retention_days,
    }
