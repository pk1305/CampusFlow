import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  FileEdit,
  FileCheck,
  RotateCcw,
  Send,
  XCircle,
  Ban,
} from "lucide-react";

interface StatusConfig {
  label: string;
  classes: string;
  icon: React.ComponentType<{ className?: string }>;
}

const STATUS_MAP: Record<string, StatusConfig> = {
  draft: {
    label: "Draft",
    classes: "bg-ivory text-inkMuted border-sage-700/15",
    icon: FileEdit,
  },
  submitted: {
    label: "Submitted",
    classes: "bg-mist-50 text-mist-600 border-mist-200",
    icon: Send,
  },
  under_review: {
    label: "Under review",
    classes: "bg-mist-50 text-mist-600 border-mist-200",
    icon: Eye,
  },
  in_review: {
    label: "Under review",
    classes: "bg-mist-50 text-mist-600 border-mist-200",
    icon: Eye,
  },
  awaiting_approval: {
    label: "Awaiting approval",
    classes: "bg-amberMuted-50 text-amberMuted-700 border-amberMuted-100",
    icon: Clock,
  },
  pending: {
    label: "Pending review",
    classes: "bg-amberMuted-50 text-amberMuted-700 border-amberMuted-100",
    icon: Clock,
  },
  awaiting_student_action: {
    label: "Action needed",
    classes: "bg-sand-50 text-sand-700 border-sand-200",
    icon: AlertTriangle,
  },
  changes_requested: {
    label: "Changes requested",
    classes: "bg-sand-50 text-sand-700 border-sand-200",
    icon: RotateCcw,
  },
  resubmitted: {
    label: "Resubmitted",
    classes: "bg-mist-50 text-mist-600 border-mist-200",
    icon: RotateCcw,
  },
  escalated: {
    label: "Escalated",
    classes: "bg-roseMuted-50 text-roseMuted-700 border-roseMuted-100",
    icon: AlertTriangle,
  },
  approved: {
    label: "Approved",
    classes: "bg-sage-50 text-sage-700 border-sage-200",
    icon: CheckCircle2,
  },
  rejected: {
    label: "Rejected",
    classes: "bg-roseMuted-50 text-roseMuted-700 border-roseMuted-100",
    icon: XCircle,
  },
  document_processing: {
    label: "Preparing document",
    classes: "bg-mist-50 text-mist-600 border-mist-200",
    icon: Clock,
  },
  document_ready: {
    label: "Document ready",
    classes: "bg-sage-100 text-sage-800 border-sage-300",
    icon: FileCheck,
  },
  completed: {
    label: "Completed",
    classes: "bg-sage-100 text-sage-800 border-sage-300",
    icon: CheckCircle2,
  },
  withdrawn: {
    label: "Withdrawn",
    classes: "bg-ivory text-inkMuted border-sage-700/15",
    icon: Ban,
  },
  upcoming: {
    label: "Upcoming",
    classes: "bg-white/70 text-inkMuted border-sage-700/10",
    icon: Clock,
  },
  skipped: {
    label: "Not required",
    classes: "bg-ivory/70 text-inkMuted border-sage-700/10",
    icon: Ban,
  },
};

export function StatusBadge({ status, className = "" }: { status: string; className?: string }) {
  const cfg = STATUS_MAP[status] || {
    label: status.replace(/_/g, " "),
    classes: "bg-ivory text-inkMuted border-sage-700/15",
    icon: Clock,
  };
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium whitespace-nowrap ${cfg.classes} ${className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function SkeletonCard({ rows = 3 }: { rows?: number }) {
  return (
    <div className="glass-card animate-pulse rounded-2xl p-6">
      <div className="h-4 w-1/3 rounded-full bg-sage-200/70" />
      <div className="mt-4 space-y-2.5">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-3 rounded-full bg-sage-100/90" style={{ width: `${90 - i * 14}%` }} />
        ))}
      </div>
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-charcoal/25 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="glass-card w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-3xl p-6 shadow-glass-hover">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="font-serif text-xl font-medium text-charcoal">{title}</h3>
            {description && <p className="mt-1 text-sm text-inkMuted">{description}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-xl p-1.5 text-inkMuted transition-colors hover:bg-sage-200/40 hover:text-charcoal"
            aria-label="Close modal"
          >
            ✕
          </button>
        </div>
        <div className="mt-5">{children}</div>
      </div>
    </div>
  );
}

export function BrandLogo({ to = "/", compact = false }: { to?: string; compact?: boolean }) {
  return (
    <a href={to} className="inline-flex items-center gap-2.5 group focus:outline-none">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sage-700 text-white shadow-soft transition-transform duration-200 group-hover:scale-[1.03]">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path d="M4 19V8l8-4 8 4v11" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M9 19v-5a3 3 0 0 1 6 0v5" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M8 10h8" strokeLinecap="round" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="font-serif text-lg font-medium tracking-tight text-charcoal">CampusFlow</div>
          <div className="text-[11px] text-inkMuted">Your campus, simplified</div>
        </div>
      )}
    </a>
  );
}
