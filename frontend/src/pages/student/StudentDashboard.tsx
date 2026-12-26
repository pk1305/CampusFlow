import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, FilePlus2, ChevronRight, AlertTriangle } from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { EmptyStateArt } from "../../components/ui/CampusIllustrations";
import { SkeletonCard, StatusBadge } from "../../components/ui/Primitives";
import { useAuth } from "../../contexts/AuthContext";
import { api } from "../../services/api";
import type { DocumentType, IssuedDocument, RequestListItem } from "../../types";
import { formatDate, greetingForHour, ServiceIcon } from "../../utils/helpers";

export function StudentDashboard() {
  const { user } = useAuth();

  const { data: requests = [], isLoading: loadingReqs, isError } = useQuery({
    queryKey: ["requests", "mine"],
    queryFn: () => api.get<RequestListItem[]>("/requests?scope=mine"),
  });

  const { data: services = [] } = useQuery({
    queryKey: ["services-popular"],
    queryFn: () => api.get<DocumentType[]>("/document-types?popular_only=true"),
  });

  const { data: docs = [] } = useQuery({
    queryKey: ["issued-documents", "mine"],
    queryFn: () => api.get<IssuedDocument[]>("/issued-documents/mine"),
  });

  const activeCount = requests.filter((r) =>
    ["submitted", "under_review", "awaiting_approval", "resubmitted", "escalated", "document_processing"].includes(r.status)
  ).length;
  const actionCount = requests.filter((r) => r.status === "awaiting_student_action").length;
  const approvedCount = docs.length;
  const completedCount = requests.filter((r) => ["document_ready", "completed"].includes(r.status)).length;

  const recent = requests.slice(0, 5);

  return (
    <AppShell>
      {/* Welcome header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal sm:text-4xl">
            {greetingForHour(user?.full_name)}
          </h1>
          <p className="mt-1.5 text-sm text-inkMuted">
            Here’s what’s happening with your campus requests today.
          </p>
        </div>
        <Link to="/student/new-request" className="btn-primary shrink-0 self-start sm:self-auto">
          <FilePlus2 className="h-4 w-4" /> New request
        </Link>
      </div>

      {/* Action-needed gentle notice */}
      {actionCount > 0 && (
        <div className="mt-6 flex flex-col justify-between gap-3 rounded-2xl border border-sand-200 bg-sand-50/90 px-5 py-4 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-sand-700" />
            <div>
              <p className="text-sm font-medium text-charcoal">
                {actionCount === 1
                  ? "One request needs a quick update from you."
                  : `${actionCount} requests need a quick update from you.`}
              </p>
              <p className="text-xs text-inkMuted">Add the requested details so your approval can continue right away.</p>
            </div>
          </div>
          <Link to="/student/requests?status=awaiting_student_action" className="btn-secondary shrink-0 text-xs">
            Review now <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      )}

      {/* Four compact overview cards */}
      <div className="mt-7 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Active requests", value: activeCount, tone: "bg-mist-50/80 border-mist-200/70", text: "text-mist-600" },
          { label: "Awaiting your action", value: actionCount, tone: "bg-sand-50/80 border-sand-200/70", text: "text-sand-700" },
          { label: "Approved documents", value: approvedCount, tone: "bg-sage-50/85 border-sage-200/80", text: "text-sage-700" },
          { label: "Completed requests", value: completedCount, tone: "bg-white/75 border-sage-700/10", text: "text-charcoal" },
        ].map((card) => (
          <div key={card.label} className={`rounded-2xl border p-5 backdrop-blur-md shadow-soft ${card.tone}`}>
            <div className={`text-3xl font-medium ${card.text}`}>{loadingReqs ? "–" : card.value}</div>
            <div className="mt-1 text-xs font-medium text-inkMuted">{card.label}</div>
          </div>
        ))}
      </div>

      {/* Quick services */}
      <section className="mt-10">
        <div className="flex items-center justify-between">
          <h2 className="font-serif text-xl font-medium text-charcoal">Quick services</h2>
          <Link to="/student/new-request" className="text-xs font-medium text-sage-700 hover:underline">
            Browse all services →
          </Link>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {services.slice(0, 3).map((svc) => (
            <Link
              key={svc.id}
              to={`/student/new-request?service=${svc.id}`}
              className="glass-card group flex flex-col justify-between rounded-2xl p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-glass-hover"
            >
              <div>
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sage-100 text-sage-700 transition-colors group-hover:bg-sage-700 group-hover:text-white">
                  <ServiceIcon name={svc.icon_name} className="h-5 w-5" />
                </div>
                <h3 className="mt-3.5 text-sm font-semibold text-charcoal">{svc.name}</h3>
                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-inkMuted">{svc.short_description}</p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-sage-700/10 pt-3 text-xs">
                <span className="inline-flex items-center gap-1 text-inkMuted">
                  <Clock className="h-3.5 w-3.5" /> ~{svc.estimated_days} working days
                </span>
                <span className="font-medium text-sage-700">Start →</span>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Recent requests */}
      <section className="mt-10">
        <div className="flex items-center justify-between">
          <h2 className="font-serif text-xl font-medium text-charcoal">Recent requests</h2>
          <Link to="/student/requests" className="text-xs font-medium text-sage-700 hover:underline">
            View all requests →
          </Link>
        </div>

        <div className="mt-4">
          {loadingReqs ? (
            <div className="space-y-3">
              <SkeletonCard rows={2} />
              <SkeletonCard rows={2} />
            </div>
          ) : isError ? (
            <div className="glass-card rounded-2xl p-8 text-center">
              <p className="text-sm font-medium text-charcoal">We couldn’t load your requests.</p>
              <p className="mt-1 text-xs text-inkMuted">Please check your connection and try again.</p>
            </div>
          ) : recent.length === 0 ? (
            <div className="glass-card rounded-3xl p-10 text-center">
              <EmptyStateArt />
              <h3 className="mt-2 font-serif text-xl font-medium text-charcoal">You’re all caught up!</h3>
              <p className="mt-1 text-sm text-inkMuted">Start a new request whenever you need a campus document.</p>
              <Link to="/student/new-request" className="btn-primary mt-5">
                Start a request
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {recent.map((req) => (
                <Link
                  key={req.id}
                  to={`/student/requests/${req.id}`}
                  className="glass-card flex flex-col justify-between gap-4 rounded-2xl p-5 transition-all duration-150 hover:shadow-glass-hover sm:flex-row sm:items-center"
                >
                  <div className="flex items-start gap-3.5">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                      <ServiceIcon name={req.document_type_icon} className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-charcoal">{req.document_type_name}</h3>
                        <span className="text-xs text-inkMuted">{req.reference_number}</span>
                      </div>
                      <p className="mt-0.5 text-xs text-inkMuted">
                        {req.current_office_label || "Draft"} · Submitted {formatDate(req.submitted_at || req.updated_at)}
                      </p>
                      {req.estimated_completion_date && req.status !== "draft" && (
                        <p className="mt-0.5 text-xs text-inkMuted">
                          Expected update by {formatDate(req.estimated_completion_date)}
                        </p>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-3 sm:justify-end">
                    <StatusBadge status={req.status} />
                    <ChevronRight className="h-4 w-4 text-inkMuted" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </section>
    </AppShell>
  );
}
