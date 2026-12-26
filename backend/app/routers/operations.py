from __future__ import annotations

import hashlib
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import generate_verification_code, utcnow
from app.models import (
    DelegationRecord,
    DocumentRequest,
    DocumentTemplate,
    EscalationRecord,
    FacultyProfile,
    InstitutionSettings,
    IssuedDocument,
    Notification,
    User,
)
from app.schemas import (
    DelegationCreateIn,
    DelegationOut,
    EscalationOut,
    IssueDocumentIn,
    IssuedDocumentOut,
    NotificationOut,
    PublicVerifyOut,
)
from app.services.audit_service import create_notification, record_audit
from app.services.pdf_service import render_issued_document_pdf
from app.services.storage_service import generate_storage_key, get_storage

router = APIRouter(tags=["Operations, Notifications & Verification"])
settings = get_settings()


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(desc(Notification.created_at))
        .limit(80)
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.execute(stmt).scalars().all()
    return [NotificationOut.model_validate(n) for n in rows]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    db.refresh(n)
    return NotificationOut.model_validate(n)


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    ).scalars().all()
    for r in rows:
        r.is_read = True
    db.commit()
    return {"marked_read": len(rows)}


# ---------------------------------------------------------------------------
# Delegations / Unavailability
# ---------------------------------------------------------------------------

@router.get("/delegations", response_model=list[DelegationOut])
def list_delegations(
    user: User = Depends(require_roles("faculty", "department_authority", "admin")),
    db: Session = Depends(get_db),
):
    roles = set(user.role_codes)
    stmt = (
        select(DelegationRecord)
        .options(
            joinedload(DelegationRecord.unavailable_user),
            joinedload(DelegationRecord.alternate_user),
        )
        .order_by(desc(DelegationRecord.start_date))
    )
    if "admin" not in roles and "department_authority" not in roles:
        stmt = stmt.where(
            (DelegationRecord.unavailable_user_id == user.id)
            | (DelegationRecord.alternate_user_id == user.id)
        )
    rows = db.execute(stmt).unique().scalars().all()
    return [
        DelegationOut(
            id=d.id,
            unavailable_user_id=d.unavailable_user_id,
            unavailable_user_name=d.unavailable_user.full_name if d.unavailable_user else None,
            alternate_user_id=d.alternate_user_id,
            alternate_user_name=d.alternate_user.full_name if d.alternate_user else None,
            start_date=d.start_date,
            end_date=d.end_date,
            reason=d.reason,
            applicable_document_type_ids=d.applicable_document_type_ids or [],
            delegation_permissions=d.delegation_permissions,
            is_active=d.is_active,
            created_at=d.created_at,
        )
        for d in rows
    ]


@router.post("/delegations", response_model=DelegationOut, status_code=status.HTTP_201_CREATED)
def create_delegation(
    payload: DelegationCreateIn,
    user: User = Depends(require_roles("faculty", "department_authority", "admin")),
    db: Session = Depends(get_db),
):
    roles = set(user.role_codes)
    target_user_id = payload.unavailable_user_id or user.id
    if target_user_id != user.id and not (roles & {"department_authority", "admin"}):
        raise HTTPException(status_code=403, detail="You can only configure your own unavailability.")
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after the start date.")

    target_user = db.get(User, target_user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="Selected faculty member not found.")

    alt_user = None
    if payload.alternate_user_id:
        if payload.alternate_user_id == target_user_id:
            raise HTTPException(status_code=400, detail="Alternate approver must be a different person.")
        alt_user = db.get(User, payload.alternate_user_id)
        if not alt_user or not alt_user.is_active:
            raise HTTPException(status_code=400, detail="Selected alternate approver is not active.")

    rec = DelegationRecord(
        unavailable_user_id=target_user.id,
        alternate_user_id=alt_user.id if alt_user else None,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason.strip(),
        applicable_document_type_ids=payload.applicable_document_type_ids,
        delegation_permissions=payload.delegation_permissions,
        created_by_user_id=user.id,
    )
    db.add(rec)
    if alt_user:
        create_notification(
            db,
            user_id=alt_user.id,
            category="delegation",
            title="You've been listed as an alternate approver",
            message=(
                f"{target_user.full_name} designated you as alternate approver from "
                f"{payload.start_date.isoformat()} to {payload.end_date.isoformat()}."
            ),
        )
    record_audit(
        db,
        actor=user,
        action="delegation.created",
        entity_type="delegation_record",
        entity_id=target_user.id,
        summary=(
            f"Set unavailability for {target_user.full_name} ({payload.start_date} to {payload.end_date})"
            + (f" → alternate {alt_user.full_name}" if alt_user else " (no alternate assigned)")
        ),
    )
    db.commit()
    db.refresh(rec)
    return DelegationOut(
        id=rec.id,
        unavailable_user_id=rec.unavailable_user_id,
        unavailable_user_name=target_user.full_name,
        alternate_user_id=rec.alternate_user_id,
        alternate_user_name=alt_user.full_name if alt_user else None,
        start_date=rec.start_date,
        end_date=rec.end_date,
        reason=rec.reason,
        applicable_document_type_ids=rec.applicable_document_type_ids or [],
        delegation_permissions=rec.delegation_permissions,
        is_active=rec.is_active,
        created_at=rec.created_at,
    )


@router.delete("/delegations/{delegation_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_delegation(
    delegation_id: str,
    user: User = Depends(require_roles("faculty", "department_authority", "admin")),
    db: Session = Depends(get_db),
):
    rec = db.get(DelegationRecord, delegation_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Delegation record not found.")
    if rec.unavailable_user_id != user.id and not (set(user.role_codes) & {"department_authority", "admin"}):
        raise HTTPException(status_code=403, detail="Forbidden.")
    rec.is_active = False
    db.commit()


# ---------------------------------------------------------------------------
# Escalations
# ---------------------------------------------------------------------------

@router.get("/escalations", response_model=list[EscalationOut])
def list_escalations(
    status_filter: Optional[str] = None,
    user: User = Depends(require_roles("department_authority", "admin")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(EscalationRecord)
        .options(
            joinedload(EscalationRecord.request).joinedload(DocumentRequest.document_type),
            joinedload(EscalationRecord.assigned_to),
            joinedload(EscalationRecord.raised_by),
        )
        .order_by(desc(EscalationRecord.created_at))
    )
    if status_filter:
        stmt = stmt.where(EscalationRecord.status == status_filter)
    rows = db.execute(stmt).unique().scalars().all()
    if "admin" not in set(user.role_codes) and user.faculty_profile:
        dept_id = user.faculty_profile.department_id
        rows = [r for r in rows if r.request and r.request.department_id == dept_id]
    return [
        EscalationOut(
            id=e.id,
            request_id=e.request_id,
            request_reference=e.request.reference_number if e.request else None,
            document_type_name=e.request.document_type.name if e.request and e.request.document_type else None,
            assignment_id=e.assignment_id,
            trigger_type=e.trigger_type,
            reason=e.reason,
            status=e.status,
            assigned_to_user_id=e.assigned_to_user_id,
            assigned_to_name=e.assigned_to.full_name if e.assigned_to else None,
            raised_by_name=e.raised_by.full_name if e.raised_by else "System SLA Monitor",
            resolution_notes=e.resolution_notes,
            created_at=e.created_at,
            resolved_at=e.resolved_at,
        )
        for e in rows
    ]


@router.patch("/escalations/{escalation_id}/resolve", response_model=EscalationOut)
def resolve_escalation(
    escalation_id: str,
    notes: str = "Resolved by department authority.",
    user: User = Depends(require_roles("department_authority", "admin")),
    db: Session = Depends(get_db),
):
    esc = db.get(EscalationRecord, escalation_id)
    if not esc:
        raise HTTPException(status_code=404, detail="Escalation not found.")
    esc.status = "resolved"
    esc.resolution_notes = notes.strip()
    esc.resolved_at = utcnow()
    record_audit(
        db,
        actor=user,
        action="escalation.resolved",
        entity_type="escalation_record",
        entity_id=esc.id,
        summary=f"Resolved escalation on request {esc.request_id}.",
    )
    db.commit()
    db.refresh(esc)
    return EscalationOut(
        id=esc.id,
        request_id=esc.request_id,
        assignment_id=esc.assignment_id,
        trigger_type=esc.trigger_type,
        reason=esc.reason,
        status=esc.status,
        assigned_to_user_id=esc.assigned_to_user_id,
        resolution_notes=esc.resolution_notes,
        created_at=esc.created_at,
        resolved_at=esc.resolved_at,
    )


# ---------------------------------------------------------------------------
# Document Issuance & My Documents
# ---------------------------------------------------------------------------

@router.get("/issued-documents/mine", response_model=list[IssuedDocumentOut])
def list_my_issued_documents(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(IssuedDocument)
        .join(DocumentRequest, DocumentRequest.id == IssuedDocument.request_id)
        .options(
            joinedload(IssuedDocument.request).joinedload(DocumentRequest.document_type),
            joinedload(IssuedDocument.request).joinedload(DocumentRequest.student),
        )
        .where(DocumentRequest.student_id == user.id)
        .order_by(desc(IssuedDocument.issued_at))
    )
    rows = db.execute(stmt).unique().scalars().all()
    return [
        IssuedDocumentOut(
            id=d.id,
            request_id=d.request_id,
            document_reference_number=d.document_reference_number,
            verification_code=d.verification_code,
            signature_status=d.signature_status,
            signatory_name=d.signatory_name,
            signatory_title=d.signatory_title,
            issued_at=d.issued_at,
            download_count=d.download_count,
            document_type_name=d.request.document_type.name if d.request and d.request.document_type else None,
            student_name=d.request.student.full_name if d.request and d.request.student else None,
        )
        for d in rows
    ]


@router.post("/requests/{request_id}/issue-document", response_model=IssuedDocumentOut, status_code=status.HTTP_201_CREATED)
def issue_document(
    request_id: str,
    payload: IssueDocumentIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    req = db.execute(
        select(DocumentRequest)
        .options(
            joinedload(DocumentRequest.student).joinedload(User.student_profile),
            joinedload(DocumentRequest.department),
            joinedload(DocumentRequest.document_type),
            joinedload(DocumentRequest.field_values),
            joinedload(DocumentRequest.approval_assignments),
            joinedload(DocumentRequest.issued_document),
        )
        .where(DocumentRequest.id == request_id)
    ).unique().scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.status not in ("approved", "document_processing"):
        raise HTTPException(
            status_code=409,
            detail="A final document can only be issued after all mandatory approvals are completed.",
        )
    if req.issued_document:
        raise HTTPException(status_code=409, detail="A document has already been issued for this request.")

    template = None
    if payload.template_id:
        template = db.get(DocumentTemplate, payload.template_id)
    if not template:
        template = db.execute(
            select(DocumentTemplate).where(
                DocumentTemplate.document_type_id == req.document_type_id,
                DocumentTemplate.is_active.is_(True),
            ).limit(1)
        ).scalar_one_or_none()

    institution = db.execute(select(InstitutionSettings).limit(1)).scalar_one_or_none()
    now = utcnow()
    doc_ref = f"DOC-{req.reference_number.replace('CF-', '')}"
    ver_code = generate_verification_code()

    approval_hist = [
        {
            "stage_name": a.stage_name,
            "office_label": a.office_label,
            "decided_at": a.decided_at.strftime("%d %b %Y") if a.decided_at else "Recorded",
        }
        for a in sorted(req.approval_assignments, key=lambda x: x.stage_order)
        if a.status == "approved"
    ]

    try:
        pdf_bytes = render_issued_document_pdf(
            request=req,
            student=req.student,
            student_profile=req.student.student_profile if req.student else None,
            department=req.department,
            doc_type=req.document_type,
            template=template,
            institution=institution,
            document_reference_number=doc_ref,
            verification_code=ver_code,
            signatory_name=payload.signatory_name.strip(),
            signatory_title=payload.signatory_title.strip(),
            signature_status=payload.signature_status,
            issued_at=now,
            approval_history=approval_hist,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="We couldn't generate the PDF right now. Please check the template and try again.",
        ) from exc

    storage = get_storage()
    storage_key = generate_storage_key(f"issued/{req.id}", "pdf")
    storage.save(storage_key, pdf_bytes, "application/pdf")
    checksum = hashlib.sha256(pdf_bytes).hexdigest()

    issued = IssuedDocument(
        request_id=req.id,
        template_id=template.id if template else None,
        document_reference_number=doc_ref,
        verification_code=ver_code,
        storage_key=storage_key,
        storage_backend=storage.name,
        signature_status=payload.signature_status,
        signatory_name=payload.signatory_name.strip(),
        signatory_title=payload.signatory_title.strip(),
        issued_by_user_id=admin.id,
        issued_at=now,
        sha256_checksum=checksum,
    )
    db.add(issued)
    req.status = "document_ready"
    req.current_office_label = "Ready to download"
    req.completed_at = now
    req.version += 1

    create_notification(
        db,
        user_id=req.student_id,
        request_id=req.id,
        category="document_ready",
        title="Your document is ready to download",
        message=f"Your {req.document_type.name} ({doc_ref}) has been issued. Visit My Documents to download it anytime.",
        send_email_copy=True,
    )
    record_audit(
        db,
        actor=admin,
        action="document.issued",
        entity_type="issued_document",
        entity_id=req.id,
        summary=f"Issued {doc_ref} (verification code {ver_code}).",
    )
    db.commit()
    db.refresh(issued)
    return IssuedDocumentOut(
        id=issued.id,
        request_id=issued.request_id,
        document_reference_number=issued.document_reference_number,
        verification_code=issued.verification_code,
        signature_status=issued.signature_status,
        signatory_name=issued.signatory_name,
        signatory_title=issued.signatory_title,
        issued_at=issued.issued_at,
        download_count=issued.download_count,
        document_type_name=req.document_type.name,
        student_name=req.student.full_name,
    )


# ---------------------------------------------------------------------------
# Public Document Verification (minimal non-sensitive fields only)
# ---------------------------------------------------------------------------

def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    return " ".join(p[0].upper() + "." for p in parts[:3]) if parts else "N/A"


@router.get("/verify/{verification_code}", response_model=PublicVerifyOut)
def verify_document_public(verification_code: str, db: Session = Depends(get_db)):
    code = verification_code.strip().upper()
    institution = db.execute(select(InstitutionSettings).limit(1)).scalar_one_or_none()
    inst_name = institution.institution_name if institution else settings.DEMO_INSTITUTION_NAME

    doc = db.execute(
        select(IssuedDocument)
        .options(
            joinedload(IssuedDocument.request).joinedload(DocumentRequest.document_type),
            joinedload(IssuedDocument.request).joinedload(DocumentRequest.student),
            joinedload(IssuedDocument.request).joinedload(DocumentRequest.department),
        )
        .where(IssuedDocument.verification_code == code)
    ).unique().scalar_one_or_none()

    if not doc:
        return PublicVerifyOut(
            valid=False,
            verification_code=code,
            institution_name=inst_name,
            status_message="No matching issued document record was found for this verification identifier.",
        )

    return PublicVerifyOut(
        valid=True,
        verification_code=doc.verification_code,
        document_reference_number=doc.document_reference_number,
        document_type_name=doc.request.document_type.name if doc.request and doc.request.document_type else "Institutional Document",
        institution_name=inst_name,
        student_initials=_initials(doc.request.student.full_name) if doc.request and doc.request.student else None,
        department_name=doc.request.department.name if doc.request and doc.request.department else None,
        issued_at=doc.issued_at,
        signature_status=doc.signature_status,
        signatory_title=doc.signatory_title,
        status_message=(
            "This record matches an authentic CampusFlow-issued document."
            if doc.signature_status == "institutionally_signed"
            else "This record matches a system-generated document issued through CampusFlow (no handwritten signature attached)."
        ),
    )


@router.get("/reviewers", response_model=list[dict])
def list_authorized_reviewers(
    _: User = Depends(require_roles("faculty", "department_authority", "admin")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(FacultyProfile)
        .options(joinedload(FacultyProfile.user), joinedload(FacultyProfile.department))
    ).unique().scalars().all()
    return [
        {
            "id": fp.user.id,
            "full_name": fp.user.full_name,
            "email": fp.user.email,
            "designation": fp.designation,
            "department_name": fp.department.name if fp.department else "",
            "responsibilities": fp.responsibilities or [],
        }
        for fp in rows
        if fp.user and fp.user.is_active
    ]
