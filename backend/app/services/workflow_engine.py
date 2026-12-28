from __future__ import annotations

import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import utcnow
from app.models import (
    ApplicationRevision,
    ApprovalAssignment,
    ApprovalDecision,
    ApprovalWorkflow,
    DelegationRecord,
    Department,
    DocumentRequest,
    DocumentType,
    EscalationRecord,
    FacultyProfile,
    StudentProfile,
    User,
    UserRole,
    Role,
    WorkflowStage,
    WorkflowVersion,
)
from app.services.audit_service import create_notification, record_audit
from app.services.calendar_service import add_working_days, working_day_deadline_datetime


# Controlled request state machine
ALLOWED_REQUEST_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"submitted", "withdrawn"},
    "submitted": {"under_review", "awaiting_approval", "withdrawn"},
    "under_review": {
        "awaiting_approval",
        "awaiting_student_action",
        "escalated",
        "approved",
        "rejected",
        "withdrawn",
    },
    "awaiting_approval": {
        "under_review",
        "awaiting_student_action",
        "escalated",
        "approved",
        "rejected",
        "withdrawn",
    },
    "awaiting_student_action": {"resubmitted", "withdrawn"},
    "resubmitted": {"under_review", "awaiting_approval", "escalated", "withdrawn"},
    "escalated": {
        "under_review",
        "awaiting_approval",
        "awaiting_student_action",
        "approved",
        "rejected",
    },
    "approved": {"document_processing", "document_ready", "completed"},
    "document_processing": {"document_ready", "completed"},
    "document_ready": {"completed"},
    "completed": set(),
    "rejected": set(),
    "withdrawn": set(),
}

WITHDRAWABLE_STATUSES = {"draft", "submitted", "under_review", "awaiting_approval", "awaiting_student_action", "resubmitted"}


def validate_transition(current_status: str, target_status: str) -> None:
    if current_status == target_status:
        return
    allowed = ALLOWED_REQUEST_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This action isn't available while the request is in '{current_status.replace('_', ' ')}' status.",
        )


def generate_reference_number(db: Session, doc_code: str) -> str:
    year = utcnow().year
    prefix = f"CF-{year}-{doc_code[:4].upper()}"
    for _ in range(10):
        suffix = secrets.randbelow(9000) + 1000
        candidate = f"{prefix}-{suffix}"
        exists = db.execute(
            select(DocumentRequest.id).where(DocumentRequest.reference_number == candidate)
        ).scalar_one_or_none()
        if not exists:
            return candidate
    return f"{prefix}-{secrets.token_hex(3).upper()}"


def evaluate_stage_condition(condition: Optional[dict[str, Any]], field_map: dict[str, str]) -> bool:
    """Evaluate simple JSON routing conditions cleanly."""
    if not condition:
        return True
    field_key = condition.get("field")
    if not field_key:
        return True
    raw_value = field_map.get(field_key, "")
    op = condition.get("op", "equals")
    expected = condition.get("value")

    if op == "equals":
        return str(raw_value).strip().lower() == str(expected).strip().lower()
    if op == "not_equals":
        return str(raw_value).strip().lower() != str(expected).strip().lower()
    if op == "in":
        return str(raw_value).strip().lower() in [str(x).strip().lower() for x in (expected or [])]
    if op == "not_empty":
        return bool(str(raw_value).strip())
    if op in ("gte", "gt", "lte", "lt"):
        try:
            num_val = float(raw_value)
            num_exp = float(expected)
            if op == "gte":
                return num_val >= num_exp
            if op == "gt":
                return num_val > num_exp
            if op == "lte":
                return num_val <= num_exp
            if op == "lt":
                return num_val < num_exp
        except (TypeError, ValueError):
            return False
    return True


def _find_department_authority(db: Session, department_id: str) -> Optional[User]:
    dept = db.get(Department, department_id)
    if dept and dept.hod_user_id:
        hod = db.get(User, dept.hod_user_id)
        if hod and hod.is_active:
            return hod

    # Fallback: any active faculty in department with department_authority role
    stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .join(FacultyProfile, FacultyProfile.user_id == User.id)
        .where(
            User.is_active.is_(True),
            Role.code == "department_authority",
            FacultyProfile.department_id == department_id,
        )
        .limit(1)
    )
    user = db.execute(stmt).scalar_one_or_none()
    if user:
        return user

    # Last fallback: any active admin
    admin_stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(User.is_active.is_(True), Role.code == "admin")
        .limit(1)
    )
    return db.execute(admin_stmt).scalar_one_or_none()


def _find_faculty_with_responsibility(
    db: Session, responsibility: str, department_id: str
) -> Optional[User]:
    # Prefer same department first
    same_dept = (
        db.execute(
            select(FacultyProfile)
            .join(User, User.id == FacultyProfile.user_id)
            .where(User.is_active.is_(True), FacultyProfile.department_id == department_id)
        )
        .scalars()
        .all()
    )
    for prof in same_dept:
        if responsibility in (prof.responsibilities or []):
            return prof.user

    # Cross-department institutional office (e.g., admin_office, examination_office)
    all_profs = (
        db.execute(
            select(FacultyProfile)
            .join(User, User.id == FacultyProfile.user_id)
            .where(User.is_active.is_(True))
        )
        .scalars()
        .all()
    )
    for prof in all_profs:
        if responsibility in (prof.responsibilities or []):
            return prof.user
    return None


def resolve_stage_assignee(
    db: Session,
    stage: WorkflowStage,
    request: DocumentRequest,
) -> Optional[User]:
    """Resolve the primary intended approver for a workflow stage."""
    role_type = stage.approver_role_type

    if role_type == "specific_user" and stage.specific_user_id:
        u = db.get(User, stage.specific_user_id)
        if u and u.is_active:
            return u

    if role_type == "academic_advisor":
        student_prof = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == request.student_id)
        ).scalar_one_or_none()
        if student_prof and student_prof.academic_advisor_id:
            advisor = db.get(User, student_prof.academic_advisor_id)
            if advisor and advisor.is_active:
                return advisor

    if role_type == "hod":
        dept = db.get(Department, request.department_id)
        if dept and dept.hod_user_id:
            hod = db.get(User, dept.hod_user_id)
            if hod and hod.is_active:
                return hod

    # Match responsibility tag
    found = _find_faculty_with_responsibility(db, role_type, request.department_id)
    if found:
        return found

    # Admin office fallback
    if role_type in ("admin_office", "examination_office"):
        admin = db.execute(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.is_active.is_(True), Role.code == "admin")
            .limit(1)
        ).scalar_one_or_none()
        if admin:
            return admin

    return _find_department_authority(db, request.department_id)


def find_active_delegation(
    db: Session,
    user_id: str,
    document_type_id: str,
    on_date: Optional[date] = None,
) -> Optional[DelegationRecord]:
    today = on_date or utcnow().date()
    records = (
        db.execute(
            select(DelegationRecord).where(
                DelegationRecord.unavailable_user_id == user_id,
                DelegationRecord.is_active.is_(True),
                DelegationRecord.start_date <= today,
                DelegationRecord.end_date >= today,
            )
            .order_by(DelegationRecord.created_at.desc())
        )
        .scalars()
        .all()
    )
    for rec in records:
        doc_ids = rec.applicable_document_type_ids or []
        if not doc_ids or document_type_id in doc_ids:
            return rec
    return None


def get_active_workflow_version(db: Session, document_type_id: str) -> WorkflowVersion:
    workflow = db.execute(
        select(ApprovalWorkflow).where(
            ApprovalWorkflow.document_type_id == document_type_id,
            ApprovalWorkflow.is_active.is_(True),
        )
        .order_by(ApprovalWorkflow.updated_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active approval workflow is configured for this document type yet.",
        )

    version = db.execute(
        select(WorkflowVersion)
        .options(joinedload(WorkflowVersion.stages))
        .where(
            WorkflowVersion.workflow_id == workflow.id,
            WorkflowVersion.is_published.is_(True),
        )
        .order_by(WorkflowVersion.version_number.desc())
        .limit(1)
    ).unique().scalar_one_or_none()

    if not version or not version.stages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The approval workflow for this document type has no stages configured.",
        )
    return version


# Human-readable labels for verified institutional role types
ROLE_TYPE_LABELS: dict[str, str] = {
    "academic_advisor": "Academic Advisor",
    "subject_faculty": "Subject Faculty",
    "internship_coordinator": "Internship Coordinator",
    "department_coordinator": "Department Coordinator",
    "hod": "Head of Department",
    "department_office": "Department Office",
    "examination_office": "Examination Office",
    "hostel_warden": "Hostel Warden",
    "admin_office": "Administrative Officer",
    "specific_user": "Designated Reviewer",
}


def get_required_role_label(role_type: Optional[str]) -> str:
    if not role_type:
        return "Reviewer"
    return ROLE_TYPE_LABELS.get(role_type, role_type.replace("_", " ").title())


def get_verified_role_label(user: User, preferred_role_type: Optional[str] = None) -> str:
    """Derive the actor's actual verified institutional role from DB role/profile records.

    NEVER derives the actor's role blindly from the workflow stage's office_label.
    """
    roles = set(user.role_codes)
    responsibilities = set(user.faculty_profile.responsibilities or []) if user.faculty_profile else set()

    # If the user actually holds the required institutional responsibility, display that specific verified role
    if preferred_role_type and preferred_role_type in responsibilities:
        return ROLE_TYPE_LABELS.get(preferred_role_type, preferred_role_type.replace("_", " ").title())

    # Otherwise derive strictly from their verified account roles and profile responsibilities
    if "admin" in roles:
        return "Administrative Officer"
    if "department_authority" in roles or "hod" in responsibilities:
        return "Head of Department"
    for key in (
        "academic_advisor",
        "department_office",
        "internship_coordinator",
        "department_coordinator",
        "examination_office",
        "hostel_warden",
        "subject_faculty",
    ):
        if key in responsibilities:
            return ROLE_TYPE_LABELS[key]
    if "faculty" in roles:
        return "Faculty Member"
    if "student" in roles:
        return "Student"
    return "User"


def get_valid_delegation_for_actor(
    db: Session,
    actor_id: str,
    assignment: ApprovalAssignment,
    request: DocumentRequest,
    on_date: Optional[date] = None,
) -> Optional[DelegationRecord]:
    """Return an active DelegationRecord if actor_id is legitimately delegated for assignment.assigned_user_id."""
    if not assignment.assigned_user_id:
        return None
    today = on_date or utcnow().date()
    records = (
        db.execute(
            select(DelegationRecord).where(
                DelegationRecord.unavailable_user_id == assignment.assigned_user_id,
                DelegationRecord.alternate_user_id == actor_id,
                DelegationRecord.is_active.is_(True),
                DelegationRecord.start_date <= today,
                DelegationRecord.end_date >= today,
            )
            .order_by(DelegationRecord.created_at.desc())
        )
        .scalars()
        .all()
    )
    for rec in records:
        doc_ids = rec.applicable_document_type_ids or []
        if not doc_ids or request.document_type_id in doc_ids:
            if rec.delegation_permissions in ("approve_and_review", "approve", "full"):
                return rec
    return None


def _is_assignment_active_for_action(assignment: ApprovalAssignment, request: DocumentRequest) -> bool:
    if assignment.status not in ("pending", "in_review", "escalated"):
        return False
    # Verify this stage is part of the currently active stage order (not a future/completed stage)
    if request.current_stage_order is not None and assignment.stage_order != request.current_stage_order:
        return False
    return True


def activate_assignment_with_delegation(
    db: Session,
    assignment: ApprovalAssignment,
    request: DocumentRequest,
    actor: Optional[User] = None,
) -> tuple[bool, bool]:
    """Activate an assignment, applying delegation if primary approver is unavailable.

    Returns (was_delegated, escalated_no_alternate).
    """
    now = utcnow()
    assignment.activated_at = now
    assignment.due_at = working_day_deadline_datetime(now, assignment.sla_working_days, db)

    primary_user = db.get(User, assignment.assigned_user_id) if assignment.assigned_user_id else None
    if not primary_user or not primary_user.is_active:
        # Handle deactivated account gracefully by escalating to department authority
        dept_auth = _find_department_authority(db, request.department_id)
        assignment.assigned_user_id = dept_auth.id if dept_auth else None
        assignment.status = "escalated"
        assignment.escalated_at = now
        assignment.student_visible_message = (
            f"Your request is being routed by the {assignment.office_label} as the designated reviewer is currently inactive."
        )
        esc = EscalationRecord(
            request_id=request.id,
            assignment_id=assignment.id,
            trigger_type="no_alternate",
            reason="Assigned reviewer account is inactive; escalated to department authority for reassignment.",
            assigned_to_user_id=dept_auth.id if dept_auth else None,
        )
        db.add(esc)
        request.is_escalated = True
        if dept_auth:
            create_notification(
                db,
                user_id=dept_auth.id,
                request_id=request.id,
                category="escalated",
                title="Reassignment needed for request",
                message=f"{request.reference_number} requires reassignment because the assigned approver account is inactive.",
                dedupe_key=f"inactive-{assignment.id}-{dept_auth.id}",
                send_email_copy=True,
            )
        record_audit(
            db,
            actor=actor,
            action="assignment.deactivated_escalated",
            entity_type="approval_assignment",
            entity_id=assignment.id,
            summary=f"Escalated {request.reference_number} due to inactive approver account.",
        )
        return False, True

    # Check active unavailability/delegation
    delegation = find_active_delegation(db, primary_user.id, request.document_type_id)
    if delegation:
        alt_user = db.get(User, delegation.alternate_user_id) if delegation.alternate_user_id else None
        if alt_user and alt_user.is_active:
            assignment.delegated_from_user_id = primary_user.id
            assignment.assigned_user_id = alt_user.id
            assignment.delegation_id = delegation.id
            assignment.status = "pending"
            assignment.student_visible_message = (
                f"Your request has been forwarded to an alternate approver ({alt_user.full_name}) for {assignment.office_label}."
            )
            create_notification(
                db,
                user_id=alt_user.id,
                request_id=request.id,
                category="delegation",
                title="Delegated request awaiting your review",
                message=f"{request.reference_number} has been routed to you on behalf of {primary_user.full_name}.",
                dedupe_key=f"delegated-alt-{assignment.id}-{alt_user.id}",
                send_email_copy=True,
            )
            create_notification(
                db,
                user_id=request.student_id,
                request_id=request.id,
                category="forwarded",
                title="Request routed to an alternate approver",
                message=f"Your request {request.reference_number} has been forwarded to an alternate approver at {assignment.office_label} so it stays on track.",
                dedupe_key=f"delegated-student-{assignment.id}-{alt_user.id}",
            )
            record_audit(
                db,
                actor=actor,
                action="assignment.delegated",
                entity_type="approval_assignment",
                entity_id=assignment.id,
                summary=f"Delegated {assignment.stage_name} from {primary_user.full_name} to {alt_user.full_name}.",
                metadata={"delegation_id": delegation.id, "from": primary_user.email, "to": alt_user.email},
            )
            return True, False
        else:
            # Unavailable with NO valid alternate -> escalate, NEVER auto-approve
            dept_auth = _find_department_authority(db, request.department_id)
            assignment.status = "escalated"
            assignment.escalated_at = now
            assignment.student_visible_message = (
                f"The designated approver for {assignment.office_label} is temporarily unavailable. "
                "The department authority has been notified to assign an alternate reviewer."
            )
            esc = EscalationRecord(
                request_id=request.id,
                assignment_id=assignment.id,
                trigger_type="no_alternate",
                reason=(
                    f"{primary_user.full_name} is unavailable ({delegation.reason}) "
                    "and no alternate approver is assigned."
                ),
                assigned_to_user_id=dept_auth.id if dept_auth else None,
            )
            db.add(esc)
            request.is_escalated = True
            if dept_auth:
                create_notification(
                    db,
                    user_id=dept_auth.id,
                    request_id=request.id,
                    category="escalated",
                    title="Alternate approver needed",
                    message=(
                        f"{request.reference_number} reached {primary_user.full_name}, who is unavailable "
                        "with no alternate designated. Please assign a reviewer."
                    ),
                    dedupe_key=f"noalt-{assignment.id}-{dept_auth.id}",
                    send_email_copy=True,
                )
            record_audit(
                db,
                actor=actor,
                action="assignment.no_alternate_escalated",
                entity_type="approval_assignment",
                entity_id=assignment.id,
                summary=f"Escalated {request.reference_number}: {primary_user.full_name} unavailable with no alternate.",
            )
            return False, True

    # Normal activation
    assignment.status = "pending"
    assignment.student_visible_message = f"Your application is with the {assignment.office_label}."
    create_notification(
        db,
        user_id=primary_user.id,
        request_id=request.id,
        category="submitted",
        title="New student request to review",
        message=f"{request.reference_number} ({assignment.stage_name}) is awaiting your review.",
        dedupe_key=f"assigned-{assignment.id}-{primary_user.id}",
        send_email_copy=True,
    )
    return False, False


def _sync_request_current_stage(request: DocumentRequest) -> None:
    active = [
        a for a in request.approval_assignments
        if a.status in ("pending", "in_review", "escalated")
    ]
    if active:
        active.sort(key=lambda x: x.stage_order)
        request.current_stage_order = active[0].stage_order
        request.current_office_label = active[0].office_label
        if any(a.status == "escalated" for a in active):
            request.is_escalated = True
            request.status = "escalated"
        elif request.status not in ("under_review", "awaiting_approval", "resubmitted"):
            request.status = "under_review"
    else:
        request.current_stage_order = None


def snapshot_request(db: Session, request: DocumentRequest, actor: Optional[User], note: str) -> None:
    field_map = {fv.field_key: fv.value_text for fv in request.field_values}
    docs = [
        {
            "id": d.id,
            "doc_key": d.doc_key,
            "original_filename": d.original_filename,
            "file_size_bytes": d.file_size_bytes,
        }
        for d in request.uploaded_documents
        if d.is_active
    ]
    rev = ApplicationRevision(
        request_id=request.id,
        revision_number=request.revision_number,
        snapshot_json={
            "purpose_summary": request.purpose_summary,
            "needed_by_date": request.needed_by_date.isoformat() if request.needed_by_date else None,
            "field_values": field_map,
            "documents": docs,
        },
        change_note=note,
        created_by_user_id=actor.id if actor else None,
    )
    db.add(rev)


def submit_request(db: Session, request: DocumentRequest, student: User) -> DocumentRequest:
    validate_transition(request.status, "submitted")

    version = get_active_workflow_version(db, request.document_type_id)
    doc_type = db.get(DocumentType, request.document_type_id)
    field_map = {fv.field_key: fv.value_text or "" for fv in request.field_values}

    # Validate required dynamic fields
    if doc_type:
        missing_fields = []
        for fd in doc_type.form_fields:
            if fd.is_required and not str(field_map.get(fd.field_key, "")).strip():
                missing_fields.append(fd.label)
        if missing_fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Please complete all required fields before submitting: {', '.join(missing_fields)}.",
            )

        active_doc_keys = {d.doc_key for d in request.uploaded_documents if d.is_active}
        missing_docs = [
            req.name
            for req in doc_type.supporting_requirements
            if req.is_required and req.doc_key not in active_doc_keys
        ]
        if missing_docs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Please upload the required supporting documents: {', '.join(missing_docs)}.",
            )

    now = utcnow()
    request.workflow_version_id = version.id
    request.submitted_at = now
    request.status = "submitted"
    request.version += 1

    # Snapshot initial revision
    snapshot_request(db, request, student, "Initial application submitted")

    # Build assignments from locked workflow version
    total_sla_days = 0
    stages = sorted(version.stages, key=lambda s: s.stage_order)
    created_assignments: list[ApprovalAssignment] = []
    for stage in stages:
        applies = evaluate_stage_condition(stage.condition_json, field_map)
        assignee = resolve_stage_assignee(db, stage, request) if applies else None
        assignment = ApprovalAssignment(
            request_id=request.id,
            workflow_stage_id=stage.id,
            stage_order=stage.stage_order,
            stage_key=stage.stage_key,
            stage_name=stage.stage_name,
            office_label=stage.office_label,
            approver_role_type=stage.approver_role_type,
            parallel_group=stage.parallel_group,
            assigned_user_id=assignee.id if assignee else None,
            status="upcoming" if applies else "skipped",
            sla_working_days=stage.sla_working_days,
            invalidate_on_edit=stage.invalidate_on_edit,
            student_visible_message=(
                None if applies else "This optional review stage is not required for your application."
            ),
        )
        db.add(assignment)
        created_assignments.append(assignment)
        if applies:
            total_sla_days += stage.sla_working_days

    db.flush()
    request.estimated_completion_date = add_working_days(
        now, max(total_sla_days, doc_type.estimated_days if doc_type else 3), db
    )

    # Activate first applicable stage (or parallel group)
    applicable = [a for a in created_assignments if a.status == "upcoming"]
    if not applicable:
        request.status = "approved"
        request.current_office_label = "Administrative Office"
    else:
        first = applicable[0]
        to_activate = (
            [a for a in applicable if a.parallel_group == first.parallel_group]
            if first.parallel_group
            else [first]
        )
        any_escalated = False
        for item in to_activate:
            _, esc = activate_assignment_with_delegation(db, item, request, actor=student)
            if esc:
                any_escalated = True
        request.current_stage_order = first.stage_order
        request.current_office_label = first.office_label
        request.status = "escalated" if any_escalated else "under_review"

    create_notification(
        db,
        user_id=student.id,
        request_id=request.id,
        category="submitted",
        title="Request submitted successfully",
        message=f"Your {doc_type.name if doc_type else 'document'} request ({request.reference_number}) is now with {request.current_office_label}.",
        dedupe_key=f"submitted-{request.id}",
        send_email_copy=True,
    )
    record_audit(
        db,
        actor=student,
        action="request.submitted",
        entity_type="document_request",
        entity_id=request.id,
        summary=f"Submitted {request.reference_number} locked to workflow version v{version.version_number}.",
    )
    db.commit()
    db.refresh(request)
    return request


def user_can_act_on_assignment(
    user: User,
    assignment: ApprovalAssignment,
    request: DocumentRequest,
    db: Optional[Session] = None,
) -> tuple[bool, Optional[DelegationRecord]]:
    """Strict authorization: ONLY the assigned approver or a legitimately authorized delegate may decide.

    Admins and department authorities do NOT get automatic bypass to approve another user's stage.
    Returns (allowed, active_delegation_if_used).
    """
    roles = set(user.role_codes)
    if not (roles & {"faculty", "department_authority", "admin"}):
        return False, None

    if not user.is_active:
        return False, None

    if not _is_assignment_active_for_action(assignment, request):
        return False, None

    if assignment.assigned_user_id and assignment.assigned_user_id == user.id:
        return True, None

    if db is not None:
        delegation = get_valid_delegation_for_actor(db, user.id, assignment, request)
        if delegation:
            return True, delegation

    return False, None


def user_can_reassign_assignment(
    user: User,
    assignment: ApprovalAssignment,
    request: DocumentRequest,
    db: Optional[Session] = None,
) -> bool:
    """Allow reassignment by the assigned approver/delegate, OR by dept authority/admin ONLY when escalated."""
    can_act, _ = user_can_act_on_assignment(user, assignment, request, db=db)
    if can_act:
        return True
    if assignment.status == "escalated":
        roles = set(user.role_codes)
        if "admin" in roles:
            return True
        if "department_authority" in roles and user.faculty_profile:
            if user.faculty_profile.department_id == request.department_id:
                return True
    return False


def process_approval_decision(
    db: Session,
    *,
    request: DocumentRequest,
    assignment: ApprovalAssignment,
    actor: User,
    decision: str,  # approve, request_changes, reject, forward
    expected_version: Optional[int],
    student_visible_remarks: Optional[str] = None,
    internal_notes: Optional[str] = None,
    requested_fields: Optional[list[str]] = None,
    requested_docs: Optional[list[str]] = None,
    forward_to_user_id: Optional[str] = None,
) -> DocumentRequest:
    # Optimistic concurrency guard
    if expected_version is not None and request.version != expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This request was updated by another reviewer moments ago. Please refresh and try again.",
        )

    if assignment.request_id != request.id:
        raise HTTPException(status_code=400, detail="Approval stage does not belong to this request.")

    if assignment.status in ("approved", "rejected", "skipped"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This review stage has already been finalized.",
        )

    if not _is_assignment_active_for_action(assignment, request):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This review stage is not currently active for action.",
        )

    # Snapshot original assigned user ID before any reassignment mutates it
    original_assigned_user_id = assignment.assigned_user_id
    used_delegation: Optional[DelegationRecord] = None
    if decision == "forward":
        if not user_can_reassign_assignment(actor, assignment, request, db=db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to reassign this approval stage.",
            )
    else:
        allowed, used_delegation = user_can_act_on_assignment(actor, assignment, request, db=db)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not the assigned approver or an authorized delegate for this stage.",
            )

    if decision in ("reject", "request_changes") and not (student_visible_remarks or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a clear reason so the student knows how to proceed.",
        )

    is_delegated_action = bool(used_delegation is not None or assignment.delegation_id is not None)
    active_delegation_id = used_delegation.id if used_delegation else assignment.delegation_id
    verified_actor_role = get_verified_role_label(actor, assignment.approver_role_type)

    now = utcnow()
    request.version += 1
    assignment.version += 1

    if decision == "forward":
        if not forward_to_user_id:
            raise HTTPException(status_code=400, detail="Please choose an authorized reviewer to forward to.")
        target = db.get(User, forward_to_user_id)
        if not target or not target.is_active or "student" in target.role_codes and len(target.role_codes) == 1:
            raise HTTPException(status_code=400, detail="Selected recipient is not an active authorized reviewer.")

        prev_user_id = assignment.assigned_user_id
        assignment.delegated_from_user_id = prev_user_id
        assignment.assigned_user_id = target.id
        assignment.status = "pending"
        assignment.due_at = working_day_deadline_datetime(now, assignment.sla_working_days, db)
        assignment.student_visible_message = (
            student_visible_remarks
            or f"Your request has been forwarded to {target.full_name} at {assignment.office_label}."
        )
        db.add(
            ApprovalDecision(
                assignment_id=assignment.id,
                request_id=request.id,
                workflow_stage_id=assignment.workflow_stage_id,
                assigned_user_id=original_assigned_user_id,
                required_role_type=assignment.approver_role_type,
                decided_by_user_id=actor.id,
                decided_by_role=verified_actor_role,
                delegation_id=active_delegation_id,
                is_delegated=True,
                decision="reassigned",
                student_visible_remarks=assignment.student_visible_message,
                internal_notes=internal_notes,
            )
        )
        # Resolve any open no_alternate escalations on this stage
        for esc in request.escalations:
            if esc.assignment_id == assignment.id and esc.status in ("open", "acknowledged"):
                esc.status = "resolved"
                esc.resolution_notes = f"Reassigned to {target.full_name} by {actor.full_name}."
                esc.resolved_at = now

        _sync_request_current_stage(request)
        create_notification(
            db,
            user_id=target.id,
            request_id=request.id,
            category="forwarded",
            title="Request forwarded to you",
            message=f"{request.reference_number} ({assignment.stage_name}) has been reassigned to you by {actor.full_name}.",
            send_email_copy=True,
        )
        create_notification(
            db,
            user_id=request.student_id,
            request_id=request.id,
            category="forwarded",
            title="Request forwarded to an alternate reviewer",
            message=f"Your request {request.reference_number} is now being reviewed at {assignment.office_label}.",
        )
        record_audit(
            db,
            actor=actor,
            action="assignment.reassigned",
            entity_type="approval_assignment",
            entity_id=assignment.id,
            summary=f"Forwarded {request.reference_number} ({assignment.stage_name}) to {target.full_name}.",
        )
        db.commit()
        db.refresh(request)
        return request

    if decision == "approve":
        assignment.status = "approved"
        assignment.decided_at = now
        if used_delegation is not None:
            assignment.delegation_id = used_delegation.id
        default_msg = (
            f"Approved by {actor.full_name} ({verified_actor_role}) under authorized delegation."
            if is_delegated_action
            else f"Approved by {actor.full_name} ({verified_actor_role})."
        )
        assignment.student_visible_message = (student_visible_remarks or "").strip() or default_msg
        db.add(
            ApprovalDecision(
                assignment_id=assignment.id,
                request_id=request.id,
                workflow_stage_id=assignment.workflow_stage_id,
                assigned_user_id=original_assigned_user_id,
                required_role_type=assignment.approver_role_type,
                decided_by_user_id=actor.id,
                decided_by_role=verified_actor_role,
                delegation_id=active_delegation_id,
                is_delegated=is_delegated_action,
                decision="approved",
                student_visible_remarks=assignment.student_visible_message,
                internal_notes=internal_notes,
            )
        )
        # Resolve open escalations on this stage
        for esc in request.escalations:
            if esc.assignment_id == assignment.id and esc.status in ("open", "acknowledged"):
                esc.status = "resolved"
                esc.resolution_notes = f"Approved by {actor.full_name}."
                esc.resolved_at = now

        # Check if parallel siblings are still pending
        siblings_pending = [
            a for a in request.approval_assignments
            if assignment.parallel_group
            and a.parallel_group == assignment.parallel_group
            and a.id != assignment.id
            and a.status in ("pending", "in_review", "escalated")
        ]

        if not siblings_pending:
            upcoming = [
                a for a in request.approval_assignments
                if a.status == "upcoming"
            ]
            upcoming.sort(key=lambda x: x.stage_order)
            if upcoming:
                next_stage = upcoming[0]
                to_activate = (
                    [a for a in upcoming if a.parallel_group == next_stage.parallel_group]
                    if next_stage.parallel_group
                    else [next_stage]
                )
                any_escalated = False
                for item in to_activate:
                    _, esc = activate_assignment_with_delegation(db, item, request, actor=actor)
                    if esc:
                        any_escalated = True
                request.current_stage_order = next_stage.stage_order
                request.current_office_label = next_stage.office_label
                request.is_escalated = any_escalated
                request.status = "escalated" if any_escalated else "awaiting_approval"

                create_notification(
                    db,
                    user_id=request.student_id,
                    request_id=request.id,
                    category="approved",
                    title=f"Your request moved to {next_stage.office_label}",
                    message=f"{assignment.office_label} has approved {request.reference_number}. It is now with {next_stage.office_label}.",
                    send_email_copy=True,
                )
            else:
                # All required stages completed!
                request.is_escalated = False
                request.current_stage_order = None
                request.current_office_label = "Administrative Office (Issuance)"
                request.status = "approved"
                create_notification(
                    db,
                    user_id=request.student_id,
                    request_id=request.id,
                    category="approved",
                    title="All approvals complete!",
                    message=f"Great news — {request.reference_number} has received all required approvals and is ready for document issuance.",
                    send_email_copy=True,
                )
        record_audit(
            db,
            actor=actor,
            action="assignment.approved",
            entity_type="approval_assignment",
            entity_id=assignment.id,
            summary=f"Approved {request.reference_number} at stage {assignment.stage_name}.",
        )

    elif decision == "request_changes":
        validate_transition(request.status, "awaiting_student_action")
        assignment.status = "changes_requested"
        assignment.decided_at = now
        if used_delegation is not None:
            assignment.delegation_id = used_delegation.id
        assignment.student_visible_message = student_visible_remarks
        request.status = "awaiting_student_action"
        request.correction_notes = student_visible_remarks
        request.correction_requested_fields = requested_fields or []
        request.correction_requested_docs = requested_docs or []
        db.add(
            ApprovalDecision(
                assignment_id=assignment.id,
                request_id=request.id,
                workflow_stage_id=assignment.workflow_stage_id,
                assigned_user_id=original_assigned_user_id,
                required_role_type=assignment.approver_role_type,
                decided_by_user_id=actor.id,
                decided_by_role=verified_actor_role,
                delegation_id=active_delegation_id,
                is_delegated=is_delegated_action,
                decision="changes_requested",
                student_visible_remarks=student_visible_remarks,
                internal_notes=internal_notes,
            )
        )
        create_notification(
            db,
            user_id=request.student_id,
            request_id=request.id,
            category="correction_requested",
            title="Additional information requested",
            message=f"{assignment.office_label} asked for updates on {request.reference_number}: {student_visible_remarks}",
            send_email_copy=True,
        )
        record_audit(
            db,
            actor=actor,
            action="assignment.changes_requested",
            entity_type="approval_assignment",
            entity_id=assignment.id,
            summary=f"Requested corrections on {request.reference_number} at {assignment.stage_name}.",
            metadata={"fields": requested_fields or [], "docs": requested_docs or []},
        )

    elif decision == "reject":
        validate_transition(request.status, "rejected")
        assignment.status = "rejected"
        assignment.decided_at = now
        if used_delegation is not None:
            assignment.delegation_id = used_delegation.id
        assignment.student_visible_message = student_visible_remarks
        request.status = "rejected"
        request.rejection_reason = student_visible_remarks
        request.completed_at = now
        db.add(
            ApprovalDecision(
                assignment_id=assignment.id,
                request_id=request.id,
                workflow_stage_id=assignment.workflow_stage_id,
                assigned_user_id=original_assigned_user_id,
                required_role_type=assignment.approver_role_type,
                decided_by_user_id=actor.id,
                decided_by_role=verified_actor_role,
                delegation_id=active_delegation_id,
                is_delegated=is_delegated_action,
                decision="rejected",
                student_visible_remarks=student_visible_remarks,
                internal_notes=internal_notes,
            )
        )
        create_notification(
            db,
            user_id=request.student_id,
            request_id=request.id,
            category="rejected",
            title="Application could not be approved",
            message=f"{request.reference_number} was rejected at {assignment.office_label}. Reason: {student_visible_remarks}",
            send_email_copy=True,
        )
        record_audit(
            db,
            actor=actor,
            action="assignment.rejected",
            entity_type="approval_assignment",
            entity_id=assignment.id,
            summary=f"Rejected {request.reference_number} at {assignment.stage_name}.",
        )
    else:
        raise HTTPException(status_code=400, detail="Unsupported decision action.")

    db.commit()
    db.refresh(request)
    return request


def resubmit_after_correction(
    db: Session,
    *,
    request: DocumentRequest,
    student: User,
    changed_field_keys: list[str],
    change_note: Optional[str] = None,
) -> DocumentRequest:
    validate_transition(request.status, "resubmitted")
    now = utcnow()
    request.revision_number += 1
    request.version += 1

    snapshot_request(
        db,
        request,
        student,
        change_note or "Resubmitted with requested corrections",
    )

    # Check if edited fields require invalidating prior approvals
    doc_type = db.get(DocumentType, request.document_type_id)
    critical_fields = {
        f.field_key
        for f in (doc_type.form_fields if doc_type else [])
        if f.affects_approval
    }
    touched_critical = bool(set(changed_field_keys) & critical_fields)

    assignments = sorted(request.approval_assignments, key=lambda x: x.stage_order)
    target_assignment = next((a for a in assignments if a.status == "changes_requested"), None)

    if touched_critical and any(a.status == "approved" and a.invalidate_on_edit for a in assignments):
        # Reset approvals marked invalidate_on_edit so prior approvers confirm the updated details
        first_to_reset = None
        for a in assignments:
            if a.status in ("approved", "changes_requested") and a.invalidate_on_edit:
                if a.status == "approved":
                    db.add(
                        ApprovalDecision(
                            assignment_id=a.id,
                            request_id=request.id,
                            decided_by_user_id=student.id,
                            decision="invalidated",
                            student_visible_remarks="Re-opened for confirmation because key application details were updated.",
                        )
                    )
                a.status = "upcoming"
                a.decided_at = None
                if first_to_reset is None:
                    first_to_reset = a
        target_assignment = first_to_reset or target_assignment

    request.correction_notes = None
    request.correction_requested_fields = []
    request.correction_requested_docs = []

    if target_assignment:
        activate_assignment_with_delegation(db, target_assignment, request, actor=student)
        request.current_stage_order = target_assignment.stage_order
        request.current_office_label = target_assignment.office_label
        request.status = "resubmitted"
        if target_assignment.assigned_user_id:
            create_notification(
                db,
                user_id=target_assignment.assigned_user_id,
                request_id=request.id,
                category="submitted",
                title="Updated application resubmitted",
                message=f"{request.reference_number} has been updated by the student and is ready for re-review.",
                send_email_copy=True,
            )
    else:
        request.status = "under_review"

    create_notification(
        db,
        user_id=student.id,
        request_id=request.id,
        category="submitted",
        title="Corrections submitted",
        message=f"Thank you — your updated details for {request.reference_number} have been sent back to {request.current_office_label}.",
    )
    record_audit(
        db,
        actor=student,
        action="request.resubmitted",
        entity_type="document_request",
        entity_id=request.id,
        summary=f"Resubmitted {request.reference_number} (revision {request.revision_number}).",
        metadata={"changed_fields": changed_field_keys, "invalidated_prior": touched_critical},
    )
    db.commit()
    db.refresh(request)
    return request


def run_escalation_sweep(db: Session, actor: Optional[User] = None) -> dict[str, int]:
    """Scan active assignments for approaching deadlines and overdue escalations without duplicates."""
    now = utcnow()
    reminder_window = now + timedelta(hours=24)

    pending_assignments = (
        db.execute(
            select(ApprovalAssignment)
            .options(joinedload(ApprovalAssignment.request))
            .where(ApprovalAssignment.status.in_(["pending", "in_review"]))
        )
        .unique()
        .scalars()
        .all()
    )

    reminders_sent = 0
    escalations_created = 0

    for a in pending_assignments:
        req = a.request
        if not req or not a.due_at:
            continue
        due = a.due_at if a.due_at.tzinfo else a.due_at.replace(tzinfo=timezone.utc)

        if due < now and a.escalated_at is None:
            # Overdue -> escalate
            dept_auth = _find_department_authority(db, req.department_id)
            a.status = "escalated"
            a.escalated_at = now
            a.student_visible_message = (
                "Your request is taking a little longer than expected. The concerned office has been notified."
            )
            req.is_escalated = True
            req.status = "escalated"
            db.add(
                EscalationRecord(
                    request_id=req.id,
                    assignment_id=a.id,
                    trigger_type="overdue_sla",
                    reason=f"Stage '{a.stage_name}' exceeded its {a.sla_working_days}-working-day SLA deadline.",
                    assigned_to_user_id=dept_auth.id if dept_auth else None,
                )
            )
            if dept_auth:
                create_notification(
                    db,
                    user_id=dept_auth.id,
                    request_id=req.id,
                    category="escalated",
                    title="Overdue request escalated",
                    message=f"{req.reference_number} is overdue at {a.office_label}. Please review or reassign.",
                    dedupe_key=f"sla-esc-dept-{a.id}",
                    send_email_copy=True,
                )
            create_notification(
                db,
                user_id=req.student_id,
                request_id=req.id,
                category="delayed",
                title="Update on your request timeline",
                message=f"Your request {req.reference_number} is taking a little longer than expected at {a.office_label}. The concerned department authority has been notified.",
                dedupe_key=f"sla-esc-student-{a.id}",
            )
            record_audit(
                db,
                actor=actor,
                action="assignment.sla_escalated",
                entity_type="approval_assignment",
                entity_id=a.id,
                summary=f"Auto-escalated overdue stage {a.stage_name} on {req.reference_number}.",
            )
            escalations_created += 1

        elif now <= due <= reminder_window and a.reminder_sent_at is None and a.assigned_user_id:
            a.reminder_sent_at = now
            create_notification(
                db,
                user_id=a.assigned_user_id,
                request_id=req.id,
                category="reminder",
                title="Review deadline approaching",
                message=f"Friendly reminder: {req.reference_number} ({a.stage_name}) is due soon.",
                dedupe_key=f"sla-rem-{a.id}",
                send_email_copy=True,
            )
            reminders_sent += 1

    db.commit()
    return {"reminders_sent": reminders_sent, "escalations_created": escalations_created}
