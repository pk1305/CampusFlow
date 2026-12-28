from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrmBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & User ---

class DepartmentBrief(OrmBase):
    id: str
    code: str
    name: str
    office_location: Optional[str] = None
    contact_email: Optional[str] = None
    is_active: bool = True
    hod_user_id: Optional[str] = None


class StudentProfileOut(OrmBase):
    id: str
    registration_number: str
    department_id: str
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    degree_programme: str
    year: int
    semester: int
    section: Optional[str] = None
    batch: Optional[str] = None
    academic_advisor_id: Optional[str] = None
    academic_advisor_name: Optional[str] = None
    hostel_name: Optional[str] = None


class FacultyProfileOut(OrmBase):
    id: str
    employee_id: str
    department_id: str
    department_name: Optional[str] = None
    designation: str
    office_room: Optional[str] = None
    responsibilities: list[str] = []


class UserOut(OrmBase):
    id: str
    email: str
    full_name: str
    is_active: bool
    is_email_verified: bool
    phone: Optional[str] = None
    roles: list[str] = []
    primary_role: str = "student"
    notification_preferences: dict[str, Any] = {}
    student_profile: Optional[StudentProfileOut] = None
    faculty_profile: Optional[FacultyProfileOut] = None
    last_login_at: Optional[datetime] = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class RegisterStudentIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    registration_number: str = Field(min_length=3, max_length=50)
    department_id: str
    degree_programme: str = Field(min_length=2, max_length=120)
    year: int = Field(ge=1, le=6)
    semester: int = Field(ge=1, le=12)
    section: Optional[str] = None
    phone: Optional[str] = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class ProfileUpdateIn(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)
    notification_preferences: Optional[dict[str, bool]] = None
    hostel_name: Optional[str] = Field(default=None, max_length=100)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailIn(BaseModel):
    token: str


# --- Document Types & Workflows ---

class FormFieldOut(OrmBase):
    id: str
    field_key: str
    label: str
    field_type: str
    placeholder: Optional[str] = None
    help_text: Optional[str] = None
    options: Optional[list[str]] = None
    is_required: bool
    validation_rules: Optional[dict[str, Any]] = None
    display_order: int
    affects_approval: bool


class FormFieldIn(BaseModel):
    field_key: str = Field(min_length=1, max_length=60)
    label: str = Field(min_length=1, max_length=150)
    field_type: str
    placeholder: Optional[str] = None
    help_text: Optional[str] = None
    options: Optional[list[str]] = None
    is_required: bool = False
    display_order: int = 1
    affects_approval: bool = True


class SupportingDocReqOut(OrmBase):
    id: str
    doc_key: str
    name: str
    description: Optional[str] = None
    is_required: bool
    allowed_extensions: list[str]
    max_size_mb: int
    display_order: int


class SupportingDocReqIn(BaseModel):
    doc_key: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=150)
    description: Optional[str] = None
    is_required: bool = True
    allowed_extensions: list[str] = ["pdf", "jpg", "jpeg", "png"]
    max_size_mb: int = 5
    display_order: int = 1


class WorkflowStageOut(OrmBase):
    id: str
    stage_order: int
    stage_key: str
    stage_name: str
    office_label: str
    approver_role_type: str
    specific_user_id: Optional[str] = None
    parallel_group: Optional[str] = None
    is_optional: bool
    sla_working_days: int
    condition_json: Optional[dict[str, Any]] = None
    invalidate_on_edit: bool
    allow_delegation: bool
    instructions: Optional[str] = None


class WorkflowStageIn(BaseModel):
    stage_order: int = Field(ge=1)
    stage_key: str = Field(min_length=1, max_length=60)
    stage_name: str = Field(min_length=1, max_length=150)
    office_label: str = Field(min_length=1, max_length=150)
    approver_role_type: str
    specific_user_id: Optional[str] = None
    parallel_group: Optional[str] = None
    is_optional: bool = False
    sla_working_days: int = Field(default=2, ge=1, le=30)
    condition_json: Optional[dict[str, Any]] = None
    invalidate_on_edit: bool = True
    allow_delegation: bool = True
    instructions: Optional[str] = None


class WorkflowVersionOut(OrmBase):
    id: str
    version_number: int
    is_published: bool
    change_summary: Optional[str] = None
    created_at: datetime
    stages: list[WorkflowStageOut] = []


class WorkflowOut(OrmBase):
    id: str
    document_type_id: str
    document_type_name: Optional[str] = None
    name: str
    description: Optional[str] = None
    is_active: bool
    active_version_number: int
    stages: list[WorkflowStageOut] = []
    versions: list[WorkflowVersionOut] = []


class WorkflowVersionCreateIn(BaseModel):
    change_summary: str = Field(default="Updated workflow stages", max_length=280)
    stages: list[WorkflowStageIn] = Field(min_length=1)


class DocumentTypeOut(OrmBase):
    id: str
    code: str
    name: str
    category: str
    short_description: str
    detailed_description: Optional[str] = None
    icon_name: str
    estimated_days: int
    eligibility_notes: Optional[str] = None
    is_active: bool
    is_popular: bool
    allow_student_escalation: bool
    escalation_after_days: int
    requires_issuance: bool
    display_order: int
    form_fields: list[FormFieldOut] = []
    supporting_requirements: list[SupportingDocReqOut] = []
    workflow_preview: list[WorkflowStageOut] = []


class DocumentTypeCreateIn(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=2, max_length=80)
    short_description: str = Field(min_length=5, max_length=280)
    detailed_description: Optional[str] = None
    icon_name: str = "FileText"
    estimated_days: int = Field(default=5, ge=1, le=60)
    eligibility_notes: Optional[str] = None
    is_active: bool = True
    is_popular: bool = False
    allow_student_escalation: bool = True
    escalation_after_days: int = Field(default=5, ge=1, le=60)
    requires_issuance: bool = True
    form_fields: list[FormFieldIn] = []
    supporting_requirements: list[SupportingDocReqIn] = []
    workflow_stages: list[WorkflowStageIn] = []


# --- Requests ---

class UploadedDocOut(OrmBase):
    id: str
    doc_key: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    is_active: bool
    created_at: datetime


class ApprovalDecisionOut(OrmBase):
    id: str
    decision: str
    workflow_stage_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    assigned_user_name: Optional[str] = None
    required_role_type: Optional[str] = None
    decided_by_user_id: Optional[str] = None
    decided_by_name: Optional[str] = None
    decided_by_role: Optional[str] = None
    delegation_id: Optional[str] = None
    is_delegated: bool = False
    is_mismatched: bool = False
    student_visible_remarks: Optional[str] = None
    internal_notes: Optional[str] = None  # Omitted for students
    created_at: datetime


class ApprovalAssignmentOut(OrmBase):
    id: str
    stage_order: int
    stage_key: str
    stage_name: str
    office_label: str
    approver_role_type: str
    required_role_label: Optional[str] = None
    parallel_group: Optional[str] = None
    assigned_user_id: Optional[str] = None
    assigned_user_name: Optional[str] = None
    delegated_from_name: Optional[str] = None
    delegation_id: Optional[str] = None
    status: str
    sla_working_days: int
    due_at: Optional[datetime] = None
    activated_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None
    student_visible_message: Optional[str] = None
    can_act: bool = False
    can_reassign: bool = False
    decisions: list[ApprovalDecisionOut] = []


class IssuedDocumentOut(OrmBase):
    id: str
    request_id: str
    document_reference_number: str
    verification_code: str
    signature_status: str
    signatory_name: str
    signatory_title: str
    issued_at: datetime
    download_count: int
    document_type_name: Optional[str] = None
    student_name: Optional[str] = None


class EscalationOut(OrmBase):
    id: str
    request_id: str
    request_reference: Optional[str] = None
    document_type_name: Optional[str] = None
    assignment_id: Optional[str] = None
    trigger_type: str
    reason: str
    status: str
    assigned_to_user_id: Optional[str] = None
    assigned_to_name: Optional[str] = None
    raised_by_name: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class RequestCreateIn(BaseModel):
    document_type_id: str
    purpose_summary: str = Field(default="", max_length=280)
    priority: str = Field(default="normal")
    needed_by_date: Optional[date] = None
    field_values: dict[str, str] = {}
    submit_immediately: bool = False


class RequestUpdateIn(BaseModel):
    purpose_summary: Optional[str] = Field(default=None, max_length=280)
    needed_by_date: Optional[date] = None
    priority: Optional[str] = None
    field_values: dict[str, str] = {}
    change_note: Optional[str] = None


class RequestWithdrawIn(BaseModel):
    reason: Optional[str] = Field(default="Withdrawn by student", max_length=250)


class StudentEscalationIn(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


class ApprovalDecisionIn(BaseModel):
    decision: str  # approve, request_changes, reject, forward
    expected_version: Optional[int] = None
    student_visible_remarks: Optional[str] = Field(default=None, max_length=1000)
    internal_notes: Optional[str] = Field(default=None, max_length=1000)
    requested_fields: list[str] = []
    requested_docs: list[str] = []
    forward_to_user_id: Optional[str] = None


class DocumentRequestListItem(OrmBase):
    id: str
    reference_number: str
    document_type_id: str
    document_type_name: str
    document_type_icon: str
    student_id: str
    student_name: str
    student_registration_number: Optional[str] = None
    department_id: str
    department_name: str
    status: str
    priority: str
    purpose_summary: str
    current_office_label: Optional[str] = None
    current_stage_order: Optional[int] = None
    submitted_at: Optional[datetime] = None
    estimated_completion_date: Optional[date] = None
    is_escalated: bool
    updated_at: datetime
    due_at: Optional[datetime] = None
    active_assignment_id: Optional[str] = None
    version: int


class DocumentRequestDetail(DocumentRequestListItem):
    needed_by_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    workflow_version_id: Optional[str] = None
    correction_notes: Optional[str] = None
    correction_requested_fields: list[str] = []
    correction_requested_docs: list[str] = []
    rejection_reason: Optional[str] = None
    withdrawal_reason: Optional[str] = None
    revision_number: int
    field_values: dict[str, str] = {}
    form_fields: list[FormFieldOut] = []
    supporting_requirements: list[SupportingDocReqOut] = []
    uploaded_documents: list[UploadedDocOut] = []
    approval_assignments: list[ApprovalAssignmentOut] = []
    issued_document: Optional[IssuedDocumentOut] = None
    student_profile: Optional[StudentProfileOut] = None
    escalations: list[EscalationOut] = []


# --- Delegations, Holidays, Notifications, Admin ---

class DelegationCreateIn(BaseModel):
    unavailable_user_id: Optional[str] = None
    alternate_user_id: Optional[str] = None
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=250)
    applicable_document_type_ids: list[str] = []
    delegation_permissions: str = "approve_and_review"


class DelegationOut(OrmBase):
    id: str
    unavailable_user_id: str
    unavailable_user_name: Optional[str] = None
    alternate_user_id: Optional[str] = None
    alternate_user_name: Optional[str] = None
    start_date: date
    end_date: date
    reason: str
    applicable_document_type_ids: list[str] = []
    delegation_permissions: str
    is_active: bool
    created_at: datetime


class NotificationOut(OrmBase):
    id: str
    request_id: Optional[str] = None
    category: str
    title: str
    message: str
    is_read: bool
    email_status: str
    created_at: datetime


class HolidayIn(BaseModel):
    holiday_date: date
    name: str = Field(min_length=2, max_length=150)
    holiday_type: str = "institutional"
    notes: Optional[str] = None


class HolidayOut(OrmBase):
    id: str
    holiday_date: date
    name: str
    holiday_type: str
    notes: Optional[str] = None


class TemplateIn(BaseModel):
    document_type_id: str
    name: str = Field(min_length=2, max_length=150)
    title_heading: str = Field(min_length=2, max_length=180)
    body_template: str = Field(min_length=10)
    signatory_title: str = "Authorized Administrative Office"
    issuance_notice: str = (
        "System-generated official record issued via CampusFlow. Verify authenticity using the QR code or verification ID. "
        "Physical seal applies only when countersigned in person."
    )


class TemplateOut(OrmBase):
    id: str
    document_type_id: str
    document_type_name: Optional[str] = None
    name: str
    title_heading: str
    body_template: str
    signatory_title: str
    issuance_notice: str
    is_active: bool


class IssueDocumentIn(BaseModel):
    signatory_name: str = Field(min_length=2, max_length=150)
    signatory_title: str = Field(min_length=2, max_length=150)
    signature_status: str = "system_generated"  # system_generated | institutionally_signed
    template_id: Optional[str] = None


class AdminCreateUserIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role_code: str  # student, faculty, department_authority, admin
    department_id: Optional[str] = None
    employee_id: Optional[str] = None
    designation: Optional[str] = None
    responsibilities: list[str] = []
    registration_number: Optional[str] = None
    degree_programme: Optional[str] = None
    year: int = 1
    semester: int = 1


class DepartmentCreateIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=150)
    office_location: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    hod_user_id: Optional[str] = None


class AuditLogOut(OrmBase):
    id: str
    actor_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: str
    summary: str
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime


class PublicVerifyOut(BaseModel):
    valid: bool
    verification_code: str
    document_reference_number: Optional[str] = None
    document_type_name: Optional[str] = None
    institution_name: str
    student_initials: Optional[str] = None
    department_name: Optional[str] = None
    issued_at: Optional[datetime] = None
    signature_status: Optional[str] = None
    signatory_title: Optional[str] = None
    status_message: str
