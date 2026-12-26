import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Bell,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  FilePlus2,
  FileText,
  FolderOpen,
  HelpCircle,
  Home,
  Inbox,
  LayoutDashboard,
  LogOut,
  Menu,
  Scale,
  Settings,
  ShieldCheck,
  User,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../../contexts/AuthContext";
import { api } from "../../services/api";
import type { NotificationItem } from "../../types";
import { BrandLogo } from "../ui/Primitives";

export function PublicLayout({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  const dashboardHref =
    user?.primary_role === "admin"
      ? "/admin"
      : user?.primary_role === "faculty" || user?.primary_role === "department_authority"
        ? "/faculty"
        : "/student";

  return (
    <div className="min-h-screen flex flex-col">
      <header className="glass-nav sticky top-0 z-40">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sage-700 text-white shadow-soft">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
                <path d="M4 19V8l8-4 8 4v11" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M9 19v-5a3 3 0 0 1 6 0v5" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M8 10h8" strokeLinecap="round" />
              </svg>
            </div>
            <div className="leading-tight">
              <div className="font-serif text-lg font-medium text-charcoal">CampusFlow</div>
              <div className="hidden text-[11px] text-inkMuted sm:block">Your campus, simplified</div>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Main navigation">
            <a href="/#top" className="btn-ghost">Home</a>
            <a href="/#how-it-works" className="btn-ghost">How it works</a>
            <a href="/#services" className="btn-ghost">Available services</a>
            <Link to="/help" className="btn-ghost">Help centre</Link>
            <Link to="/verify" className="btn-ghost">Verify document</Link>
          </nav>

          <div className="hidden items-center gap-2.5 md:flex">
            {user ? (
              <Link to={dashboardHref} className="btn-primary">
                Go to portal <ChevronRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-ghost">Sign in</Link>
                <Link to="/register" className="btn-primary">Get started</Link>
              </>
            )}
          </div>

          <button
            className="rounded-xl p-2 text-charcoal md:hidden hover:bg-sage-200/40"
            onClick={() => setMenuOpen((o) => !o)}
            aria-label="Toggle navigation menu"
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {menuOpen && (
          <div className="border-t border-sage-700/10 bg-white/90 px-4 py-4 backdrop-blur-md md:hidden">
            <div className="flex flex-col gap-1">
              <a href="/#how-it-works" onClick={() => setMenuOpen(false)} className="btn-ghost justify-start">How it works</a>
              <a href="/#services" onClick={() => setMenuOpen(false)} className="btn-ghost justify-start">Available services</a>
              <Link to="/help" onClick={() => setMenuOpen(false)} className="btn-ghost justify-start">Help centre</Link>
              <Link to="/verify" onClick={() => setMenuOpen(false)} className="btn-ghost justify-start">Verify document</Link>
              <div className="mt-2 flex gap-2 border-t border-sage-700/10 pt-3">
                {user ? (
                  <Link to={dashboardHref} className="btn-primary flex-1">Open portal</Link>
                ) : (
                  <>
                    <Link to="/login" className="btn-secondary flex-1">Sign in</Link>
                    <Link to="/register" className="btn-primary flex-1">Get started</Link>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">{children}</main>

      <footer className="mt-20 border-t border-sage-700/10 bg-white/45 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-center">
          <div>
            <div className="font-serif text-lg font-medium text-charcoal">CampusFlow</div>
            <p className="mt-1 text-sm text-inkMuted">
              A calmer way to handle academic documents, permissions, and campus approvals.
            </p>
            <p className="mt-1 text-xs text-inkMuted/80">
              Demo institution: Alderwood University (fictional development environment)
            </p>
          </div>
          <div className="flex flex-wrap gap-5 text-sm text-inkMuted">
            <Link to="/help" className="hover:text-charcoal">Help & support</Link>
            <Link to="/verify" className="hover:text-charcoal">Verify a document</Link>
            <Link to="/login" className="hover:text-charcoal">Sign in</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  end?: boolean;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<NotificationItem[]>("/notifications"),
    refetchInterval: 30000,
    enabled: Boolean(user),
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const role = user?.primary_role || "student";
  const studentNav: NavItem[] = [
    { to: "/student", label: "Home", icon: Home, end: true },
    { to: "/student/new-request", label: "New request", icon: FilePlus2 },
    { to: "/student/requests", label: "My requests", icon: FileText },
    { to: "/student/documents", label: "My documents", icon: FolderOpen },
    { to: "/notifications", label: "Notifications", icon: Bell },
    { to: "/help", label: "Help", icon: HelpCircle },
    { to: "/profile", label: "Profile", icon: User },
  ];

  const facultyNav: NavItem[] = [
    { to: "/faculty", label: "Home", icon: Home, end: true },
    { to: "/faculty/inbox", label: "Review inbox", icon: Inbox },
    { to: "/faculty/availability", label: "Availability", icon: CalendarDays },
    { to: "/notifications", label: "Notifications", icon: Bell },
    ...(role === "department_authority"
      ? [{ to: "/admin/escalations", label: "Escalations", icon: Scale }]
      : []),
    { to: "/profile", label: "Profile", icon: User },
  ];

  const adminNav: NavItem[] = [
    { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
    { to: "/faculty/inbox", label: "Approvals", icon: Inbox },
    { to: "/admin/issuance", label: "Issue documents", icon: CheckCircle2 },
    { to: "/admin/document-types", label: "Services", icon: FileText },
    { to: "/admin/workflows", label: "Workflows", icon: Workflow },
    { to: "/admin/users", label: "Users & depts", icon: Users },
    { to: "/admin/escalations", label: "Escalations", icon: Scale },
    { to: "/admin/holidays", label: "Calendar & templates", icon: Settings },
    { to: "/admin/audit", label: "Audit logs", icon: ShieldCheck },
    { to: "/notifications", label: "Notifications", icon: Bell },
  ];

  const navItems = role === "admin" ? adminNav : role === "student" ? studentNav : facultyNav;
  const mobileItems = navItems.slice(0, 5);

  const handleSignOut = async () => {
    await logout();
    navigate("/login");
  };

  const roleLabel =
    role === "admin"
      ? "Administrative Officer"
      : role === "department_authority"
        ? "Department Authority"
        : role === "faculty"
          ? "Faculty Member"
          : "Student";

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      {/* Desktop minimal sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-sage-700/10 bg-white/55 px-4 py-6 backdrop-blur-md md:flex">
        <div className="px-2">
          <BrandLogo to={navItems[0].to} />
        </div>

        <nav className="mt-8 flex-1 space-y-1" aria-label="Portal navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-150 ${
                    isActive
                      ? "bg-sage-200/75 text-sage-800 shadow-sm"
                      : "text-inkMuted hover:bg-sage-100/60 hover:text-charcoal"
                  }`
                }
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-[18px] w-[18px]" />
                  <span>{item.label}</span>
                </span>
                {item.to === "/notifications" && unreadCount > 0 && (
                  <span className="rounded-full bg-sage-700 px-2 py-0.5 text-[11px] font-medium text-white">
                    {unreadCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="mt-6 rounded-2xl border border-sage-700/10 bg-white/70 p-3.5">
          <div className="truncate text-sm font-medium text-charcoal">{user?.full_name}</div>
          <div className="mt-0.5 text-xs text-inkMuted">{roleLabel}</div>
          <button
            onClick={handleSignOut}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-sage-700/15 px-3 py-1.5 text-xs font-medium text-inkMuted transition-colors hover:bg-roseMuted-50 hover:text-roseMuted-700 hover:border-roseMuted-100"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="glass-nav sticky top-0 z-30 flex items-center justify-between px-4 py-3 md:hidden">
        <BrandLogo to={navItems[0].to} />
        <div className="flex items-center gap-2">
          <Link
            to="/notifications"
            className="relative rounded-xl p-2 text-charcoal hover:bg-sage-200/40"
            aria-label="Notifications"
          >
            <Bell className="h-5 w-5" />
            {unreadCount > 0 && (
              <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-sage-700" />
            )}
          </Link>
          <button
            onClick={handleSignOut}
            className="rounded-xl p-2 text-inkMuted hover:bg-roseMuted-50 hover:text-roseMuted-700"
            aria-label="Sign out"
          >
            <LogOut className="h-5 w-5" />
          </button>
        </div>
      </header>

      {/* Main workspace */}
      <main className="flex-1 px-4 pb-24 pt-6 sm:px-6 md:px-10 md:pb-12 md:pt-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>

      {/* Mobile bottom navigation */}
      <nav
        className="glass-nav fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-sage-700/10 px-2 py-2 md:hidden"
        aria-label="Mobile navigation"
      >
        {mobileItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex flex-col items-center gap-1 rounded-xl px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
                  isActive ? "text-sage-800 bg-sage-200/60" : "text-inkMuted"
                }`
              }
            >
              <Icon className="h-5 w-5" />
              <span className="max-w-[64px] truncate">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
