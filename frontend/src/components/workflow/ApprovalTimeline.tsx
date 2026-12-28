import React from "react";
import { Check, Clock, AlertTriangle, RotateCcw, Forward, X, Minus } from "lucide-react";
import type { ApprovalAssignment } from "../../types";
import { formatDateTime } from "../../utils/helpers";
import { StatusBadge } from "../ui/Primitives";

export function ApprovalTimeline({
  assignments,
  submittedAt,
  showReviewerNames = true,
  showInternalNotes = false,
}: {
  assignments: ApprovalAssignment[];
  submittedAt?: string | null;
  showReviewerNames?: boolean;
  showInternalNotes?: boolean;
}) {
  const sorted = [...assignments].sort((a, b) => a.stage_order - b.stage_order);

  const circleForStatus = (st: string, hasMismatch: boolean) => {
    if (hasMismatch) {
      return { bg: "bg-amberMuted-100 text-amberMuted-700 border-amberMuted-100 ring-4 ring-amberMuted-50", icon: AlertTriangle };
    }
    switch (st) {
      case "approved":
        return { bg: "bg-sage-700 text-white border-sage-700", icon: Check };
      case "pending":
      case "in_review":
        return { bg: "bg-mist-100 text-mist-600 border-mist-200 ring-4 ring-mist-50", icon: Clock };
      case "changes_requested":
        return { bg: "bg-sand-200 text-sand-700 border-sand-300 ring-4 ring-sand-50", icon: RotateCcw };
      case "escalated":
        return { bg: "bg-roseMuted-100 text-roseMuted-700 border-roseMuted-100 ring-4 ring-roseMuted-50", icon: AlertTriangle };
      case "rejected":
        return { bg: "bg-roseMuted-600 text-white border-roseMuted-600", icon: X };
      case "skipped":
        return { bg: "bg-ivory text-inkMuted border-sage-700/15", icon: Minus };
      default:
        return { bg: "bg-white text-inkMuted/70 border-sage-700/15", icon: Clock };
    }
  };

  const actionVerb = (decision: string) => {
    switch (decision) {
      case "approved":
        return "Approved by";
      case "rejected":
        return "Rejected by";
      case "changes_requested":
        return "Changes requested by";
      case "reassigned":
        return "Reassigned by";
      default:
        return "Updated by";
    }
  };

  return (
    <div className="relative space-y-1">
      {/* Initial submission step */}
      <div className="relative flex gap-4 pb-6">
        <div className="relative flex flex-col items-center">
          <div className="flex h-8 w-8 items-center justify-center rounded-full border border-sage-700 bg-sage-700 text-white">
            <Check className="h-4 w-4" />
          </div>
          {sorted.length > 0 && <div className="mt-1.5 h-full w-px bg-sage-200" />}
        </div>
        <div className="flex-1 pt-0.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-medium text-charcoal">Application submitted</p>
            <StatusBadge status="completed" />
          </div>
          {submittedAt && (
            <p className="mt-1 text-xs text-inkMuted">{formatDateTime(submittedAt)}</p>
          )}
        </div>
      </div>

      {/* Dynamic workflow stages */}
      {sorted.map((stage, idx) => {
        const isLast = idx === sorted.length - 1;
        const latestDecision = stage.decisions[0];
        const hasMismatch = Boolean(latestDecision?.is_mismatched);
        const { bg, icon: Icon } = circleForStatus(stage.status, hasMismatch);
        const assignedLabel = stage.assigned_user_name || latestDecision?.assigned_user_name || null;

        return (
          <div key={stage.id} className="relative flex gap-4 pb-6 last:pb-0">
            <div className="relative flex flex-col items-center">
              <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border ${bg}`}>
                <Icon className="h-4 w-4" />
              </div>
              {!isLast && (
                <div
                  className={`mt-1.5 h-full w-px ${
                    stage.status === "approved" && !hasMismatch ? "bg-sage-400" : "bg-sage-200/80"
                  }`}
                />
              )}
            </div>
            <div className="flex-1 pt-0.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-charcoal">{stage.stage_name}</p>
                  <p className="text-xs text-inkMuted">{stage.office_label}</p>
                </div>
                {hasMismatch ? (
                  <span className="inline-flex items-center gap-1 rounded-full border border-amberMuted-100 bg-amberMuted-50 px-2.5 py-1 text-xs font-medium text-amberMuted-700">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    <span>Needs review</span>
                  </span>
                ) : (
                  <StatusBadge status={stage.status} />
                )}
              </div>

              {/* Clearly separated identity metadata */}
              {showReviewerNames && (
                <dl className="mt-2.5 space-y-1 rounded-xl border border-sage-700/10 bg-white/75 px-3 py-2.5 text-xs">
                  {assignedLabel && (
                    <div className="flex flex-wrap gap-1">
                      <dt className="text-inkMuted">Assigned to:</dt>
                      <dd className="font-medium text-charcoal">{assignedLabel}</dd>
                    </div>
                  )}
                  {latestDecision && latestDecision.decided_by_name && (
                    <>
                      <div className="flex flex-wrap gap-1">
                        <dt className="text-inkMuted">{actionVerb(latestDecision.decision)}:</dt>
                        <dd className="font-medium text-charcoal">{latestDecision.decided_by_name}</dd>
                      </div>
                      {latestDecision.decided_by_role && (
                        <div className="flex flex-wrap gap-1">
                          <dt className="text-inkMuted">Role:</dt>
                          <dd className="text-charcoal">{latestDecision.decided_by_role}</dd>
                        </div>
                      )}
                    </>
                  )}
                  {!latestDecision && stage.required_role_label && (
                    <div className="flex flex-wrap gap-1">
                      <dt className="text-inkMuted">Required role:</dt>
                      <dd className="text-charcoal">{stage.required_role_label}</dd>
                    </div>
                  )}
                </dl>
              )}

              {(stage.delegated_from_name || latestDecision?.is_delegated) && (
                <div className="mt-2 inline-flex items-center gap-1.5 rounded-xl border border-mist-200 bg-mist-50/80 px-2.5 py-1 text-xs text-mist-600">
                  <Forward className="h-3.5 w-3.5" />
                  <span>
                    {stage.delegated_from_name
                      ? `Performed under authorized delegation (for ${stage.delegated_from_name})`
                      : "Performed under authorized delegation"}
                  </span>
                </div>
              )}

              {hasMismatch && (
                <div className="mt-2 flex items-start gap-1.5 rounded-xl border border-amberMuted-100 bg-amberMuted-50/90 px-3 py-2 text-xs text-amberMuted-700">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>
                    Historical record notice: acting user differs from the assigned approver without a delegation record.
                  </span>
                </div>
              )}

              {stage.student_visible_message && (
                <p className="mt-2 rounded-xl border border-sage-700/10 bg-white/70 px-3 py-2 text-xs leading-relaxed text-charcoal/90">
                  {stage.student_visible_message}
                </p>
              )}

              {stage.due_at && (stage.status === "pending" || stage.status === "in_review" || stage.status === "escalated") && (
                <p className="mt-1.5 text-xs text-inkMuted">
                  Expected update by {formatDateTime(stage.due_at)}
                </p>
              )}

              {stage.decided_at && (
                <p className="mt-1.5 text-xs text-inkMuted">
                  Updated {formatDateTime(stage.decided_at)}
                </p>
              )}

              {showInternalNotes &&
                stage.decisions.some((d) => d.internal_notes) && (
                  <div className="mt-2 space-y-1.5">
                    {stage.decisions
                      .filter((d) => d.internal_notes)
                      .map((d) => (
                        <div
                          key={d.id}
                          className="rounded-xl border border-amberMuted-100 bg-amberMuted-50/80 px-3 py-2 text-xs text-amberMuted-700"
                        >
                          <span className="font-medium">Confidential note ({d.decided_by_name}): </span>
                          {d.internal_notes}
                        </div>
                      ))}
                  </div>
                )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
