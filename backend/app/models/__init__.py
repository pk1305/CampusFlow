from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utcnow


def new_id() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


# ---------------------------------------------------------------------------
# Roles, Users, Departments & Profiles
# ---------------------------------------------------------------------------

class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="user_roles")
    role: Mapped["Role"] = relationship()


class Department(Base, TimestampMixin):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    office_location: Mapped[Optional[str]] = mapped_column(String(150))
    contact_email: Mapped[Optional[str]] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hod_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    students: Mapped[list["StudentProfile"]] = relationship(back_populates="department")
    faculty_members: Mapped[list["FacultyProfile"]] = relationship(back_populates="department")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verification_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    email_verification_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    password_reset_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    password_reset_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"email_enabled": True, "in_app_enabled": True, "deadline_reminders": True},
        nullable=False,
    )

    user_roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    student_profile: Mapped[Optional["StudentProfile"]] = relationship(
        back_populates="user",
        foreign_keys="StudentProfile.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    faculty_profile: Mapped[Optional["FacultyProfile"]] = relationship(
        back_populates="user",
        foreign_keys="FacultyProfile.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def role_codes(self) -> list[str]:
        return [ur.role.code for ur in self.user_roles if ur.role]

    @property
    def primary_role(self) -> str:
        codes = self.role_codes
        for priority in ("admin", "department_authority", "faculty", "student"):
            if priority in codes:
                return priority
        return codes[0] if codes else "student"


class StudentProfile(Base, TimestampMixin):
    __tablename__ = "student_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    registration_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    degree_programme: Mapped[str] = mapped_column(String(120), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    semester: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    section: Mapped[Optional[str]] = mapped_column(String(20))
    batch: Mapped[Optional[str]] = mapped_column(String(20))
    academic_advisor_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    hostel_name: Mapped[Optional[str]] = mapped_column(String(100))

    user: Mapped["User"] = relationship(back_populates="student_profile", foreign_keys=[user_id])
    department: Mapped["Department"] = relationship(back_populates="students")
    academic_advisor: Mapped[Optional["User"]] = relationship(foreign_keys=[academic_advisor_id])


class FacultyProfile(Base, TimestampMixin):
    __tablename__ = "faculty_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    designation: Mapped[str] = mapped_column(String(120), nullable=False)
    office_room: Mapped[Optional[str]] = mapped_column(String(80))
    responsibilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # e.g. ["academic_advisor", "internship_coordinator", "department_coordinator", "hod", "subject_faculty", "examination_office", "admin_office", "hostel_warden", "department_office"]

    user: Mapped["User"] = relationship(back_populates="faculty_profile", foreign_keys=[user_id])
    department: Mapped["Department"] = relationship(back_populates="faculty_members")


# ---------------------------------------------------------------------------
# Document Catalogue & Dynamic Workflow Engine
# ---------------------------------------------------------------------------

class DocumentType(Base, TimestampMixin):
    __tablename__ = "document_types"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    short_description: Mapped[str] = mapped_column(String(280), nullable=False)
    detailed_description: Mapped[Optional[str]] = mapped_column(Text)
    icon_name: Mapped[str] = mapped_column(String(50), default="FileText", nullable=False)
    estimated_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    eligibility_notes: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_popular: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_student_escalation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    escalation_after_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    requires_issuance: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)

    form_fields: Mapped[list["FormFieldDefinition"]] = relationship(
        back_populates="document_type",
        cascade="all, delete-orphan",
        order_by="FormFieldDefinition.display_order",
    )
    supporting_requirements: Mapped[list["SupportingDocRequirement"]] = relationship(
        back_populates="document_type",
        cascade="all, delete-orphan",
        order_by="SupportingDocRequirement.display_order",
    )
    workflows: Mapped[list["ApprovalWorkflow"]] = relationship(
        back_populates="document_type", cascade="all, delete-orphan"
    )
    templates: Mapped[list["DocumentTemplate"]] = relationship(
        back_populates="document_type", cascade="all, delete-orphan"
    )


class FormFieldDefinition(Base):
    __tablename__ = "form_field_definitions"
    __table_args__ = (UniqueConstraint("document_type_id", "field_key", name="uq_doctype_fieldkey"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_type_id: Mapped[str] = mapped_column(
        ForeignKey("document_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_key: Mapped[str] = mapped_column(String(60), nullable=False)
    label: Mapped[str] = mapped_column(String(150), nullable=False)
    field_type: Mapped[str] = mapped_column(String(30), nullable=False)  # text, textarea, date, daterange, number, select, checkbox
    placeholder: Mapped[Optional[str]] = mapped_column(String(200))
    help_text: Mapped[Optional[str]] = mapped_column(String(250))
    options: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_rules: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    affects_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    document_type: Mapped["DocumentType"] = relationship(back_populates="form_fields")


class SupportingDocRequirement(Base):
    __tablename__ = "supporting_doc_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_type_id: Mapped[str] = mapped_column(
        ForeignKey("document_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_key: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(250))
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allowed_extensions: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["pdf", "jpg", "jpeg", "png"], nullable=False
    )
    max_size_mb: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    document_type: Mapped["DocumentType"] = relationship(back_populates="supporting_requirements")


class ApprovalWorkflow(Base, TimestampMixin):
    __tablename__ = "approval_workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_type_id: Mapped[str] = mapped_column(
        ForeignKey("document_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    document_type: Mapped["DocumentType"] = relationship(back_populates="workflows")
    versions: Mapped[list["WorkflowVersion"]] = relationship(
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="WorkflowVersion.version_number.desc()",
    )


class WorkflowVersion(Base, TimestampMixin):
    __tablename__ = "workflow_versions"
    __table_args__ = (UniqueConstraint("workflow_id", "version_number", name="uq_workflow_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("approval_workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    change_summary: Mapped[Optional[str]] = mapped_column(String(280))
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    workflow: Mapped["ApprovalWorkflow"] = relationship(back_populates="versions")
    stages: Mapped[list["WorkflowStage"]] = relationship(
        back_populates="workflow_version",
        cascade="all, delete-orphan",
        order_by="WorkflowStage.stage_order",
    )


class WorkflowStage(Base):
    __tablename__ = "workflow_stages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workflow_version_id: Mapped[str] = mapped_column(
        ForeignKey("workflow_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_key: Mapped[str] = mapped_column(String(60), nullable=False)
    stage_name: Mapped[str] = mapped_column(String(150), nullable=False)
    office_label: Mapped[str] = mapped_column(String(150), nullable=False)
    approver_role_type: Mapped[str] = mapped_column(String(60), nullable=False)
    # academic_advisor, subject_faculty, internship_coordinator, department_coordinator, hod, department_office, examination_office, hostel_warden, admin_office, specific_user
    specific_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    parallel_group: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sla_working_days: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    condition_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    # e.g. {"field": "duration_days", "op": "gte", "value": 3}
    invalidate_on_edit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_delegation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    instructions: Mapped[Optional[str]] = mapped_column(Text)

    workflow_version: Mapped["WorkflowVersion"] = relationship(back_populates="stages")


# ---------------------------------------------------------------------------
# Requests, Revisions, Uploads, Assignments, Decisions
# ---------------------------------------------------------------------------

class DocumentRequest(Base, TimestampMixin):
    __tablename__ = "document_requests"
    __table_args__ = (
        Index("ix_docreq_student_status", "student_id", "status"),
        Index("ix_docreq_dept_status", "department_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    reference_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    document_type_id: Mapped[str] = mapped_column(
        ForeignKey("document_types.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    workflow_version_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("workflow_versions.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)  # normal, urgent
    purpose_summary: Mapped[str] = mapped_column(String(280), default="", nullable=False)
    needed_by_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estimated_completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    current_stage_order: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_office_label: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    correction_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correction_requested_fields: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    correction_requested_docs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    withdrawal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    revision_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # Optimistic concurrency lock
    is_escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    student: Mapped["User"] = relationship(foreign_keys=[student_id])
    department: Mapped["Department"] = relationship()
    document_type: Mapped["DocumentType"] = relationship()
    workflow_version: Mapped[Optional["WorkflowVersion"]] = relationship()
    field_values: Mapped[list["ApplicationFieldValue"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )
    revisions: Mapped[list["ApplicationRevision"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="ApplicationRevision.revision_number.desc()",
    )
    uploaded_documents: Mapped[list["UploadedDocument"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )
    approval_assignments: Mapped[list["ApprovalAssignment"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="ApprovalAssignment.stage_order",
    )
    escalations: Mapped[list["EscalationRecord"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )
    issued_document: Mapped[Optional["IssuedDocument"]] = relationship(
        back_populates="request", uselist=False, cascade="all, delete-orphan"
    )


class ApplicationFieldValue(Base):
    __tablename__ = "application_field_values"
    __table_args__ = (UniqueConstraint("request_id", "field_key", name="uq_req_fieldkey"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_key: Mapped[str] = mapped_column(String(60), nullable=False)
    value_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    request: Mapped["DocumentRequest"] = relationship(back_populates="field_values")


class ApplicationRevision(Base):
    __tablename__ = "application_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_note: Mapped[Optional[str]] = mapped_column(Text)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    request: Mapped["DocumentRequest"] = relationship(back_populates="revisions")


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_key: Mapped[str] = mapped_column(String(60), default="supporting", nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(20), default="local", nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_by_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    request: Mapped["DocumentRequest"] = relationship(back_populates="uploaded_documents")


class ApprovalAssignment(Base, TimestampMixin):
    __tablename__ = "approval_assignments"
    __table_args__ = (
        Index("ix_assignment_assignee_status", "assigned_user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_stage_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("workflow_stages.id", ondelete="SET NULL"), nullable=True
    )
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_key: Mapped[str] = mapped_column(String(60), nullable=False)
    stage_name: Mapped[str] = mapped_column(String(150), nullable=False)
    office_label: Mapped[str] = mapped_column(String(150), nullable=False)
    approver_role_type: Mapped[str] = mapped_column(String(60), nullable=False)
    parallel_group: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    assigned_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    delegated_from_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    delegation_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("delegation_records.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default="upcoming", nullable=False, index=True)
    # upcoming, pending, in_review, approved, changes_requested, rejected, skipped, escalated, invalidated
    sla_working_days: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    student_visible_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reminder_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    invalidate_on_edit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    request: Mapped["DocumentRequest"] = relationship(back_populates="approval_assignments")
    assigned_user: Mapped[Optional["User"]] = relationship(foreign_keys=[assigned_user_id])
    delegated_from_user: Mapped[Optional["User"]] = relationship(foreign_keys=[delegated_from_user_id])
    decisions: Mapped[list["ApprovalDecision"]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
        order_by="ApprovalDecision.created_at.desc()",
    )


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    assignment_id: Mapped[str] = mapped_column(
        ForeignKey("approval_assignments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_stage_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    assigned_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    required_role_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    decided_by_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decided_by_role: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    delegation_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("delegation_records.id", ondelete="SET NULL"), nullable=True
    )
    is_delegated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    # approved, rejected, changes_requested, forwarded, reassigned, escalated, invalidated
    student_visible_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # NEVER exposed to students
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assignment: Mapped["ApprovalAssignment"] = relationship(back_populates="decisions")
    decided_by: Mapped["User"] = relationship(foreign_keys=[decided_by_user_id])
    assigned_user: Mapped[Optional["User"]] = relationship(foreign_keys=[assigned_user_id])


# ---------------------------------------------------------------------------
# Delegation, Escalation, Notifications
# ---------------------------------------------------------------------------

class DelegationRecord(Base, TimestampMixin):
    __tablename__ = "delegation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    unavailable_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alternate_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(250), nullable=False)
    applicable_document_type_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)  # empty = all
    delegation_permissions: Mapped[str] = mapped_column(String(100), default="approve_and_review", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    unavailable_user: Mapped["User"] = relationship(foreign_keys=[unavailable_user_id])
    alternate_user: Mapped[Optional["User"]] = relationship(foreign_keys=[alternate_user_id])


class EscalationRecord(Base, TimestampMixin):
    __tablename__ = "escalation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("approval_assignments.id", ondelete="SET NULL"), nullable=True
    )
    trigger_type: Mapped[str] = mapped_column(String(40), nullable=False)  # overdue_sla, no_alternate, student_request, manual
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)  # open, acknowledged, resolved
    raised_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_to_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped["DocumentRequest"] = relationship(back_populates="escalations")
    raised_by: Mapped[Optional["User"]] = relationship(foreign_keys=[raised_by_user_id])
    assigned_to: Mapped[Optional["User"]] = relationship(foreign_keys=[assigned_to_user_id])


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notification_user_read", "user_id", "is_read"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    # submitted, approved, forwarded, correction_requested, rejected, reminder, delayed, escalated, document_ready, delegation
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(140), nullable=True, unique=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_status: Mapped[str] = mapped_column(String(30), default="not_requested", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Templates, Issued Documents, Holidays, Audit Logs
# ---------------------------------------------------------------------------

class DocumentTemplate(Base, TimestampMixin):
    __tablename__ = "document_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_type_id: Mapped[str] = mapped_column(
        ForeignKey("document_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    title_heading: Mapped[str] = mapped_column(String(180), nullable=False)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    signatory_title: Mapped[str] = mapped_column(String(150), default="Authorized Administrative Office", nullable=False)
    issuance_notice: Mapped[str] = mapped_column(
        String(300),
        default="System-generated official record issued via CampusFlow. Verify authenticity using the QR code or verification ID. Physical seal applies only when countersigned in person.",
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    document_type: Mapped["DocumentType"] = relationship(back_populates="templates")


class IssuedDocument(Base):
    __tablename__ = "issued_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("document_requests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    template_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("document_templates.id", ondelete="SET NULL"), nullable=True
    )
    document_reference_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    verification_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(20), default="local", nullable=False)
    signature_status: Mapped[str] = mapped_column(String(40), default="system_generated", nullable=False)
    # system_generated, institutionally_signed
    signatory_name: Mapped[str] = mapped_column(String(150), nullable=False)
    signatory_title: Mapped[str] = mapped_column(String(150), nullable=False)
    issued_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    download_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    request: Mapped["DocumentRequest"] = relationship(back_populates="issued_document")
    issued_by: Mapped["User"] = relationship(foreign_keys=[issued_by_user_id])


class InstitutionalHoliday(Base, TimestampMixin):
    __tablename__ = "institutional_holidays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    holiday_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    holiday_type: Mapped[str] = mapped_column(String(40), default="public", nullable=False)  # public, institutional, exam_break
    notes: Mapped[Optional[str]] = mapped_column(String(250))


class InstitutionSettings(Base, TimestampMixin):
    __tablename__ = "institution_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    institution_name: Mapped[str] = mapped_column(String(180), default="Alderwood University", nullable=False)
    support_email: Mapped[str] = mapped_column(String(180), default="studentservices@alderwood.edu", nullable=False)
    support_phone: Mapped[str] = mapped_column(String(40), default="+1 (555) 014-8200", nullable=False)
    office_hours: Mapped[str] = mapped_column(String(120), default="Mon–Fri, 9:00 AM – 5:00 PM", nullable=False)
    working_days: Mapped[list[int]] = mapped_column(JSON, default=lambda: [0, 1, 2, 3, 4], nullable=False)  # 0=Mon..6=Sun
    data_retention_days: Mapped[int] = mapped_column(Integer, default=1825, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
