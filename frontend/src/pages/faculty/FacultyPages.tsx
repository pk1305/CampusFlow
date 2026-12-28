import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Clock,
  FileText,
  Forward,
  RotateCcw,
  Search,
  Trash2,
  XCircle,
} from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { EmptyStateArt } from "../../components/ui/CampusIllustrations";
import { Modal, SkeletonCard, StatusBadge } from "../../components/ui/Primitives";
import { ApprovalTimeline } from "../../components/workflow/ApprovalTimeline";
import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../contexts/ToastContext";
import { api, downloadAuthorizedFile } from "../../services/api";
import type {
  Delegation,
  DocumentType,
  RequestDetail,
  RequestListItem,
  ReviewerOption,
} from "../../types";
import { formatDate, formatDateTime, ServiceIcon } from "../../utils/helpers";

export function FacultyDashboard() {
  const { user } = useAuth();
  const { data: inbox = [], isLoading } = useQuery({
    queryKey: ["requests", "inbox"],
    queryFn: () => api.get<RequestListItem[]>("/requests?scope=inbox"),
  });
  const { data: completed = [] } = useQuery({
    queryKey: ["requests", "completed_reviews"],
    queryFn: () => api.get<RequestListItem[]>("/requests?scope=completed_reviews"),
  });

  const now = Date.now();
  const dueSoon = inbox.filter((r) => {
    if (!r.due_at) return false;
    const diff = new Date(r.due_at).getTime() - now;
    return diff > 0 && diff < 48 * 3600 * 1000;
  }).length;
  const attention = inbox.filter((r) => r.is_escalated || r.status === "escalated" || r.priority === "urgent").length;

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal sm:text-4xl">
            Welcome back, {user?.full_name?.startsWith("Dr.") || user?.full_name?.startsWith("Prof.") ? user.full_name.split(" ").slice(0, 2).join(" ") : "Professor"}.
          </h1>
          <p className="mt-1.5 text-sm text-inkMuted">
            Manage student requests and approvals at your convenience.
          </p>
        </div>
        <Link to="/faculty/availability" className="btn-secondary self-start sm:self-auto">
          <CalendarDays className="h-4 w-4" /> Set unavailability
        </Link>
      </div>

      <div className="mt-7 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Awaiting review", value: inbox.length, tone: "bg-mist-50/85 border-mist-200/70", text: "text-mist-600" },
          { label: "Due soon", value: dueSoon, tone: "bg-amberMuted-50/85 border-amberMuted-100", text: "text-amberMuted-700" },
          { label: "Completed reviews", value: completed.length, tone: "bg-sage-50/85 border-sage-200/80", text: "text-sage-700" },
          { label: "Requiring attention", value: attention, tone: "bg-roseMuted-50/80 border-roseMuted-100", text: "text-roseMuted-700" },
        ].map((card) => (
          <div key={card.label} className={`rounded-2xl border p-5 backdrop-blur-md shadow-soft ${card.tone}`}>
            <div className={`text-3xl font-medium ${card.text}`}>{isLoading ? "–" : card.value}</div>
            <div className="mt-1 text-xs font-medium text-inkMuted">{card.label}</div>
          </div>
        ))}
      </div>

      <section className="mt-10">
        <div className="flex items-center justify-between">
          <h2 className="font-serif text-xl font-medium text-charcoal">Awaiting your review</h2>
          <Link to="/faculty/inbox" className="text-xs font-medium text-sage-700 hover:underline">
            Open full inbox →
          </Link>
        </div>

        <div className="mt-4 space-y-3">
          {isLoading ? (
            <SkeletonCard rows={3} />
          ) : inbox.length === 0 ? (
            <div className="glass-card rounded-3xl p-10 text-center">
              <EmptyStateArt />
              <h3 className="mt-2 font-serif text-xl font-medium text-charcoal">Everything is up to date.</h3>
              <p className="mt-1 text-sm text-inkMuted">New student requests will appear here.</p>
            </div>
          ) : (
            inbox.slice(0, 6).map((req) => (
              <Link
                key={req.id}
                to={`/faculty/review/${req.id}`}
                className="glass-card flex flex-col justify-between gap-4 rounded-2xl p-5 transition-all hover:shadow-glass-hover sm:flex-row sm:items-center"
              >
                <div className="flex items-start gap-3.5">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                    <ServiceIcon name={req.document_type_icon} className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-charcoal">{req.document_type_name}</span>
                      <span className="text-xs text-inkMuted">{req.reference_number}</span>
                      {req.priority === "urgent" && (
                        <span className="rounded-full bg-amberMuted-100 px-2 py-0.5 text-[10px] font-medium text-amberMuted-700">
                          Urgent
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-inkMuted">
                      {req.student_name} {req.student_registration_number ? `(${req.student_registration_number})` : ""} · {req.department_name}
                    </p>
                    <p className="mt-0.5 text-xs text-inkMuted">
                      {req.purpose_summary}
                      {req.due_at ? ` · Due ${formatDate(req.due_at)}` : ""}
                    </p>
                  </div>
                </div>
                <div className="flex items-center justify-between gap-3 sm:justify-end">
                  <StatusBadge status={req.status} />
                  <ChevronRight className="h-4 w-4 text-inkMuted" />
                </div>
              </Link>
            ))
          )}
        </div>
      </section>
    </AppShell>
  );
}

export function ReviewInboxPage() {
  const { user } = useAuth();
  const isAdmin = Boolean(user?.roles.includes("admin"));
  const isDeptAuth = Boolean(user?.roles.includes("department_authority"));
  const monitoringScope = isAdmin ? "all" : isDeptAuth ? "department" : null;

  const [tab, setTab] = useState<"inbox" | "completed_reviews" | "department" | "all">("inbox");
  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("");
  const [docTypeId, setDocTypeId] = useState("");

  const { data: docTypes = [] } = useQuery({
    queryKey: ["document-types"],
    queryFn: () => api.get<DocumentType[]>("/document-types"),
  });

  const { data: items = [], isLoading } = useQuery({
    queryKey: ["requests", tab, search, priority, docTypeId],
    queryFn: () => {
      const qs = new URLSearchParams({ scope: tab });
      if (search.trim()) qs.set("search", search.trim());
      if (priority) qs.set("priority", priority);
      if (docTypeId) qs.set("document_type_id", docTypeId);
      return api.get<RequestListItem[]>(`/requests?${qs.toString()}`);
    },
  });

  const tabs: Array<{ key: "inbox" | "completed_reviews" | "department" | "all"; label: string }> = [
    { key: "inbox", label: "My pending" },
    { key: "completed_reviews", label: "Completed" },
    ...(monitoringScope
      ? [{ key: monitoringScope as "department" | "all", label: isAdmin ? "All (monitor)" : "Dept (monitor)" }]
      : []),
  ];

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal">Review inbox</h1>
          <p className="mt-1 text-sm text-inkMuted">
            {tab === "inbox"
              ? "Requests currently assigned to you (or delegated to you) for approval."
              : tab === "completed_reviews"
                ? "Applications where you have recorded a previous decision."
                : "Read-only monitoring across authorized requests. You can only approve stages assigned to you."}
          </p>
        </div>
        <div className="flex rounded-xl border border-sage-700/10 bg-white/70 p-1">
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                tab === t.key ? "bg-sage-700 text-white" : "text-inkMuted hover:text-charcoal"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="glass-card mt-6 grid gap-3 rounded-2xl p-4 sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-inkMuted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search student, reference ID, or purpose…"
            className="input-field pl-10"
          />
        </div>
        <select className="input-field" value={docTypeId} onChange={(e) => setDocTypeId(e.target.value)}>
          <option value="">All document types</option>
          {docTypes.map((dt) => (
            <option key={dt.id} value={dt.id}>{dt.name}</option>
          ))}
        </select>
        <select className="input-field" value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="">All priorities</option>
          <option value="urgent">Urgent only</option>
          <option value="normal">Standard</option>
        </select>
      </div>

      <div className="mt-6 space-y-3">
        {isLoading ? (
          <SkeletonCard rows={3} />
        ) : items.length === 0 ? (
          <div className="glass-card rounded-3xl p-10 text-center">
            <EmptyStateArt />
            <h2 className="mt-2 font-serif text-xl font-medium text-charcoal">Everything is up to date.</h2>
            <p className="mt-1 text-sm text-inkMuted">New student requests matching these filters will appear here.</p>
          </div>
        ) : (
          items.map((req) => (
            <Link
              key={req.id}
              to={`/faculty/review/${req.id}`}
              className="glass-card flex flex-col justify-between gap-4 rounded-2xl p-5 transition-all hover:shadow-glass-hover sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-charcoal">{req.document_type_name}</span>
                  <span className="text-xs text-inkMuted">{req.reference_number}</span>
                </div>
                <p className="mt-0.5 text-xs text-inkMuted">
                  {req.student_name} ({req.student_registration_number || "Student"}) · {req.department_name}
                </p>
                <p className="mt-0.5 text-xs text-charcoal/80">{req.purpose_summary}</p>
              </div>
              <div className="flex items-center justify-between gap-3 sm:justify-end">
                {req.due_at && (
                  <span className="inline-flex items-center gap-1 text-xs text-inkMuted">
                    <Clock className="h-3.5 w-3.5" /> {formatDate(req.due_at)}
                  </span>
                )}
                <StatusBadge status={req.status} />
                <ChevronRight className="h-4 w-4 text-inkMuted" />
              </div>
            </Link>
          ))
        )}
      </div>
    </AppShell>
  );
}

export function ApplicationReviewPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data: req, isLoading } = useQuery({
    queryKey: ["request", id],
    queryFn: () => api.get<RequestDetail>(`/requests/${id}`),
    enabled: Boolean(id),
  });

  const { data: reviewers = [] } = useQuery({
    queryKey: ["reviewers"],
    queryFn: () => api.get<ReviewerOption[]>("/reviewers"),
  });

  const [action, setAction] = useState<"approve" | "request_changes" | "reject" | "forward" | null>(null);
  const [studentRemarks, setStudentRemarks] = useState("");
  const [internalNotes, setInternalNotes] = useState("");
  const [selectedFields, setSelectedFields] = useState<string[]>([]);
  const [forwardUserId, setForwardUserId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isLoading) {
    return (
      <AppShell>
        <SkeletonCard rows={5} />
      </AppShell>
    );
  }
  if (!req) {
    return (
      <AppShell>
        <div className="glass-card rounded-3xl p-8 text-center">
          <p className="font-serif text-xl text-charcoal">Application not found</p>
          <Link to="/faculty/inbox" className="btn-primary mt-4">Back to inbox</Link>
        </div>
      </AppShell>
    );
  }

  const activeAssignment = req.approval_assignments.find((a) =>
    ["pending", "in_review", "escalated"].includes(a.status)
  );

  const handleConfirmDecision = async () => {
    if (!activeAssignment || !action) return;
    if ((action === "reject" || action === "request_changes") && !studentRemarks.trim()) {
      notify("Please provide a clear reason for the student.", "error");
      return;
    }
    if (action === "forward" && !forwardUserId) {
      notify("Please select an authorized reviewer to forward to.", "error");
      return;
    }
    setSubmitting(true);
    try {
      await api.post(`/requests/${req.id}/assignments/${activeAssignment.id}/decide`, {
        decision: action,
        expected_version: req.version,
        student_visible_remarks: studentRemarks.trim() || undefined,
        internal_notes: internalNotes.trim() || undefined,
        requested_fields: action === "request_changes" ? selectedFields : [],
        forward_to_user_id: action === "forward" ? forwardUserId : undefined,
      });
      setAction(null);
      setStudentRemarks("");
      setInternalNotes("");
      setSelectedFields([]);
      queryClient.invalidateQueries({ queryKey: ["request", id] });
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      notify(
        action === "approve"
          ? "Approval recorded and routed smoothly."
          : action === "request_changes"
            ? "Correction request sent to the student."
            : action === "reject"
              ? "Decision recorded and student notified."
              : "Request forwarded to alternate reviewer."
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not record decision.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <button onClick={() => navigate(-1)} className="btn-ghost -ml-3 text-xs">
        <ArrowLeft className="h-3.5 w-3.5" /> Back
      </button>

      <div className="mt-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl font-medium text-charcoal sm:text-3xl">{req.document_type_name}</h1>
            <StatusBadge status={req.status} />
          </div>
          <p className="mt-1 text-sm text-inkMuted">
            {req.reference_number} · Submitted {formatDateTime(req.submitted_at)}
          </p>
        </div>
      </div>

      {/* Spacious two-column review layout */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Left: Student info, application details, files */}
        <div className="space-y-5 lg:col-span-7">
          <div className="glass-card rounded-3xl p-6">
            <h2 className="font-serif text-lg font-medium text-charcoal">Student information</h2>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
              <div><dt className="text-xs text-inkMuted">Student</dt><dd className="font-medium text-charcoal">{req.student_name}</dd></div>
              <div><dt className="text-xs text-inkMuted">Registration no.</dt><dd className="font-medium text-charcoal">{req.student_profile?.registration_number || "—"}</dd></div>
              <div><dt className="text-xs text-inkMuted">Department</dt><dd className="font-medium text-charcoal">{req.department_name}</dd></div>
              <div>
                <dt className="text-xs text-inkMuted">Programme</dt>
                <dd className="font-medium text-charcoal">
                  {req.student_profile
                    ? `${req.student_profile.degree_programme} (Yr ${req.student_profile.year}, Sem ${req.student_profile.semester})`
                    : "—"}
                </dd>
              </div>
            </dl>
          </div>

          <div className="glass-card rounded-3xl p-6">
            <h2 className="font-serif text-lg font-medium text-charcoal">Application details</h2>
            <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
              <div className="sm:col-span-2">
                <dt className="text-xs text-inkMuted">Purpose summary</dt>
                <dd className="mt-0.5 text-charcoal">{req.purpose_summary || "—"}</dd>
              </div>
              {req.form_fields.map((f) => (
                <div key={f.id} className={f.field_type === "textarea" ? "sm:col-span-2" : ""}>
                  <dt className="text-xs text-inkMuted">{f.label}</dt>
                  <dd className="mt-0.5 text-charcoal">{req.field_values[f.field_key] || "—"}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="glass-card rounded-3xl p-6">
            <h2 className="font-serif text-lg font-medium text-charcoal">Supporting documents</h2>
            {req.uploaded_documents.length === 0 ? (
              <p className="mt-3 text-xs text-inkMuted">No supporting documents attached.</p>
            ) : (
              <ul className="mt-4 space-y-2.5">
                {req.uploaded_documents.map((doc) => (
                  <li key={doc.id} className="flex items-center justify-between gap-2 rounded-xl border border-sage-700/10 bg-white/75 px-4 py-3 text-sm">
                    <span className="flex items-center gap-2.5 truncate">
                      <FileText className="h-4 w-4 text-sage-700" />
                      <span className="truncate font-medium text-charcoal">{doc.original_filename}</span>
                    </span>
                    <button
                      onClick={() =>
                        downloadAuthorizedFile(`/requests/${req.id}/documents/${doc.id}/download`, doc.original_filename)
                          .catch((err) => notify(err.message, "error"))
                      }
                      className="btn-secondary py-1.5 text-xs"
                    >
                      Download
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Right: Approval journey + Decision actions */}
        <div className="space-y-5 lg:col-span-5">
          {activeAssignment && (
            <div className="glass-card rounded-3xl p-6">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="font-serif text-lg font-medium text-charcoal">Your review action</h2>
                  <p className="mt-0.5 text-xs text-inkMuted">
                    Stage: {activeAssignment.stage_name} ({activeAssignment.office_label})
                  </p>
                </div>
                {activeAssignment.status === "escalated" && (
                  <AlertTriangle className="h-5 w-5 text-roseMuted-600" />
                )}
              </div>

              {activeAssignment.due_at && (
                <p className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-ivory px-3 py-1.5 text-xs text-inkMuted">
                  <Clock className="h-3.5 w-3.5 text-sage-700" />
                  SLA deadline: {formatDateTime(activeAssignment.due_at)}
                </p>
              )}

              {activeAssignment.can_act ? (
                <div className="mt-5 grid grid-cols-2 gap-2.5">
                  <button onClick={() => setAction("approve")} className="btn-primary col-span-2 py-2.5">
                    <CheckCircle2 className="h-4 w-4" /> Approve
                  </button>
                  <button
                    onClick={() => setAction("request_changes")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-sand-300 bg-sand-50 px-3 py-2.5 text-xs font-medium text-sand-700 hover:bg-sand-100"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Request changes
                  </button>
                  <button
                    onClick={() => setAction("reject")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-roseMuted-100 bg-roseMuted-50 px-3 py-2.5 text-xs font-medium text-roseMuted-700 hover:bg-roseMuted-100"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                  {activeAssignment.can_reassign && (
                    <button
                      onClick={() => setAction("forward")}
                      className="btn-secondary col-span-2 text-xs"
                    >
                      <Forward className="h-3.5 w-3.5" /> Forward or reassign reviewer
                    </button>
                  )}
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  <div className="rounded-xl border border-mist-200 bg-mist-50/75 p-3.5 text-xs text-mist-600">
                    <p className="font-medium text-charcoal">Read-only monitoring view</p>
                    <p className="mt-1">
                      This stage is currently assigned to{" "}
                      <span className="font-medium text-charcoal">
                        {activeAssignment.assigned_user_name || activeAssignment.office_label}
                      </span>
                      . Only the assigned approver or their authorized delegate can record a decision.
                    </p>
                  </div>
                  {activeAssignment.can_reassign && (
                    <button
                      onClick={() => setAction("forward")}
                      className="btn-secondary w-full text-xs"
                    >
                      <Forward className="h-3.5 w-3.5" /> Reassign escalated stage
                    </button>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="glass-card rounded-3xl p-6">
            <h2 className="font-serif text-lg font-medium text-charcoal">Approval journey & notes</h2>
            <div className="mt-5">
              <ApprovalTimeline
                assignments={req.approval_assignments}
                submittedAt={req.submitted_at}
                showReviewerNames
                showInternalNotes
              />
            </div>
          </div>
        </div>
      </div>

      {/* Confirmation modal for all 4 reviewer actions */}
      <Modal
        open={Boolean(action)}
        onClose={() => setAction(null)}
        title={
          action === "approve"
            ? "Confirm approval"
            : action === "request_changes"
              ? "Request corrections from student"
              : action === "reject"
                ? "Reject this request"
                : "Forward to alternate reviewer"
        }
        description={
          action === "approve"
            ? "The application will advance to the next authorized office."
            : action === "request_changes"
              ? "Specify what needs updating so the student can revise without restarting."
              : action === "reject"
                ? "A clear reason is mandatory and will be visible to the student."
                : "Choose an authorized faculty member or officer to handle this stage."
        }
      >
        <div className="space-y-4">
          {action === "forward" && (
            <div>
              <label className="mb-1 block text-xs font-medium text-charcoal">Assign to</label>
              <select className="input-field" value={forwardUserId} onChange={(e) => setForwardUserId(e.target.value)}>
                <option value="">Choose a reviewer…</option>
                {reviewers.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.full_name} — {r.designation}
                  </option>
                ))}
              </select>
            </div>
          )}

          {action === "request_changes" && (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-charcoal">Fields needing updates (optional)</label>
              <div className="flex flex-wrap gap-2">
                {req.form_fields.map((f) => {
                  const checked = selectedFields.includes(f.field_key);
                  return (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() =>
                        setSelectedFields((prev) =>
                          checked ? prev.filter((x) => x !== f.field_key) : [...prev, f.field_key]
                        )
                      }
                      className={`rounded-lg border px-2.5 py-1 text-xs ${
                        checked ? "border-sand-300 bg-sand-100 text-sand-700" : "border-sage-700/15 bg-white text-inkMuted"
                      }`}
                    >
                      {f.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">
              Student-visible remarks {(action === "reject" || action === "request_changes") && <span className="text-roseMuted-600">*</span>}
            </label>
            <textarea
              rows={3}
              className="input-field"
              placeholder={action === "approve" ? "Optional encouraging note for the student…" : "Explain clearly what is required…"}
              value={studentRemarks}
              onChange={(e) => setStudentRemarks(e.target.value)}
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">
              Confidential internal note (never shown to students)
            </label>
            <textarea
              rows={2}
              className="input-field"
              placeholder="Visible only to authorized faculty and officers…"
              value={internalNotes}
              onChange={(e) => setInternalNotes(e.target.value)}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button onClick={() => setAction(null)} className="btn-secondary">Cancel</button>
            <button
              onClick={handleConfirmDecision}
              disabled={submitting}
              className={
                action === "reject"
                  ? "rounded-xl bg-roseMuted-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-roseMuted-700"
                  : "btn-primary"
              }
            >
              {submitting ? "Saving…" : "Confirm decision"}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
}

export function FacultyAvailabilityPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: delegations = [] } = useQuery({
    queryKey: ["delegations"],
    queryFn: () => api.get<Delegation[]>("/delegations"),
  });
  const { data: reviewers = [] } = useQuery({
    queryKey: ["reviewers"],
    queryFn: () => api.get<ReviewerOption[]>("/reviewers"),
  });

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [alternateId, setAlternateId] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post("/delegations", {
        start_date: startDate,
        end_date: endDate,
        alternate_user_id: alternateId || null,
        reason,
      });
      setStartDate("");
      setEndDate("");
      setAlternateId("");
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["delegations"] });
      notify("Availability & alternate approver saved.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not save unavailability.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleRemove = async (id: string) => {
    await api.del(`/delegations/${id}`);
    queryClient.invalidateQueries({ queryKey: ["delegations"] });
    notify("Delegation deactivated.");
  };

  return (
    <AppShell>
      <div className="max-w-4xl">
        <h1 className="font-serif text-3xl font-medium text-charcoal">Availability & delegation</h1>
        <p className="mt-1 text-sm text-inkMuted">
          When you’re away for leave, travel, or exam duty, incoming student requests automatically route to your authorized alternate — never auto-approved.
        </p>

        <form onSubmit={handleCreate} className="glass-card mt-6 grid gap-4 rounded-3xl p-6 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Start date</label>
            <input required type="date" className="input-field" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">End date</label>
            <input required type="date" className="input-field" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Alternate approver</label>
            <select className="input-field" value={alternateId} onChange={(e) => setAlternateId(e.target.value)}>
              <option value="">No alternate (escalate to HOD)</option>
              {reviewers.map((r) => (
                <option key={r.id} value={r.id}>{r.full_name} — {r.department_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Reason</label>
            <input required className="input-field" placeholder="e.g., Academic conference" value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Saving…" : "Save unavailability"}
            </button>
          </div>
        </form>

        <div className="mt-8 space-y-3">
          <h2 className="font-serif text-xl font-medium text-charcoal">Scheduled delegations</h2>
          {delegations.length === 0 ? (
            <p className="text-sm text-inkMuted">No active delegations recorded.</p>
          ) : (
            delegations.map((d) => (
              <div key={d.id} className="glass-card flex flex-col justify-between gap-3 rounded-2xl p-5 sm:flex-row sm:items-center">
                <div>
                  <p className="text-sm font-medium text-charcoal">
                    {d.unavailable_user_name} →{" "}
                    <span className="text-sage-700">{d.alternate_user_name || "No alternate (escalates to HOD)"}</span>
                  </p>
                  <p className="mt-0.5 text-xs text-inkMuted">
                    {d.start_date} to {d.end_date} · {d.reason}
                  </p>
                </div>
                {d.is_active ? (
                  <button onClick={() => handleRemove(d.id)} className="btn-ghost text-xs text-roseMuted-600 self-start sm:self-auto">
                    <Trash2 className="h-3.5 w-3.5" /> Remove
                  </button>
                ) : (
                  <span className="text-xs text-inkMuted">Inactive</span>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
