export type RoleCode = "student" | "faculty" | "department_authority" | "admin";

export interface Department {
  id: string;
  code: string;
  name: string;
  office_location?: string | null;
  contact_email?: string | null;
  is_active: boolean;
  hod_user_id?: string | null;
}

export interface StudentProfile {
  id: string;
  registration_number: string;
  department_id: string;
  department_name?: string | null;
  department_code?: string | null;
  degree_programme: string;
  year: number;
  semester: number;
  section?: string | null;
  batch?: string | null;
  academic_advisor_id?: string | null;
  academic_advisor_name?: string | null;
  hostel_name?: string | null;
}

export interface FacultyProfile {
  id: string;
  employee_id: string;
  department_id: string;
  department_name?: string | null;
  designation: string;
  office_room?: string | null;
  responsibilities: string[];
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_email_verified: boolean;
  phone?: string | null;
  roles: RoleCode[];
  primary_role: RoleCode;
  notification_preferences: Record<string, boolean>;
  student_profile?: StudentProfile | null;
  faculty_profile?: FacultyProfile | null;
  last_login_at?: string | null;
}

export interface FormField {
  id: string;
  field_key: string;
  label: string;
  field_type: string;
  placeholder?: string | null;
  help_text?: string | null;
  options?: string[] | null;
  is_required: boolean;
  display_order: number;
  affects_approval: boolean;
}

export interface SupportingDocReq {
  id: string;
  doc_key: string;
  name: string;
  description?: string | null;
  is_required: boolean;
  allowed_extensions: string[];
  max_size_mb: number;
  display_order: number;
}

export interface WorkflowStage {
  id?: string;
  stage_order: number;
  stage_key: string;
  stage_name: string;
  office_label: string;
  approver_role_type: string;
  specific_user_id?: string | null;
  parallel_group?: string | null;
  is_optional: boolean;
  sla_working_days: number;
  condition_json?: Record<string, unknown> | null;
  invalidate_on_edit: boolean;
  allow_delegation: boolean;
  instructions?: string | null;
}

export interface Workflow {
  id: string;
  document_type_id: string;
  document_type_name?: string | null;
  name: string;
  description?: string | null;
  is_active: boolean;
  active_version_number: number;
  stages: WorkflowStage[];
  versions: Array<{
    id: string;
    version_number: number;
    is_published: boolean;
    change_summary?: string | null;
    created_at: string;
    stages: WorkflowStage[];
  }>;
}

export interface DocumentType {
  id: string;
  code: string;
  name: string;
  category: string;
  short_description: string;
  detailed_description?: string | null;
  icon_name: string;
  estimated_days: number;
  eligibility_notes?: string | null;
  is_active: boolean;
  is_popular: boolean;
  allow_student_escalation: boolean;
  escalation_after_days: number;
  requires_issuance: boolean;
  display_order: number;
  form_fields: FormField[];
  supporting_requirements: SupportingDocReq[];
  workflow_preview: WorkflowStage[];
}

export interface UploadedDoc {
  id: string;
  doc_key: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  is_active: boolean;
  created_at: string;
}

export interface ApprovalDecision {
  id: string;
  decision: string;
  workflow_stage_id?: string | null;
  assigned_user_id?: string | null;
  assigned_user_name?: string | null;
  required_role_type?: string | null;
  decided_by_user_id?: string | null;
  decided_by_name?: string | null;
  decided_by_role?: string | null;
  delegation_id?: string | null;
  is_delegated?: boolean;
  is_mismatched?: boolean;
  student_visible_remarks?: string | null;
  internal_notes?: string | null;
  created_at: string;
}

export interface ApprovalAssignment {
  id: string;
  stage_order: number;
  stage_key: string;
  stage_name: string;
  office_label: string;
  approver_role_type: string;
  required_role_label?: string | null;
  parallel_group?: string | null;
  assigned_user_id?: string | null;
  assigned_user_name?: string | null;
  delegated_from_name?: string | null;
  delegation_id?: string | null;
  status: string;
  sla_working_days: number;
  due_at?: string | null;
  activated_at?: string | null;
  decided_at?: string | null;
  student_visible_message?: string | null;
  can_act?: boolean;
  can_reassign?: boolean;
  decisions: ApprovalDecision[];
}

export interface IssuedDocument {
  id: string;
  request_id: string;
  document_reference_number: string;
  verification_code: string;
  signature_status: string;
  signatory_name: string;
  signatory_title: string;
  issued_at: string;
  download_count: number;
  document_type_name?: string | null;
  student_name?: string | null;
}

export interface Escalation {
  id: string;
  request_id: string;
  request_reference?: string | null;
  document_type_name?: string | null;
  assignment_id?: string | null;
  trigger_type: string;
  reason: string;
  status: string;
  assigned_to_user_id?: string | null;
  assigned_to_name?: string | null;
  raised_by_name?: string | null;
  resolution_notes?: string | null;
  created_at: string;
  resolved_at?: string | null;
}

export interface RequestListItem {
  id: string;
  reference_number: string;
  document_type_id: string;
  document_type_name: string;
  document_type_icon: string;
  student_id: string;
  student_name: string;
  student_registration_number?: string | null;
  department_id: string;
  department_name: string;
  status: string;
  priority: string;
  purpose_summary: string;
  current_office_label?: string | null;
  current_stage_order?: number | null;
  submitted_at?: string | null;
  estimated_completion_date?: string | null;
  is_escalated: boolean;
  updated_at: string;
  due_at?: string | null;
  active_assignment_id?: string | null;
  version: number;
}

export interface RequestDetail extends RequestListItem {
  needed_by_date?: string | null;
  completed_at?: string | null;
  workflow_version_id?: string | null;
  correction_notes?: string | null;
  correction_requested_fields: string[];
  correction_requested_docs: string[];
  rejection_reason?: string | null;
  withdrawal_reason?: string | null;
  revision_number: number;
  field_values: Record<string, string>;
  form_fields: FormField[];
  supporting_requirements: SupportingDocReq[];
  uploaded_documents: UploadedDoc[];
  approval_assignments: ApprovalAssignment[];
  issued_document?: IssuedDocument | null;
  student_profile?: StudentProfile | null;
  escalations: Escalation[];
}

export interface Delegation {
  id: string;
  unavailable_user_id: string;
  unavailable_user_name?: string | null;
  alternate_user_id?: string | null;
  alternate_user_name?: string | null;
  start_date: string;
  end_date: string;
  reason: string;
  applicable_document_type_ids: string[];
  delegation_permissions: string;
  is_active: boolean;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  request_id?: string | null;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  email_status: string;
  created_at: string;
}

export interface Holiday {
  id: string;
  holiday_date: string;
  name: string;
  holiday_type: string;
  notes?: string | null;
}

export interface DocumentTemplate {
  id: string;
  document_type_id: string;
  document_type_name?: string | null;
  name: string;
  title_heading: string;
  body_template: string;
  signatory_title: string;
  issuance_notice: string;
  is_active: boolean;
}

export interface AuditLog {
  id: string;
  actor_email?: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  created_at: string;
}

export interface ReviewerOption {
  id: string;
  full_name: string;
  email: string;
  designation: string;
  department_name: string;
  responsibilities: string[];
}

export interface AnalyticsSummary {
  summary: {
    total_requests: number;
    pending_requests: number;
    overdue_requests: number;
    completed_requests: number;
    rejected_requests: number;
    open_escalations: number;
    avg_processing_days: number;
  };
  most_requested_documents: Array<{ name: string; count: number }>;
  department_statistics: Array<{ name: string; count: number }>;
  stage_bottlenecks: Array<{ office: string; count: number }>;
  status_breakdown: Array<{ status: string; count: number }>;
}

export interface PublicVerifyResult {
  valid: boolean;
  verification_code: string;
  document_reference_number?: string | null;
  document_type_name?: string | null;
  institution_name: string;
  student_initials?: string | null;
  department_name?: string | null;
  issued_at?: string | null;
  signature_status?: string | null;
  signatory_title?: string | null;
  status_message: string;
}
