# CampusFlow Architecture & Database Documentation

## Overview

CampusFlow digitizes institutional document requests while preserving authentic university approval hierarchies. It follows a modular monolith architecture with clear separation between API routes, domain services, the workflow engine, storage adapters, and persistence models.

## Entity-Relationship Diagram

```mermaid
erDiagram
    DEPARTMENTS ||--o{ STUDENT_PROFILES : "enrolls"
    DEPARTMENTS ||--o{ FACULTY_PROFILES : "employs"
    USERS ||--o| STUDENT_PROFILES : "has"
    USERS ||--o| FACULTY_PROFILES : "has"
    USERS ||--o{ USER_ROLES : "assigned"
    ROLES ||--o{ USER_ROLES : "grants"

    DOCUMENT_TYPES ||--o{ FORM_FIELD_DEFINITIONS : "defines"
    DOCUMENT_TYPES ||--o{ SUPPORTING_DOC_REQUIREMENTS : "requires"
    DOCUMENT_TYPES ||--o{ APPROVAL_WORKFLOWS : "governed by"
    DOCUMENT_TYPES ||--o{ DOCUMENT_TEMPLATES : "renders via"

    APPROVAL_WORKFLOWS ||--o{ WORKFLOW_VERSIONS : "versions"
    WORKFLOW_VERSIONS ||--o{ WORKFLOW_STAGES : "contains"

    DOCUMENT_REQUESTS }o--|| USERS : "submitted by"
    DOCUMENT_REQUESTS }o--|| DOCUMENT_TYPES : "requests"
    DOCUMENT_REQUESTS }o--|| WORKFLOW_VERSIONS : "locked to"
    DOCUMENT_REQUESTS ||--o{ APPLICATION_FIELD_VALUES : "stores"
    DOCUMENT_REQUESTS ||--o{ APPLICATION_REVISIONS : "snapshots"
    DOCUMENT_REQUESTS ||--o{ UPLOADED_DOCUMENTS : "attaches"
    DOCUMENT_REQUESTS ||--o{ APPROVAL_ASSIGNMENTS : "routes through"
    APPROVAL_ASSIGNMENTS ||--o{ APPROVAL_DECISIONS : "records"
    APPROVAL_ASSIGNMENTS ||--o{ ESCALATION_RECORDS : "tracks"
    DOCUMENT_REQUESTS ||--o| ISSUED_DOCUMENTS : "issues"

    USERS ||--o{ DELEGATION_RECORDS : "delegates from/to"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ AUDIT_LOGS : "performs"
```

## Request State Machine

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted
    draft --> withdrawn
    submitted --> under_review
    submitted --> awaiting_approval
    submitted --> withdrawn
    under_review --> awaiting_approval
    under_review --> awaiting_student_action
    under_review --> escalated
    under_review --> approved
    under_review --> rejected
    under_review --> withdrawn
    awaiting_approval --> awaiting_student_action
    awaiting_approval --> escalated
    awaiting_approval --> approved
    awaiting_approval --> rejected
    awaiting_approval --> withdrawn
    awaiting_student_action --> resubmitted
    awaiting_student_action --> withdrawn
    resubmitted --> under_review
    resubmitted --> awaiting_approval
    resubmitted --> escalated
    escalated --> under_review
    escalated --> awaiting_approval
    escalated --> approved
    escalated --> rejected
    approved --> document_processing
    approved --> document_ready
    document_processing --> document_ready
    document_ready --> completed
    completed --> [*]
    rejected --> [*]
    withdrawn --> [*]
```

## Workflow Routing & Delegation Logic

1. When a student submits a draft, the engine locks `workflow_version_id` to the document type's active published workflow version.
2. Conditional stages evaluate against submitted field values (e.g. `min_days`, `equals`, `department_codes`). Non-matching optional stages are recorded as `skipped`.
3. For each active stage, the engine resolves the assignee role (`academic_advisor`, `subject_faculty`, `internship_coordinator`, `department_coordinator`, `hod`, `department_office`, `examination_office`, `hostel_warden`, `admin_office`, or specific user).
4. Before finalizing assignment, the engine checks active `DelegationRecord` entries overlapping today's date and matching the document type scope:
   - If a valid active alternate approver exists, the stage routes to the alternate, marks `delegated_from_user_id`, logs an audit entry, notifies both parties, and displays a friendly timeline update.
   - If the approver is marked unavailable with **no alternate approver**, the engine notifies the department authority and opens an `EscalationRecord` without ever auto-approving.
5. Stage SLA deadlines are computed in **working days**, skipping weekends (Sat/Sun) and rows in `institutional_holidays`.
6. Every approval action validates optimistic concurrency (`request.version`) and enforces that only the assigned reviewer (or authorized department authority / admin during escalation) can act.

## Role Permissions Matrix

| Capability | Student | Faculty | Department Authority | Admin Officer |
| --- | :---: | :---: | :---: | :---: |
| Create / edit drafts & submit requests | Own | - | - | - |
| View & track requests | Own | Assigned | Department / Assigned | All |
| Download supporting attachments | Own | Assigned | Department / Assigned | All |
| Approve / reject / request changes | - | Assigned | Department / Assigned | Override (audited) |
| Add confidential internal notes | - | Assigned | Department / Assigned | All |
| Configure personal unavailability | - | Own | Own / Department | All |
| Handle escalations & reassign approvers | Request only | - | Department | All |
| Configure document types & workflows | - | - | View | Full |
| Manage users, departments & holidays | - | - | View dept | Full |
| Generate & issue final PDF documents | Download own | - | View | Full |
| View audit logs & analytics | - | Own decisions | Department | Full |
| Public QR document verification | Minimal public metadata only | Minimal public metadata only | Minimal public metadata only | Minimal public metadata only |
