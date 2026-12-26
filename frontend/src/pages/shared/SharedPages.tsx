import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, Save, User as UserIcon } from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { EmptyStateArt } from "../../components/ui/CampusIllustrations";
import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../contexts/ToastContext";
import { api } from "../../services/api";
import type { NotificationItem } from "../../types";
import { formatDateTime } from "../../utils/helpers";

export function NotificationsPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data: items = [], isLoading } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<NotificationItem[]>("/notifications"),
  });

  const markRead = async (id: string) => {
    await api.patch(`/notifications/${id}/read`);
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const markAll = async () => {
    await api.post("/notifications/read-all");
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    notify("All notifications marked as read.");
  };

  const requestLink = (reqId: string) =>
    user?.primary_role === "student" ? `/student/requests/${reqId}` : `/faculty/review/${reqId}`;

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal">Notifications</h1>
          <p className="mt-1 text-sm text-inkMuted">Gentle updates on your requests, deadlines, and documents.</p>
        </div>
        {items.some((i) => !i.is_read) && (
          <button onClick={markAll} className="btn-secondary self-start text-xs sm:self-auto">
            <CheckCheck className="h-4 w-4" /> Mark all as read
          </button>
        )}
      </div>

      <div className="mt-6 space-y-3">
        {isLoading ? (
          <p className="text-sm text-inkMuted">Loading updates…</p>
        ) : items.length === 0 ? (
          <div className="glass-card rounded-3xl p-10 text-center">
            <EmptyStateArt />
            <h2 className="mt-2 font-serif text-xl font-medium text-charcoal">All quiet here</h2>
            <p className="mt-1 text-sm text-inkMuted">New updates on your campus requests will appear here.</p>
          </div>
        ) : (
          items.map((n) => (
            <div
              key={n.id}
              className={`glass-card flex flex-col justify-between gap-3 rounded-2xl p-5 sm:flex-row sm:items-center ${
                !n.is_read ? "border-sage-300 bg-white/90" : "opacity-85"
              }`}
            >
              <div className="flex items-start gap-3">
                <div className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${!n.is_read ? "bg-sage-100 text-sage-700" : "bg-ivory text-inkMuted"}`}>
                  <Bell className="h-4 w-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium text-charcoal">{n.title}</p>
                    {!n.is_read && <span className="h-2 w-2 rounded-full bg-sage-700" aria-label="Unread" />}
                  </div>
                  <p className="mt-0.5 text-xs leading-relaxed text-inkMuted">{n.message}</p>
                  <p className="mt-1 text-[11px] text-inkMuted/80">{formatDateTime(n.created_at)}</p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {!n.is_read && (
                  <button onClick={() => markRead(n.id)} className="btn-ghost text-xs">
                    Mark read
                  </button>
                )}
                {n.request_id && (
                  <Link to={requestLink(n.request_id)} className="btn-secondary text-xs">
                    Open
                  </Link>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const { notify } = useToast();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [hostelName, setHostelName] = useState(user?.student_profile?.hostel_name || "");
  const [emailEnabled, setEmailEnabled] = useState(user?.notification_preferences?.email_enabled ?? true);
  const [deadlineReminders, setDeadlineReminders] = useState(user?.notification_preferences?.deadline_reminders ?? true);
  const [saving, setSaving] = useState(false);

  const onSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch("/auth/me", {
        full_name: fullName,
        phone,
        hostel_name: hostelName || undefined,
        notification_preferences: {
          email_enabled: emailEnabled,
          in_app_enabled: true,
          deadline_reminders: deadlineReminders,
        },
      });
      await refreshUser();
      notify("Profile preferences updated.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not update profile.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-3xl">
        <h1 className="font-serif text-3xl font-medium text-charcoal">Profile & preferences</h1>
        <p className="mt-1 text-sm text-inkMuted">Your institutional details automatically pre-fill new requests.</p>

        <form onSubmit={onSave} className="glass-card mt-6 space-y-6 rounded-3xl p-6 sm:p-8">
          <div className="flex items-center gap-3 border-b border-sage-700/10 pb-5">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
              <UserIcon className="h-6 w-6" />
            </div>
            <div>
              <div className="text-base font-semibold text-charcoal">{user?.full_name}</div>
              <div className="text-xs text-inkMuted">{user?.email}</div>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-charcoal">Full name</label>
              <input className="input-field" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-charcoal">Phone number</label>
              <input className="input-field" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            {user?.student_profile && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Registration number</label>
                  <input className="input-field" disabled value={user.student_profile.registration_number} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Department</label>
                  <input className="input-field" disabled value={user.student_profile.department_name || ""} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Degree programme</label>
                  <input className="input-field" disabled value={`${user.student_profile.degree_programme} · Year ${user.student_profile.year}, Sem ${user.student_profile.semester}`} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Hostel residence</label>
                  <input className="input-field" value={hostelName} onChange={(e) => setHostelName(e.target.value)} />
                </div>
              </>
            )}
            {user?.faculty_profile && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Employee ID</label>
                  <input className="input-field" disabled value={user.faculty_profile.employee_id} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Designation</label>
                  <input className="input-field" disabled value={user.faculty_profile.designation} />
                </div>
              </>
            )}
          </div>

          <div className="space-y-3 border-t border-sage-700/10 pt-5">
            <h2 className="text-sm font-semibold text-charcoal">Notification preferences</h2>
            <label className="flex items-center gap-2.5 text-sm text-charcoal">
              <input type="checkbox" checked={emailEnabled} onChange={(e) => setEmailEnabled(e.target.checked)} className="h-4 w-4 rounded accent-sage-700" />
              Email updates when a request moves or needs attention
            </label>
            <label className="flex items-center gap-2.5 text-sm text-charcoal">
              <input type="checkbox" checked={deadlineReminders} onChange={(e) => setDeadlineReminders(e.target.checked)} className="h-4 w-4 rounded accent-sage-700" />
              Gentle reminders for approaching review deadlines
            </label>
          </div>

          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="btn-primary">
              <Save className="h-4 w-4" /> Save changes
            </button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}
