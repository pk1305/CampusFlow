from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.security import utcnow
from app.models import (
    ApplicationFieldValue,
    ApprovalAssignment,
    ApprovalDecision,
    DelegationRecord,
    Department,
    DocumentRequest,
    DocumentType,
    EscalationRecord,
    StudentProfile,
    UploadedDocument,
    User,
)
from app.schemas import (
    ApprovalAssignmentOut,
    ApprovalDecisionIn,
    ApprovalDecisionOut,
    DocumentRequestDetail,
    DocumentRequestListItem,
    EscalationOut,
    FormFieldOut,
    IssuedDocumentOut,
    RequestCreateIn,
    RequestUpdateIn,
    RequestWithdrawIn,
    StudentEscalationIn,
    StudentProfileOut,
    SupportingDocReqOut,
    UploadedDocOut,
)
from app.services.audit_service import create_notification, record_audit
from app.services.storage_service import generate_storage_key, get_storage, validate_upload_content
from app.services.workflow_engine import (
    WITHDRAWABLE_STATUSES,
    _find_department_authority,
    generate_reference_number,
    get_required_role_label,
    get_verified_role_label,
    process_approval_decision,
    resubmit_after_correction,
    submit_request,
    user_can_act_on_assignment,
    user_can_reassign_assignment,
    validate_transition,
)

router = APIRouter(prefix="/requests", tags=["Requests & Approvals"])


def _load_request_full(db: Session, request_id: str) -> Optional[DocumentRequest]:
    return (
        db.execute(
            select(DocumentRequest)
            .options(
                joinedload(DocumentRequest.student).joinedload(User.student_profile).joinedload(StudentProfile.department),
                joinedload(DocumentRequest.student).joinedload(User.student_profile).joinedload(StudentProfile.academic_advisor),
                joinedload(DocumentRequest.department),
                joinedload(DocumentRequest.document_type).joinedload(DocumentType.form_fields),
                joinedload(DocumentRequest.document_type).joinedload(DocumentType.supporting_requirements),
                joinedload(DocumentRequest.field_values),
                joinedload(DocumentRequest.uploaded_documents),
                joinedload(DocumentRequest.approval_assignments).joinedload(ApprovalAssignment.assigned_user),
                joinedload(DocumentRequest.approval_assignments).joinedload(ApprovalAssignment.delegated_from_user),
                joinedload(DocumentRequest.approval_assignments).joinedload(ApprovalAssignment.decisions).joinedload(ApprovalDecision.decided_by),
                joinedload(DocumentRequest.approval_assignments).joinedload(ApprovalAssignment.decisions).joinedload(ApprovalDecision.assigned_user),
                joinedload(DocumentRequest.issued_document),
                joinedload(DocumentRequest.escalations).joinedload(EscalationRecord.assigned_to),
                joinedload(DocumentRequest.escalations).joinedload(EscalationRecord.raised_by),
            )
            .where(DocumentRequest.id == request_id)
        )
        .unique()
        .scalar_one_or_none()
    )


def _user_can_view_request(user: User, req: DocumentRequest) -> bool:
    roles = set(user.role_codes)
    if "admin" in roles:
        return True
    if req.student_id == user.id:
        return True
    if "department_authority" in roles:
        prof = user.faculty_profile
        if prof and prof.department_id == req.department_id:
            return True
    if any(a.assigned_user_id == user.id or a.delegated_from_user_id == user.id for a in req.approval_assignments):
        return True
    # Also allow if user has previously made a decision on this request
    for a in req.approval_assignments:
        if any(d.decided_by_user_id == user.id for d in a.decisions):
            return True
    return False


def _is_reviewer_view(user: User, req: DocumentRequest) -> bool:
    roles = set(user.role_codes)
    if roles & {"admin", "department_authority", "faculty"}:
        if req.student_id != user.id:
            return True
    return False


def _serialize_list_item(req: DocumentRequest, viewer: User) -> DocumentRequestListItem:
    active_assignment = next(
        (a for a in sorted(req.approval_assignments, key=lambda x: x.stage_order) if a.status in ("pending", "in_review", "escalated")),
        None,
    )
    sp = req.student.student_profile if req.student else None
    return DocumentRequestListItem(
        id=req.id,
        reference_number=req.reference_number,
        document_type_id=req.document_type_id,
        document_type_name=req.document_type.name if req.document_type else "Document",
        document_type_icon=req.document_type.icon_name if req.document_type else "FileText",
        student_id=req.student_id,
        student_name=req.student.full_name if req.student else "Student",
        student_registration_number=sp.registration_number if sp else None,
        department_id=req.department_id,
        department_name=req.department.name if req.department else "",
        status=req.status,
        priority=req.priority,
        purpose_summary=req.purpose_summary,
        current_office_label=req.current_office_label,
        current_stage_order=req.current_stage_order,
        submitted_at=req.submitted_at,
        estimated_completion_date=req.estimated_completion_date,
        is_escalated=req.is_escalated,
        updated_at=req.updated_at,
        due_at=active_assignment.due_at if active_assignment else None,
        active_assignment_id=active_assignment.id if active_assignment else None,
        version=req.version,
    )


def _serialize_detail(req: DocumentRequest, viewer: User, db: Optional[Session] = None) -> DocumentRequestDetail:
    show_internal = _is_reviewer_view(viewer, req)
    base = _serialize_list_item(req, viewer)

    sp_out = None
    if req.student and req.student.student_profile:
        sp = req.student.student_profile
        sp_out = StudentProfileOut(
            id=sp.id,
            registration_number=sp.registration_number,
            department_id=sp.department_id,
            department_name=sp.department.name if sp.department else None,
            department_code=sp.department.code if sp.department else None,
            degree_programme=sp.degree_programme,
            year=sp.year,
            semester=sp.semester,
            section=sp.section,
            batch=sp.batch,
            academic_advisor_id=sp.academic_advisor_id,
            academic_advisor_name=sp.academic_advisor.full_name if sp.academic_advisor else None,
            hostel_name=sp.hostel_name,
        )

    assignments_out: list[ApprovalAssignmentOut] = []
    for a in sorted(req.approval_assignments, key=lambda x: x.stage_order):
        can_act, _ = user_can_act_on_assignment(viewer, a, req, db=db)
        can_reassign = user_can_reassign_assignment(viewer, a, req, db=db)
        decisions_out = []
        for d in sorted(a.decisions, key=lambda x: x.created_at, reverse=True):
            assigned_uid = d.assigned_user_id or a.assigned_user_id
            assigned_uname = (
                d.assigned_user.full_name
                if d.assigned_user
                else (a.assigned_user.full_name if a.assigned_user else None)
            )
            verified_role = d.decided_by_role or (
                get_verified_role_label(d.decided_by, d.required_role_type or a.approver_role_type)
                if d.decided_by
                else None
            )
            is_delegated = bool(d.is_delegated or a.delegated_from_user_id or d.delegation_id)
            is_mismatched = bool(
                d.decision in ("approved", "rejected", "changes_requested")
                and assigned_uid
                and d.decided_by_user_id != assigned_uid
                and not is_delegated
            )
            decisions_out.append(
                ApprovalDecisionOut(
                    id=d.id,
                    decision=d.decision,
                    workflow_stage_id=d.workflow_stage_id or a.workflow_stage_id,
                    assigned_user_id=assigned_uid,
                    assigned_user_name=assigned_uname,
                    required_role_type=d.required_role_type or a.approver_role_type,
                    decided_by_user_id=d.decided_by_user_id,
                    decided_by_name=d.decided_by.full_name if d.decided_by else None,
                    decided_by_role=verified_role,
                    delegation_id=d.delegation_id or a.delegation_id,
                    is_delegated=is_delegated,
                    is_mismatched=is_mismatched,
                    student_visible_remarks=d.student_visible_remarks,
                    internal_notes=d.internal_notes if show_internal else None,
                    created_at=d.created_at,
                )
            )
        assignments_out.append(
            ApprovalAssignmentOut(
                id=a.id,
                stage_order=a.stage_order,
                stage_key=a.stage_key,
                stage_name=a.stage_name,
                office_label=a.office_label,
                approver_role_type=a.approver_role_type,
                required_role_label=get_required_role_label(a.approver_role_type),
                parallel_group=a.parallel_group,
                assigned_user_id=a.assigned_user_id,
                assigned_user_name=a.assigned_user.full_name if a.assigned_user else None,
                delegated_from_name=a.delegated_from_user.full_name if a.delegated_from_user else None,
                delegation_id=a.delegation_id,
                status=a.status,
                sla_working_days=a.sla_working_days,
                due_at=a.due_at,
                activated_at=a.activated_at,
                decided_at=a.decided_at,
                student_visible_message=a.student_visible_message,
                can_act=can_act,
                can_reassign=can_reassign,
                decisions=decisions_out,
            )
        )

    issued_out = None
    if req.issued_document:
        doc = req.issued_document
        issued_out = IssuedDocumentOut(
            id=doc.id,
            request_id=doc.request_id,
            document_reference_number=doc.document_reference_number,
            verification_code=doc.verification_code,
            signature_status=doc.signature_status,
            signatory_name=doc.signatory_name,
            signatory_title=doc.signatory_title,
            issued_at=doc.issued_at,
            download_count=doc.download_count,
            document_type_name=req.document_type.name if req.document_type else None,
            student_name=req.student.full_name if req.student else None,
        )

    escs_out = [
        EscalationOut(
            id=e.id,
            request_id=e.request_id,
            request_reference=req.reference_number,
            document_type_name=req.document_type.name if req.document_type else None,
            assignment_id=e.assignment_id,
            trigger_type=e.trigger_type,
            reason=e.reason,
            status=e.status,
            assigned_to_user_id=e.assigned_to_user_id,
            assigned_to_name=e.assigned_to.full_name if e.assigned_to else None,
            raised_by_name=e.raised_by.full_name if e.raised_by else "System",
            resolution_notes=e.resolution_notes,
            created_at=e.created_at,
            resolved_at=e.resolved_at,
        )
        for e in sorted(req.escalations, key=lambda x: x.created_at, reverse=True)
    ]

    return DocumentRequestDetail(
        **base.model_dump(),
        needed_by_date=req.needed_by_date,
        completed_at=req.completed_at,
        workflow_version_id=req.workflow_version_id,
        correction_notes=req.correction_notes,
        correction_requested_fields=req.correction_requested_fields or [],
        correction_requested_docs=req.correction_requested_docs or [],
        rejection_reason=req.rejection_reason,
        withdrawal_reason=req.withdrawal_reason,
        revision_number=req.revision_number,
        field_values={fv.field_key: fv.value_text or "" for fv in req.field_values},
        form_fields=(
            [FormFieldOut.model_validate(f) for f in sorted(req.document_type.form_fields, key=lambda x: x.display_order)]
            if req.document_type
            else []
        ),
        supporting_requirements=(
            [SupportingDocReqOut.model_validate(r) for r in sorted(req.document_type.supporting_requirements, key=lambda x: x.display_order)]
            if req.document_type
            else []
        ),
        uploaded_documents=[
            UploadedDocOut.model_validate(u)
            for u in req.uploaded_documents
            if u.is_active
        ],
        approval_assignments=assignments_out,
        issued_document=issued_out,
        student_profile=sp_out,
        escalations=escs_out,
    )


@router.get("", response_model=list[DocumentRequestListItem])
def list_requests(
    scope: str = Query(default="mine", description="mine | inbox | department | all | completed_reviews"),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    document_type_id: Optional[str] = Query(default=None),
    department_id: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(user.role_codes)
    stmt = (
        select(DocumentRequest)
        .options(
            joinedload(DocumentRequest.document_type),
            joinedload(DocumentRequest.student).joinedload(User.student_profile),
            joinedload(DocumentRequest.department),
            joinedload(DocumentRequest.approval_assignments),
        )
        .order_by(desc(DocumentRequest.updated_at))
    )

    if scope == "mine" or roles == {"student"}:
        stmt = stmt.where(DocumentRequest.student_id == user.id)
    elif scope == "inbox":
        if not (roles & {"faculty", "department_authority", "admin"}):
            raise HTTPException(status_code=403, detail="Only faculty and officers have a review inbox.")
        # Strictly show ONLY actionable requests assigned to this authenticated user
        # (or actively delegated to them matching document type scope and stage order).
        today = utcnow().date()
        active_delegations = (
            db.execute(
                select(DelegationRecord).where(
                    DelegationRecord.alternate_user_id == user.id,
                    DelegationRecord.is_active.is_(True),
                    DelegationRecord.start_date <= today,
                    DelegationRecord.end_date >= today,
                )
            )
            .scalars()
            .all()
        )
        delegated_pairs = []
        for delg in active_delegations:
            if delg.delegation_permissions not in ("approve_and_review", "approve", "full"):
                continue
            delegated_pairs.append(delg)

        candidate_req_ids = set(
            db.execute(
                select(ApprovalAssignment.request_id)
                .join(DocumentRequest, DocumentRequest.id == ApprovalAssignment.request_id)
                .where(
                    ApprovalAssignment.assigned_user_id == user.id,
                    ApprovalAssignment.status.in_(["pending", "in_review", "escalated"]),
                    ApprovalAssignment.stage_order == DocumentRequest.current_stage_order,
                )
            ).scalars().all()
        )
        for delg in delegated_pairs:
            q_del = (
                select(ApprovalAssignment.request_id)
                .join(DocumentRequest, DocumentRequest.id == ApprovalAssignment.request_id)
                .where(
                    ApprovalAssignment.assigned_user_id == delg.unavailable_user_id,
                    ApprovalAssignment.status.in_(["pending", "in_review", "escalated"]),
                    ApprovalAssignment.stage_order == DocumentRequest.current_stage_order,
                )
            )
            doc_ids = delg.applicable_document_type_ids or []
            if doc_ids:
                q_del = q_del.where(DocumentRequest.document_type_id.in_(doc_ids))
            candidate_req_ids.update(db.execute(q_del).scalars().all())

        stmt = stmt.where(DocumentRequest.id.in_(candidate_req_ids)) if candidate_req_ids else stmt.where(DocumentRequest.id == "__none__")
    elif scope == "completed_reviews":
        if not (roles & {"faculty", "department_authority", "admin"}):
            raise HTTPException(status_code=403, detail="Forbidden.")
        decided_ids = select(ApprovalDecision.request_id).where(ApprovalDecision.decided_by_user_id == user.id)
        stmt = stmt.where(DocumentRequest.id.in_(decided_ids))
    elif scope == "department":
        if not (roles & {"department_authority", "admin"}):
            raise HTTPException(status_code=403, detail="Department authority access required.")
        if "admin" not in roles and user.faculty_profile:
            stmt = stmt.where(DocumentRequest.department_id == user.faculty_profile.department_id)
    elif scope == "all":
        if "admin" not in roles:
            raise HTTPException(status_code=403, detail="Administrative access required.")
    else:
        stmt = stmt.where(DocumentRequest.student_id == user.id)

    if status_filter:
        stmt = stmt.where(DocumentRequest.status == status_filter)
    if document_type_id:
        stmt = stmt.where(DocumentRequest.document_type_id == document_type_id)
    if department_id:
        stmt = stmt.where(DocumentRequest.department_id == department_id)
    if priority:
        stmt = stmt.where(DocumentRequest.priority == priority)

    rows = db.execute(stmt).unique().scalars().all()
    if search:
        q = search.strip().lower()
        rows = [
            r for r in rows
            if q in r.reference_number.lower()
            or q in r.purpose_summary.lower()
            or (r.document_type and q in r.document_type.name.lower())
            or (r.student and q in r.student.full_name.lower())
        ]
    return [_serialize_list_item(r, user) for r in rows]


@router.post("", response_model=DocumentRequestDetail, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: RequestCreateIn,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    doc_type = db.execute(
        select(DocumentType)
        .options(
            joinedload(DocumentType.form_fields),
            joinedload(DocumentType.supporting_requirements),
        )
        .where(DocumentType.id == payload.document_type_id, DocumentType.is_active.is_(True))
    ).unique().scalar_one_or_none()
    if not doc_type:
        raise HTTPException(status_code=404, detail="Selected document service is not currently available.")

    if not user.student_profile:
        raise HTTPException(status_code=400, detail="Your student profile is incomplete. Please contact Student Services.")

    # Gentle duplicate check warning only when identical active request was just created with same purpose
    purpose = payload.purpose_summary.strip() or payload.field_values.get("purpose", "").strip()
    if payload.submit_immediately and purpose:
        existing_dup = db.execute(
            select(DocumentRequest.id).where(
                DocumentRequest.student_id == user.id,
                DocumentRequest.document_type_id == doc_type.id,
                DocumentRequest.purpose_summary == purpose,
                DocumentRequest.status.in_(["submitted", "under_review", "awaiting_approval", "resubmitted"]),
            )
        ).scalar_one_or_none()
        if existing_dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active request for this document with the same purpose. Please track that request instead of submitting a duplicate.",
            )

    req = DocumentRequest(
        reference_number=generate_reference_number(db, doc_type.code),
        student_id=user.id,
        department_id=user.student_profile.department_id,
        document_type_id=doc_type.id,
        status="draft",
        priority=payload.priority if payload.priority in ("normal", "urgent") else "normal",
        purpose_summary=purpose[:280],
        needed_by_date=payload.needed_by_date,
    )
    db.add(req)
    db.flush()

    for key, val in (payload.field_values or {}).items():
        db.add(ApplicationFieldValue(request_id=req.id, field_key=key, value_text=str(val)))

    record_audit(
        db,
        actor=user,
        action="request.draft_created",
        entity_type="document_request",
        entity_id=req.id,
        summary=f"Created draft {req.reference_number} for {doc_type.name}.",
    )
    db.commit()

    if payload.submit_immediately:
        req = _load_request_full(db, req.id)
        submit_request(db, req, user)

    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.get("/{request_id}", response_model=DocumentRequestDetail)
def get_request(
    request_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="We couldn't find that request.")
    if not _user_can_view_request(user, req):
        raise HTTPException(status_code=403, detail="You don't have permission to view this request.")
    return _serialize_detail(req, user, db)


@router.patch("/{request_id}", response_model=DocumentRequestDetail)
def update_request(
    request_id: str,
    payload: RequestUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can update this draft.")
    if req.status not in ("draft", "awaiting_student_action"):
        raise HTTPException(
            status_code=409,
            detail="Only drafts or applications awaiting corrections can be edited.",
        )

    changed_keys: list[str] = []
    if payload.purpose_summary is not None and payload.purpose_summary != req.purpose_summary:
        req.purpose_summary = payload.purpose_summary.strip()
        changed_keys.append("purpose_summary")
    if payload.needed_by_date is not None:
        req.needed_by_date = payload.needed_by_date
    if payload.priority in ("normal", "urgent"):
        req.priority = payload.priority

    existing_vals = {fv.field_key: fv for fv in req.field_values}
    allowed_fields = set(req.correction_requested_fields or [])
    for key, val in (payload.field_values or {}).items():
        if req.status == "awaiting_student_action" and allowed_fields and key not in allowed_fields:
            continue
        str_val = str(val)
        if key in existing_vals:
            if existing_vals[key].value_text != str_val:
                existing_vals[key].value_text = str_val
                changed_keys.append(key)
        else:
            db.add(ApplicationFieldValue(request_id=req.id, field_key=key, value_text=str_val))
            changed_keys.append(key)

    db.commit()
    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.post("/{request_id}/submit", response_model=DocumentRequestDetail)
def submit_draft(
    request_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can submit this request.")
    if req.status == "awaiting_student_action":
        resubmit_after_correction(db, request=req, student=user, changed_field_keys=list(req.correction_requested_fields or []))
    else:
        submit_request(db, req, user)
    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.post("/{request_id}/resubmit", response_model=DocumentRequestDetail)
def resubmit_request(
    request_id: str,
    payload: RequestUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can resubmit this request.")
    if req.status != "awaiting_student_action":
        raise HTTPException(status_code=409, detail="This request is not currently awaiting corrections.")

    changed_keys: list[str] = []
    if payload.purpose_summary is not None and payload.purpose_summary != req.purpose_summary:
        req.purpose_summary = payload.purpose_summary.strip()
        changed_keys.append("purpose_summary")
    existing_vals = {fv.field_key: fv for fv in req.field_values}
    for key, val in (payload.field_values or {}).items():
        str_val = str(val)
        if key in existing_vals:
            if existing_vals[key].value_text != str_val:
                existing_vals[key].value_text = str_val
                changed_keys.append(key)
        else:
            db.add(ApplicationFieldValue(request_id=req.id, field_key=key, value_text=str_val))
            changed_keys.append(key)
    db.flush()
    req = _load_request_full(db, req.id)
    resubmit_after_correction(db, request=req, student=user, changed_field_keys=changed_keys, change_note=payload.change_note)
    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.post("/{request_id}/withdraw", response_model=DocumentRequestDetail)
def withdraw_request(
    request_id: str,
    payload: RequestWithdrawIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can withdraw this request.")
    if req.status not in WITHDRAWABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail="This request can no longer be withdrawn because it has already been finalized or issued.",
        )
    validate_transition(req.status, "withdrawn")
    req.status = "withdrawn"
    req.withdrawal_reason = payload.reason
    req.completed_at = utcnow()
    req.version += 1
    for a in req.approval_assignments:
        if a.status in ("upcoming", "pending", "in_review", "escalated"):
            a.status = "skipped"
    record_audit(
        db,
        actor=user,
        action="request.withdrawn",
        entity_type="document_request",
        entity_id=req.id,
        summary=f"Student withdrew {req.reference_number}.",
    )
    db.commit()
    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.post("/{request_id}/escalate", response_model=EscalationOut, status_code=status.HTTP_201_CREATED)
def student_request_escalation(
    request_id: str,
    payload: StudentEscalationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can request assistance on this application.")
    if req.status not in ("submitted", "under_review", "awaiting_approval", "resubmitted", "escalated"):
        raise HTTPException(status_code=409, detail="Escalation isn't available for this request status.")

    dept_auth = _find_department_authority(db, req.department_id)
    active_a = next((a for a in req.approval_assignments if a.status in ("pending", "in_review", "escalated")), None)

    esc = EscalationRecord(
        request_id=req.id,
        assignment_id=active_a.id if active_a else None,
        trigger_type="student_request",
        reason=payload.reason.strip(),
        raised_by_user_id=user.id,
        assigned_to_user_id=dept_auth.id if dept_auth else None,
    )
    db.add(esc)
    req.is_escalated = True
    if req.status != "escalated":
        req.status = "escalated"

    if dept_auth:
        create_notification(
            db,
            user_id=dept_auth.id,
            request_id=req.id,
            category="escalated",
            title="Student requested assistance",
            message=f"{user.full_name} requested assistance on {req.reference_number}: {payload.reason.strip()}",
            send_email_copy=True,
        )
    record_audit(
        db,
        actor=user,
        action="request.student_escalation",
        entity_type="document_request",
        entity_id=req.id,
        summary=f"Student requested escalation on {req.reference_number}.",
    )
    db.commit()
    db.refresh(esc)
    return EscalationOut(
        id=esc.id,
        request_id=esc.request_id,
        request_reference=req.reference_number,
        document_type_name=req.document_type.name if req.document_type else None,
        assignment_id=esc.assignment_id,
        trigger_type=esc.trigger_type,
        reason=esc.reason,
        status=esc.status,
        assigned_to_user_id=esc.assigned_to_user_id,
        assigned_to_name=dept_auth.full_name if dept_auth else None,
        raised_by_name=user.full_name,
        created_at=esc.created_at,
    )


@router.post("/{request_id}/documents", response_model=UploadedDocOut, status_code=status.HTTP_201_CREATED)
async def upload_supporting_document(
    request_id: str,
    doc_key: str = Form(default="supporting"),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can upload documents to this request.")
    if req.status not in ("draft", "awaiting_student_action"):
        raise HTTPException(status_code=409, detail="Supporting files can only be uploaded for drafts or correction requests.")

    data = await file.read()
    max_mb = 10
    if req.document_type:
        matching_req = next((r for r in req.document_type.supporting_requirements if r.doc_key == doc_key), None)
        if matching_req:
            max_mb = matching_req.max_size_mb

    safe_name, mime_type, checksum = validate_upload_content(
        file.filename or "document.pdf",
        file.content_type or "application/octet-stream",
        data,
        max_size_mb=max_mb,
    )
    ext = safe_name.rsplit(".", 1)[-1].lower()
    storage = get_storage()
    storage_key = generate_storage_key(f"requests/{req.id}", ext)
    storage.save(storage_key, data, mime_type)

    # Replace any prior active upload for the same doc_key
    for existing in req.uploaded_documents:
        if existing.doc_key == doc_key and existing.is_active:
            existing.is_active = False

    doc = UploadedDocument(
        request_id=req.id,
        doc_key=doc_key,
        original_filename=safe_name,
        storage_key=storage_key,
        storage_backend=storage.name,
        mime_type=mime_type,
        file_size_bytes=len(data),
        sha256_checksum=checksum,
        uploaded_by_user_id=user.id,
        is_active=True,
    )
    db.add(doc)
    record_audit(
        db,
        actor=user,
        action="document.uploaded",
        entity_type="uploaded_document",
        entity_id=req.id,
        summary=f"Uploaded '{safe_name}' for {req.reference_number}.",
    )
    db.commit()
    db.refresh(doc)
    return UploadedDocOut.model_validate(doc)


@router.get("/{request_id}/documents/{doc_id}/download")
def download_supporting_document(
    request_id: str,
    doc_id: str,
    inline: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if not _user_can_view_request(user, req):
        raise HTTPException(status_code=403, detail="You don't have permission to access this file.")
    doc = next((d for d in req.uploaded_documents if d.id == doc_id), None)
    if not doc:
        raise HTTPException(status_code=404, detail="Supporting file not found.")

    data = get_storage().load(doc.storage_key)
    disposition = "inline" if inline else "attachment"
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{doc.original_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{request_id}/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supporting_document(
    request_id: str,
    doc_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if req.student_id != user.id:
        raise HTTPException(status_code=403, detail="Only the applicant can remove supporting files.")
    if req.status not in ("draft", "awaiting_student_action"):
        raise HTTPException(status_code=409, detail="Files cannot be removed after submission.")
    doc = next((d for d in req.uploaded_documents if d.id == doc_id and d.is_active), None)
    if not doc:
        raise HTTPException(status_code=404, detail="File not found.")
    doc.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{request_id}/assignments/{assignment_id}/decide", response_model=DocumentRequestDetail)
def decide_assignment(
    request_id: str,
    assignment_id: str,
    payload: ApprovalDecisionIn,
    user: User = Depends(require_roles("faculty", "department_authority", "admin")),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    assignment = next((a for a in req.approval_assignments if a.id == assignment_id), None)
    if not assignment:
        raise HTTPException(status_code=404, detail="Approval stage not found.")

    process_approval_decision(
        db,
        request=req,
        assignment=assignment,
        actor=user,
        decision=payload.decision,
        expected_version=payload.expected_version,
        student_visible_remarks=payload.student_visible_remarks,
        internal_notes=payload.internal_notes,
        requested_fields=payload.requested_fields,
        requested_docs=payload.requested_docs,
        forward_to_user_id=payload.forward_to_user_id,
    )
    full = _load_request_full(db, req.id)
    return _serialize_detail(full, user, db)


@router.get("/{request_id}/issued-document/download")
def download_issued_document(
    request_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _load_request_full(db, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if not _user_can_view_request(user, req):
        raise HTTPException(status_code=403, detail="You don't have permission to download this document.")
    if not req.issued_document:
        raise HTTPException(status_code=404, detail="The final document has not been issued yet.")

    issued = req.issued_document
    data = get_storage().load(issued.storage_key)
    issued.download_count += 1
    db.commit()
    filename = f"{issued.document_reference_number}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
