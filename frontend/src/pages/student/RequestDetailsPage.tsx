import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Download,
  FileText,
  LifeBuoy,
  Send,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { ApprovalTimeline } from "../../components/workflow/ApprovalTimeline";
import { Modal, SkeletonCard, StatusBadge } from "../../components/ui/Primitives";
import { useToast } from "../../contexts/ToastContext";
import { api, downloadAuthorizedFile } from "../../services/api";
import type { RequestDetail } from "../../types";
import { formatDate, formatDateTime, ServiceIcon } from "../../utils/helpers";

export function RequestDetailsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data: req, isLoading, isError } = useQuery({
    queryKey: ["request", id],
    queryFn: () => api.get<RequestDetail>(`/requests/${id}`),
    enabled: Boolean(id),
  });

  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const [withdrawReason, setWithdrawReason] = useState("");
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState("");
  const [correctionEdits, setCorrectionEdits] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  if (isLoading) {
    return (
      <AppShell>
        <SkeletonCard rows={5} />
      </AppShell>
    );
  }
  if (isError || !req) {
    return (
      <AppShell>
        <div className="glass-card rounded-3xl p-10 text-center">
          <h1 className="font-serif text-2xl font-medium text-charcoal">We couldn’t open this request</h1>
          <p className="mt-2 text-sm text-inkMuted">It may not exist or you may not have permission to view it.</p>
          <Link to="/student/requests" className="btn-primary mt-5">Back to my requests</Link>
        </div>
      </AppShell>
    );
  }

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["request", id] });
    queryClient.invalidateQueries({ queryKey: ["requests"] });
  };

  const canWithdraw = ["draft", "submitted", "under_review", "awaiting_approval", "awaiting_student_action", "resubmitted"].includes(req.status);
  const canEscalate = ["submitted", "under_review", "awaiting_approval", "resubmitted", "escalated"].includes(req.status);

  const handleWithdraw = async () => {
    setBusy(true);
    try {
      await api.post(`/requests/${req.id}/withdraw`, { reason: withdrawReason || "Withdrawn by student" });
      setWithdrawOpen(false);
      notify("Your request has been withdrawn.");
      refresh();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Unable to withdraw this request.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleEscalate = async () => {
    if (escalateReason.trim().length < 10) {
      notify("Please add a brief explanation (at least 10 characters).", "error");
      return;
    }
    setBusy(true);
    try {
      await api.post(`/requests/${req.id}/escalate`, { reason: escalateReason });
      setEscalateOpen(false);
      setEscalateReason("");
      notify("Your assistance request has been sent to the department authority.");
      refresh();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not send escalation request.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleResubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/requests/${req.id}/resubmit`, {
        field_values: correctionEdits,
        change_note: "Updated details requested by reviewer",
      });
      setCorrectionEdits({});
      notify("Thank you — your updated details have been sent back for review.");
      refresh();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not resubmit updates.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitDraft = async () => {
    setBusy(true);
    try {
      await api.post(`/requests/${req.id}/submit`);
      notify("Your draft has been submitted successfully.");
      refresh();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Please complete all required fields before submitting.", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell>
      <button onClick={() => navigate("/student/requests")} className="btn-ghost -ml-3 text-xs">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to my requests
      </button>

      {/* Header card */}
      <div className="glass-card mt-3 rounded-3xl p-6 sm:p-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
              <ServiceIcon name={req.document_type_icon} className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="font-serif text-2xl font-medium text-charcoal sm:text-3xl">
                  {req.document_type_name}
                </h1>
                <StatusBadge status={req.status} />
              </div>
              <p className="mt-1 text-sm text-inkMuted">
                Reference <span className="font-medium text-charcoal">{req.reference_number}</span> · Currently with{" "}
                <span className="font-medium text-charcoal">{req.current_office_label || "Draft"}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {req.status === "draft" && (
              <button onClick={handleSubmitDraft} disabled={busy} className="btn-primary text-xs">
                <Send className="h-3.5 w-3.5" /> Submit draft
              </button>
            )}
            {req.issued_document && (
              <button
                onClick={() =>
                  downloadAuthorizedFile(
                    `/requests/${req.id}/issued-document/download`,
                    `${req.issued_document!.document_reference_number}.pdf`
                  ).catch((err) => notify(err.message, "error"))
                }
                className="btn-primary text-xs"
              >
                <Download className="h-3.5 w-3.5" /> Download document
              </button>
            )}
            {canEscalate && (
              <button onClick={() => setEscalateOpen(true)} className="btn-secondary text-xs">
                <LifeBuoy className="h-3.5 w-3.5" /> Request assistance
              </button>
            )}
            {canWithdraw && (
              <button onClick={() => setWithdrawOpen(true)} className="btn-ghost text-xs text-roseMuted-600 hover:bg-roseMuted-50">
                <XCircle className="h-3.5 w-3.5" /> Withdraw
              </button>
            )}
          </div>
        </div>

        <dl className="mt-6 grid grid-cols-2 gap-4 border-t border-sage-700/10 pt-5 text-xs sm:grid-cols-4">
          <div>
            <dt className="text-inkMuted">Submitted</dt>
            <dd className="mt-1 font-medium text-charcoal">{formatDate(req.submitted_at)}</dd>
          </div>
          <div>
            <dt className="text-inkMuted">Estimated completion</dt>
            <dd className="mt-1 inline-flex items-center gap-1 font-medium text-charcoal">
              <Calendar className="h-3.5 w-3.5 text-sage-700" />
              {formatDate(req.estimated_completion_date)}
            </dd>
          </div>
          <div>
            <dt className="text-inkMuted">Last updated</dt>
            <dd className="mt-1 font-medium text-charcoal">{formatDateTime(req.updated_at)}</dd>
          </div>
          <div>
            <dt className="text-inkMuted">Revision</dt>
            <dd className="mt-1 font-medium text-charcoal">Version {req.revision_number}</dd>
          </div>
        </dl>
      </div>

      {/* Contextual status banners */}
      {req.status === "escalated" && (
        <div className="mt-5 flex items-start gap-3 rounded-2xl border border-roseMuted-100 bg-roseMuted-50/90 p-5 text-sm text-roseMuted-700">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-medium">Your request is taking a little longer than expected.</p>
            <p className="mt-0.5 text-xs">The concerned department authority has been notified to help move this forward.</p>
          </div>
        </div>
      )}

      {req.status === "rejected" && req.rejection_reason && (
        <div className="mt-5 rounded-2xl border border-roseMuted-100 bg-roseMuted-50/90 p-5 text-sm text-roseMuted-700">
          <p className="font-medium">This request could not be approved</p>
          <p className="mt-1 text-sm">{req.rejection_reason}</p>
        </div>
      )}

      {/* Issued document card */}
      {req.issued_document && (
        <div className="mt-5 flex flex-col justify-between gap-4 rounded-2xl border border-sage-300 bg-sage-50/90 p-5 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-6 w-6 shrink-0 text-sage-700" />
            <div>
              <p className="text-sm font-semibold text-charcoal">Your document is ready to download</p>
              <p className="mt-0.5 text-xs text-inkMuted">
                {req.issued_document.document_reference_number} · Verification ID:{" "}
                <span className="font-medium text-charcoal">{req.issued_document.verification_code}</span>
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to={`/verify/${req.issued_document.verification_code}`} className="btn-secondary text-xs">
              Verification page
            </Link>
            <button
              onClick={() =>
                downloadAuthorizedFile(
                  `/requests/${req.id}/issued-document/download`,
                  `${req.issued_document!.document_reference_number}.pdf`
                ).catch((err) => notify(err.message, "error"))
              }
              className="btn-primary text-xs"
            >
              <Download className="h-3.5 w-3.5" /> Download PDF
            </button>
          </div>
        </div>
      )}

      {/* Correction request panel */}
      {req.status === "awaiting_student_action" && (
        <form onSubmit={handleResubmit} className="glass-card mt-5 rounded-3xl border-sand-300 bg-sand-50/80 p-6">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-sand-700" />
            <div>
              <h2 className="text-base font-semibold text-charcoal">Additional information is required</h2>
              <p className="mt-1 text-sm text-charcoal/85">{req.correction_notes}</p>
            </div>
          </div>

          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            {req.form_fields
              .filter(
                (f) =>
                  req.correction_requested_fields.length === 0 ||
                  req.correction_requested_fields.includes(f.field_key)
              )
              .map((f) => (
                <div key={f.id} className={f.field_type === "textarea" ? "sm:col-span-2" : ""}>
                  <label className="mb-1 block text-xs font-medium text-charcoal">{f.label}</label>
                  {f.field_type === "textarea" ? (
                    <textarea
                      rows={3}
                      className="input-field"
                      value={correctionEdits[f.field_key] ?? req.field_values[f.field_key] ?? ""}
                      onChange={(e) => setCorrectionEdits({ ...correctionEdits, [f.field_key]: e.target.value })}
                    />
                  ) : (
                    <input
                      className="input-field"
                      value={correctionEdits[f.field_key] ?? req.field_values[f.field_key] ?? ""}
                      onChange={(e) => setCorrectionEdits({ ...correctionEdits, [f.field_key]: e.target.value })}
                    />
                  )}
                </div>
              ))}
          </div>

          <div className="mt-5 flex justify-end">
            <button type="submit" disabled={busy} className="btn-primary">
              <Send className="h-4 w-4" /> Submit updated details
            </button>
          </div>
        </form>
      )}

      {/* Main two-column layout: Approval Journey + Submitted Details */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="glass-card rounded-3xl p-6 sm:p-8 lg:col-span-7">
          <h2 className="font-serif text-xl font-medium text-charcoal">Approval journey</h2>
          <p className="mt-1 text-xs text-inkMuted">Live status across every designated office in your workflow.</p>
          <div className="mt-6">
            {req.approval_assignments.length === 0 ? (
              <p className="text-sm text-inkMuted">
                Your approval journey will appear here once you submit this draft.
              </p>
            ) : (
              <ApprovalTimeline
                assignments={req.approval_assignments}
                submittedAt={req.submitted_at}
                showReviewerNames={false}
                showInternalNotes={false}
              />
            )}
          </div>
        </div>

        <div className="space-y-5 lg:col-span-5">
          <div className="glass-card rounded-3xl p-6">
            <h3 className="font-serif text-lg font-medium text-charcoal">Application details</h3>
            <dl className="mt-4 space-y-3 text-sm">
              <div>
                <dt className="text-xs text-inkMuted">Purpose summary</dt>
                <dd className="mt-0.5 text-charcoal">{req.purpose_summary || "—"}</dd>
              </div>
              {req.form_fields.map((f) => (
                <div key={f.id}>
                  <dt className="text-xs text-inkMuted">{f.label}</dt>
                  <dd className="mt-0.5 text-charcoal">{req.field_values[f.field_key] || "—"}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="glass-card rounded-3xl p-6">
            <h3 className="font-serif text-lg font-medium text-charcoal">Supporting documents</h3>
            {req.uploaded_documents.length === 0 ? (
              <p className="mt-3 text-xs text-inkMuted">No supporting files attached.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {req.uploaded_documents.map((doc) => (
                  <li key={doc.id} className="flex items-center justify-between gap-2 rounded-xl border border-sage-700/10 bg-white/70 px-3 py-2 text-xs">
                    <span className="flex items-center gap-2 truncate text-charcoal">
                      <FileText className="h-4 w-4 shrink-0 text-sage-700" />
                      <span className="truncate">{doc.original_filename}</span>
                    </span>
                    <button
                      onClick={() =>
                        downloadAuthorizedFile(`/requests/${req.id}/documents/${doc.id}/download`, doc.original_filename)
                          .catch((err) => notify(err.message, "error"))
                      }
                      className="font-medium text-sage-700 hover:underline shrink-0"
                    >
                      Download
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      {/* Withdraw confirmation modal */}
      <Modal
        open={withdrawOpen}
        onClose={() => setWithdrawOpen(false)}
        title="Withdraw this request?"
        description="Withdrawn requests stop moving through approvals. You can always start a new request later."
      >
        <textarea
          rows={3}
          className="input-field"
          placeholder="Optional reason for withdrawing"
          value={withdrawReason}
          onChange={(e) => setWithdrawReason(e.target.value)}
        />
        <div className="mt-5 flex justify-end gap-2">
          <button onClick={() => setWithdrawOpen(false)} className="btn-secondary">Cancel</button>
          <button
            onClick={handleWithdraw}
            disabled={busy}
            className="rounded-xl bg-roseMuted-600 px-4 py-2 text-sm font-medium text-white hover:bg-roseMuted-700"
          >
            Confirm withdrawal
          </button>
        </div>
      </Modal>

      {/* Request assistance modal */}
      <Modal
        open={escalateOpen}
        onClose={() => setEscalateOpen(false)}
        title="Request assistance"
        description="Need help with an approaching deadline? Your note will be sent to the department authority without bypassing any required approval."
      >
        <textarea
          rows={3}
          className="input-field"
          placeholder="Please explain why you need assistance or escalation…"
          value={escalateReason}
          onChange={(e) => setEscalateReason(e.target.value)}
        />
        <div className="mt-5 flex justify-end gap-2">
          <button onClick={() => setEscalateOpen(false)} className="btn-secondary">Cancel</button>
          <button onClick={handleEscalate} disabled={busy} className="btn-primary">Send request</button>
        </div>
      </Modal>
    </AppShell>
  );
}
