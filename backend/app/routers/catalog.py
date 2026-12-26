from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models import (
    ApprovalWorkflow,
    Department,
    DocumentType,
    FormFieldDefinition,
    SupportingDocRequirement,
    User,
    WorkflowStage,
    WorkflowVersion,
)
from app.schemas import (
    DepartmentBrief,
    DocumentTypeCreateIn,
    DocumentTypeOut,
    FormFieldOut,
    SupportingDocReqOut,
    WorkflowOut,
    WorkflowStageOut,
    WorkflowVersionCreateIn,
    WorkflowVersionOut,
)
from app.services.audit_service import record_audit

router = APIRouter(tags=["Catalogue & Workflows"])


def _serialize_doc_type(dt: DocumentType, db: Session) -> DocumentTypeOut:
    wf_preview: list[WorkflowStageOut] = []
    wf = db.execute(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.document_type_id == dt.id, ApprovalWorkflow.is_active.is_(True))
        .order_by(ApprovalWorkflow.updated_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if wf:
        ver = db.execute(
            select(WorkflowVersion)
            .options(joinedload(WorkflowVersion.stages))
            .where(WorkflowVersion.workflow_id == wf.id, WorkflowVersion.is_published.is_(True))
            .order_by(WorkflowVersion.version_number.desc())
            .limit(1)
        ).unique().scalar_one_or_none()
        if ver:
            stages = sorted(ver.stages, key=lambda s: s.stage_order)
            wf_preview = [WorkflowStageOut.model_validate(s) for s in stages]

    return DocumentTypeOut(
        id=dt.id,
        code=dt.code,
        name=dt.name,
        category=dt.category,
        short_description=dt.short_description,
        detailed_description=dt.detailed_description,
        icon_name=dt.icon_name,
        estimated_days=dt.estimated_days,
        eligibility_notes=dt.eligibility_notes,
        is_active=dt.is_active,
        is_popular=dt.is_popular,
        allow_student_escalation=dt.allow_student_escalation,
        escalation_after_days=dt.escalation_after_days,
        requires_issuance=dt.requires_issuance,
        display_order=dt.display_order,
        form_fields=[FormFieldOut.model_validate(f) for f in sorted(dt.form_fields, key=lambda x: x.display_order)],
        supporting_requirements=[
            SupportingDocReqOut.model_validate(r) for r in sorted(dt.supporting_requirements, key=lambda x: x.display_order)
        ],
        workflow_preview=wf_preview,
    )


@router.get("/departments", response_model=list[DepartmentBrief])
def list_departments(db: Session = Depends(get_db)):
    depts = db.execute(
        select(Department).where(Department.is_active.is_(True)).order_by(Department.name)
    ).scalars().all()
    return [DepartmentBrief.model_validate(d) for d in depts]


@router.get("/document-types", response_model=list[DocumentTypeOut])
def list_document_types(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    popular_only: bool = Query(default=False),
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    stmt = (
        select(DocumentType)
        .options(
            joinedload(DocumentType.form_fields),
            joinedload(DocumentType.supporting_requirements),
        )
        .order_by(DocumentType.display_order, DocumentType.name)
    )
    if not include_inactive:
        stmt = stmt.where(DocumentType.is_active.is_(True))
    if category:
        stmt = stmt.where(DocumentType.category == category)
    if popular_only:
        stmt = stmt.where(DocumentType.is_popular.is_(True))

    rows = db.execute(stmt).unique().scalars().all()
    if search:
        q = search.strip().lower()
        rows = [
            r for r in rows
            if q in r.name.lower() or q in r.short_description.lower() or q in r.category.lower()
        ]
    return [_serialize_doc_type(dt, db) for dt in rows]


@router.get("/document-types/{doc_type_id}", response_model=DocumentTypeOut)
def get_document_type(doc_type_id: str, db: Session = Depends(get_db)):
    dt = db.execute(
        select(DocumentType)
        .options(
            joinedload(DocumentType.form_fields),
            joinedload(DocumentType.supporting_requirements),
        )
        .where(DocumentType.id == doc_type_id)
    ).unique().scalar_one_or_none()
    if not dt:
        raise HTTPException(status_code=404, detail="Document service not found.")
    return _serialize_doc_type(dt, db)


@router.post("/document-types", response_model=DocumentTypeOut, status_code=status.HTTP_201_CREATED)
def create_document_type(
    payload: DocumentTypeCreateIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    code_norm = payload.code.strip().lower().replace(" ", "_")
    if db.execute(select(DocumentType.id).where(DocumentType.code == code_norm)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A document service with this code already exists.")

    dt = DocumentType(
        code=code_norm,
        name=payload.name.strip(),
        category=payload.category.strip(),
        short_description=payload.short_description.strip(),
        detailed_description=payload.detailed_description,
        icon_name=payload.icon_name,
        estimated_days=payload.estimated_days,
        eligibility_notes=payload.eligibility_notes,
        is_active=payload.is_active,
        is_popular=payload.is_popular,
        allow_student_escalation=payload.allow_student_escalation,
        escalation_after_days=payload.escalation_after_days,
        requires_issuance=payload.requires_issuance,
    )
    db.add(dt)
    db.flush()

    for idx, f in enumerate(payload.form_fields, start=1):
        db.add(
            FormFieldDefinition(
                document_type_id=dt.id,
                field_key=f.field_key.strip(),
                label=f.label.strip(),
                field_type=f.field_type,
                placeholder=f.placeholder,
                help_text=f.help_text,
                options=f.options,
                is_required=f.is_required,
                display_order=f.display_order or idx,
                affects_approval=f.affects_approval,
            )
        )

    for idx, req in enumerate(payload.supporting_requirements, start=1):
        db.add(
            SupportingDocRequirement(
                document_type_id=dt.id,
                doc_key=req.doc_key.strip(),
                name=req.name.strip(),
                description=req.description,
                is_required=req.is_required,
                allowed_extensions=req.allowed_extensions,
                max_size_mb=req.max_size_mb,
                display_order=req.display_order or idx,
            )
        )

    # Create initial workflow automatically
    stages_in = payload.workflow_stages or []
    wf = ApprovalWorkflow(
        document_type_id=dt.id,
        name=f"{dt.name} Workflow",
        description=f"Approval routing for {dt.name}.",
        is_active=True,
        active_version_number=1,
    )
    db.add(wf)
    db.flush()
    ver = WorkflowVersion(
        workflow_id=wf.id,
        version_number=1,
        is_published=True,
        change_summary="Initial workflow version",
        created_by_user_id=admin.id,
    )
    db.add(ver)
    db.flush()
    if stages_in:
        for s in stages_in:
            db.add(
                WorkflowStage(
                    workflow_version_id=ver.id,
                    stage_order=s.stage_order,
                    stage_key=s.stage_key,
                    stage_name=s.stage_name,
                    office_label=s.office_label,
                    approver_role_type=s.approver_role_type,
                    specific_user_id=s.specific_user_id,
                    parallel_group=s.parallel_group,
                    is_optional=s.is_optional,
                    sla_working_days=s.sla_working_days,
                    condition_json=s.condition_json,
                    invalidate_on_edit=s.invalidate_on_edit,
                    allow_delegation=s.allow_delegation,
                    instructions=s.instructions,
                )
            )
    else:
        default_stages = [
            (1, "advisor", "Academic Advisor Review", "Academic Advisor", "academic_advisor", 2),
            (2, "dept", "Department Approval", "Department Office", "hod", 2),
            (3, "admin", "Administrative Processing", "Administrative Office", "admin_office", 2),
        ]
        for order, key, name, office, role_type, sla in default_stages:
            db.add(
                WorkflowStage(
                    workflow_version_id=ver.id,
                    stage_order=order,
                    stage_key=key,
                    stage_name=name,
                    office_label=office,
                    approver_role_type=role_type,
                    sla_working_days=sla,
                )
            )

    record_audit(
        db,
        actor=admin,
        action="document_type.created",
        entity_type="document_type",
        entity_id=dt.id,
        summary=f"Created new document service '{dt.name}'.",
    )
    db.commit()
    db.refresh(dt)
    return _serialize_doc_type(dt, db)


@router.patch("/document-types/{doc_type_id}/toggle-active", response_model=DocumentTypeOut)
def toggle_document_type(
    doc_type_id: str,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    dt = db.get(DocumentType, doc_type_id)
    if not dt:
        raise HTTPException(status_code=404, detail="Document service not found.")
    dt.is_active = not dt.is_active
    record_audit(
        db,
        actor=admin,
        action="document_type.toggled",
        entity_type="document_type",
        entity_id=dt.id,
        summary=f"Set '{dt.name}' active status to {dt.is_active}.",
    )
    db.commit()
    db.refresh(dt)
    return _serialize_doc_type(dt, db)


@router.get("/workflows", response_model=list[WorkflowOut])
def list_workflows(
    _: User = Depends(require_roles("admin", "department_authority")),
    db: Session = Depends(get_db),
):
    wfs = (
        db.execute(
            select(ApprovalWorkflow)
            .options(
                joinedload(ApprovalWorkflow.document_type),
                joinedload(ApprovalWorkflow.versions).joinedload(WorkflowVersion.stages),
            )
            .order_by(ApprovalWorkflow.name)
        )
        .unique()
        .scalars()
        .all()
    )
    out: list[WorkflowOut] = []
    for wf in wfs:
        versions = sorted(wf.versions, key=lambda v: v.version_number, reverse=True)
        active_ver = versions[0] if versions else None
        out.append(
            WorkflowOut(
                id=wf.id,
                document_type_id=wf.document_type_id,
                document_type_name=wf.document_type.name if wf.document_type else None,
                name=wf.name,
                description=wf.description,
                is_active=wf.is_active,
                active_version_number=wf.active_version_number,
                stages=(
                    [WorkflowStageOut.model_validate(s) for s in sorted(active_ver.stages, key=lambda x: x.stage_order)]
                    if active_ver
                    else []
                ),
                versions=[
                    WorkflowVersionOut(
                        id=v.id,
                        version_number=v.version_number,
                        is_published=v.is_published,
                        change_summary=v.change_summary,
                        created_at=v.created_at,
                        stages=[WorkflowStageOut.model_validate(s) for s in sorted(v.stages, key=lambda x: x.stage_order)],
                    )
                    for v in versions[:5]
                ],
            )
        )
    return out


@router.post("/workflows/{workflow_id}/versions", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
def publish_new_workflow_version(
    workflow_id: str,
    payload: WorkflowVersionCreateIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Create a new immutable published version of a workflow.

    Active requests retain the workflow version locked at submission.
    """
    wf = db.get(ApprovalWorkflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    next_num = wf.active_version_number + 1
    ver = WorkflowVersion(
        workflow_id=wf.id,
        version_number=next_num,
        is_published=True,
        change_summary=payload.change_summary,
        created_by_user_id=admin.id,
    )
    db.add(ver)
    db.flush()

    for idx, s in enumerate(sorted(payload.stages, key=lambda x: x.stage_order), start=1):
        db.add(
            WorkflowStage(
                workflow_version_id=ver.id,
                stage_order=idx,
                stage_key=s.stage_key.strip(),
                stage_name=s.stage_name.strip(),
                office_label=s.office_label.strip(),
                approver_role_type=s.approver_role_type,
                specific_user_id=s.specific_user_id,
                parallel_group=s.parallel_group,
                is_optional=s.is_optional,
                sla_working_days=s.sla_working_days,
                condition_json=s.condition_json,
                invalidate_on_edit=s.invalidate_on_edit,
                allow_delegation=s.allow_delegation,
                instructions=s.instructions,
            )
        )

    wf.active_version_number = next_num
    record_audit(
        db,
        actor=admin,
        action="workflow.version_published",
        entity_type="approval_workflow",
        entity_id=wf.id,
        summary=f"Published workflow version v{next_num} for '{wf.name}'. Active requests remain on their locked version.",
    )
    db.commit()

    # Re-fetch serialized
    return [w for w in list_workflows(admin, db) if w.id == wf.id][0]
