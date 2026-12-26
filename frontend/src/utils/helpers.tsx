import React from "react";
import {
  BookOpenCheck,
  Briefcase,
  Building2,
  CalendarCheck,
  ClipboardEdit,
  FileCheck2,
  FileText,
  FolderPlus,
  GraduationCap,
  Home,
  Lightbulb,
  Mail,
  Receipt,
  ScrollText,
  SunMedium,
} from "lucide-react";

const ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {
  GraduationCap,
  Briefcase,
  CalendarCheck,
  FileCheck2,
  Lightbulb,
  Building2,
  ClipboardEdit,
  SunMedium,
  Mail,
  Receipt,
  ScrollText,
  Home,
  BookOpenCheck,
  FolderPlus,
  FileText,
};

export function ServiceIcon({ name, className = "h-5 w-5" }: { name?: string; className?: string }) {
  const Icon = (name && ICON_MAP[name]) || FileText;
  return <Icon className={className} />;
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function greetingForHour(name?: string): string {
  const hour = new Date().getHours();
  const salutation = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const first = name ? name.split(" ")[0] : "";
  return first ? `${salutation}, ${first}.` : `${salutation}.`;
}
