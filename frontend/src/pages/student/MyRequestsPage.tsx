import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, FilePlus2, Search } from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { EmptyStateArt } from "../../components/ui/CampusIllustrations";
import { SkeletonCard, StatusBadge } from "../../components/ui/Primitives";
import { api } from "../../services/api";
import type { RequestListItem } from "../../types";
import { formatDate, ServiceIcon } from "../../utils/helpers";

const STATUS_TABS = [
  { key: "", label: "All" },
  { key: "draft", label: "Drafts" },
  { key: "awaiting_student_action", label: "Action needed" },
  { key: "awaiting_approval", label: "In review" },
  { key: "escalated", label: "Escalated" },
  { key: "document_ready", label: "Ready" },
];

export function MyRequestsPage() {
  const [params] = useSearchParams();
  const [status, setStatus] = useState(params.get("status") || "");
  const [search, setSearch] = useState("");

  const { data: requests = [], isLoading, isError, refetch } = useQuery({
    queryKey: ["requests", "mine", status, search],
    queryFn: () => {
      const qs = new URLSearchParams({ scope: "mine" });
      if (status) qs.set("status", status);
      if (search.trim()) qs.set("search", search.trim());
      return api.get<RequestListItem[]>(`/requests?${qs.toString()}`);
    },
  });

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal">My requests</h1>
          <p className="mt-1 text-sm text-inkMuted">Track every draft, active application, and past decision.</p>
        </div>
        <Link to="/student/new-request" className="btn-primary self-start sm:self-auto">
          <FilePlus2 className="h-4 w-4" /> New request
        </Link>
      </div>

      <div className="glass-card mt-6 flex flex-col gap-3 rounded-2xl p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-inkMuted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by document type or reference ID…"
            className="input-field pl-10"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {STATUS_TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setStatus(t.key)}
              className={`rounded-xl px-3 py-1.5 text-xs font-medium transition-colors ${
                status === t.key ? "bg-sage-700 text-white" : "bg-white/70 text-inkMuted hover:text-charcoal"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-6 space-y-3">
        {isLoading ? (
          <>
            <SkeletonCard rows={2} />
            <SkeletonCard rows={2} />
          </>
        ) : isError ? (
          <div className="glass-card rounded-2xl p-8 text-center">
            <p className="text-sm font-medium text-charcoal">We couldn’t load your requests.</p>
            <button onClick={() => refetch()} className="btn-secondary mt-4 text-xs">Try again</button>
          </div>
        ) : requests.length === 0 ? (
          <div className="glass-card rounded-3xl p-10 text-center">
            <EmptyStateArt />
            <h2 className="mt-2 font-serif text-xl font-medium text-charcoal">No matching requests</h2>
            <p className="mt-1 text-sm text-inkMuted">
              {status || search ? "Try clearing your filter to view all applications." : "You’re all caught up! Start a new request whenever you need a campus document."}
            </p>
          </div>
        ) : (
          requests.map((req) => (
            <Link
              key={req.id}
              to={`/student/requests/${req.id}`}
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
                  </div>
                  <p className="mt-0.5 text-xs text-inkMuted">{req.purpose_summary || "Draft application"}</p>
                  <p className="mt-1 text-xs text-inkMuted">
                    {req.current_office_label || "Not submitted yet"} · Updated {formatDate(req.updated_at)}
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
    </AppShell>
  );
}
