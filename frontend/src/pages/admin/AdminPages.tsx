import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  FilePlus2,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { Modal, SkeletonCard, StatusBadge } from "../../components/ui/Primitives";
import { useToast } from "../../contexts/ToastContext";
import { api } from "../../services/api";
import type {
  AnalyticsSummary,
  AuditLog,
  Department,
  DocumentTemplate,
  DocumentType,
  Escalation,
  Holiday,
  RequestListItem,
  User,
  Workflow,
  WorkflowStage,
} from "../../types";
import { formatDate, formatDateTime, ServiceIcon } from "../../utils/helpers";

export function AdminDashboard() {
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const { data: analytics, isLoading } = useQuery({
    queryKey: ["admin-analytics"],
    queryFn: () => api.get<AnalyticsSummary>("/admin/analytics"),
  });

  const handleSweep = async () => {
    try {
      const res = await api.post<{ reminders_sent: number; escalations_created: number }>("/admin/run-escalation-sweep");
      queryClient.invalidateQueries({ queryKey: ["admin-analytics"] });
      notify(`SLA check complete: ${res.reminders_sent} reminder(s), ${res.escalations_created} escalation(s).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not run SLA sweep.", "error");
    }
  };

  const s = analytics?.summary;

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal sm:text-4xl">Administration overview</h1>
          <p className="mt-1.5 text-sm text-inkMuted">A calm institutional snapshot across services, offices, and timelines.</p>
        </div>
        <button onClick={handleSweep} className="btn-secondary self-start text-xs sm:self-auto">
          <RefreshCw className="h-3.5 w-3.5" /> Run SLA check
        </button>
      </div>

      {isLoading || !s ? (
        <div className="mt-7"><SkeletonCard rows={4} /></div>
      ) : (
        <>
          <div className="mt-7 grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Pending requests", value: s.pending_requests, tone: "bg-mist-50/85 border-mist-200/70", text: "text-mist-600" },
              { label: "Overdue requests", value: s.overdue_requests, tone: "bg-roseMuted-50/85 border-roseMuted-100", text: "text-roseMuted-700" },
              { label: "Avg. processing days", value: s.avg_processing_days || "—", tone: "bg-sand-50/85 border-sand-200/80", text: "text-sand-700" },
              { label: "Completed / ready", value: s.completed_requests, tone: "bg-sage-50/85 border-sage-200/80", text: "text-sage-700" },
            ].map((card) => (
              <div key={card.label} className={`rounded-2xl border p-5 backdrop-blur-md shadow-soft ${card.tone}`}>
                <div className={`text-3xl font-medium ${card.text}`}>{card.value}</div>
                <div className="mt-1 text-xs font-medium text-inkMuted">{card.label}</div>
              </div>
            ))}
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <div className="glass-card rounded-3xl p-6">
              <h2 className="font-serif text-lg font-medium text-charcoal">Most requested services</h2>
              <div className="mt-4 h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.most_requested_documents} layout="vertical" margin={{ left: 8, right: 16 }}>
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#5B6B64" }} />
                    <YAxis dataKey="name" type="category" width={140} tick={{ fontSize: 11, fill: "#26332E" }} />
                    <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #DCE8DF", fontSize: 12 }} />
                    <Bar dataKey="count" fill="#416354" radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-card rounded-3xl p-6">
              <h2 className="font-serif text-lg font-medium text-charcoal">Current office workload</h2>
              <div className="mt-4 h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.stage_bottlenecks} layout="vertical" margin={{ left: 8, right: 16 }}>
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#5B6B64" }} />
                    <YAxis dataKey="office" type="category" width={140} tick={{ fontSize: 11, fill: "#26332E" }} />
                    <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #E1E9F4", fontSize: 12 }} />
                    <Bar dataKey="count" fill="#7D9CC0" radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {[
              { title: "Issue approved documents", desc: "Generate official PDFs with QR verification IDs.", to: "/admin/issuance" },
              { title: "Configure workflows", desc: "Publish versioned approval hierarchies safely.", to: "/admin/workflows" },
              { title: "Review escalations", desc: `${s.open_escalations} open escalation(s) requiring attention.`, to: "/admin/escalations" },
            ].map((item) => (
              <Link key={item.to} to={item.to} className="glass-card rounded-2xl p-5 transition-all hover:shadow-glass-hover">
                <h3 className="text-sm font-semibold text-charcoal">{item.title}</h3>
                <p className="mt-1 text-xs text-inkMuted">{item.desc}</p>
              </Link>
            ))}
          </div>
        </>
      )}
    </AppShell>
  );
}

export function IssueDocumentsPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: requests = [], isLoading } = useQuery({
    queryKey: ["requests", "all"],
    queryFn: () => api.get<RequestListItem[]>("/requests?scope=all"),
  });

  const [selected, setSelected] = useState<RequestListItem | null>(null);
  const [signatoryName, setSignatoryName] = useState("Priya Kapoor");
  const [signatoryTitle, setSignatoryTitle] = useState("Assistant Registrar, Student Services");
  const [signatureStatus, setSignatureStatus] = useState("system_generated");
  const [issuing, setIssuing] = useState(false);

  const readyToIssue = requests.filter((r) => r.status === "approved" || r.status === "document_processing");
  const alreadyIssued = requests.filter((r) => r.status === "document_ready" || r.status === "completed");

  const handleIssue = async () => {
    if (!selected) return;
    setIssuing(true);
    try {
      await api.post(`/requests/${selected.id}/issue-document`, {
        signatory_name: signatoryName,
        signatory_title: signatoryTitle,
        signature_status: signatureStatus,
      });
      setSelected(null);
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      notify("Official PDF generated and made available to the student.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not generate document.", "error");
    } finally {
      setIssuing(false);
    }
  };

  return (
    <AppShell>
      <h1 className="font-serif text-3xl font-medium text-charcoal">Issue documents</h1>
      <p className="mt-1 text-sm text-inkMuted">Generate final institutional PDF certificates with QR verification once all mandatory approvals are complete.</p>

      <div className="mt-7 space-y-3">
        <h2 className="text-sm font-semibold text-charcoal">Ready for issuance ({readyToIssue.length})</h2>
        {isLoading ? (
          <SkeletonCard rows={2} />
        ) : readyToIssue.length === 0 ? (
          <div className="glass-card rounded-2xl p-6 text-sm text-inkMuted">No approved requests are waiting for PDF generation right now.</div>
        ) : (
          readyToIssue.map((req) => (
            <div key={req.id} className="glass-card flex flex-col justify-between gap-4 rounded-2xl p-5 sm:flex-row sm:items-center">
              <div>
                <p className="text-sm font-semibold text-charcoal">{req.document_type_name} · {req.reference_number}</p>
                <p className="text-xs text-inkMuted">{req.student_name} ({req.department_name}) · {req.purpose_summary}</p>
              </div>
              <button onClick={() => setSelected(req)} className="btn-primary text-xs self-start sm:self-auto">
                <CheckCircle2 className="h-4 w-4" /> Generate & issue PDF
              </button>
            </div>
          ))
        )}
      </div>

      <div className="mt-10 space-y-3">
        <h2 className="text-sm font-semibold text-charcoal">Previously issued ({alreadyIssued.length})</h2>
        {alreadyIssued.map((req) => (
          <div key={req.id} className="glass-card flex items-center justify-between gap-3 rounded-2xl p-4">
            <div>
              <p className="text-sm font-medium text-charcoal">{req.document_type_name} · {req.reference_number}</p>
              <p className="text-xs text-inkMuted">{req.student_name}</p>
            </div>
            <StatusBadge status={req.status} />
          </div>
        ))}
      </div>

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Issue final PDF document"
        description={selected ? `Generating official certificate for ${selected.student_name} (${selected.reference_number}).` : ""}
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Authorized signatory name</label>
            <input className="input-field" value={signatoryName} onChange={(e) => setSignatoryName(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Signatory office / title</label>
            <input className="input-field" value={signatoryTitle} onChange={(e) => setSignatoryTitle(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Signature status</label>
            <select className="input-field" value={signatureStatus} onChange={(e) => setSignatureStatus(e.target.value)}>
              <option value="system_generated">System-generated official record (honest, no fake signature)</option>
              <option value="institutionally_signed">Digitally issued & institutionally signed</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button onClick={() => setSelected(null)} className="btn-secondary">Cancel</button>
            <button onClick={handleIssue} disabled={issuing} className="btn-primary">
              {issuing ? "Generating…" : "Issue PDF"}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
}

export function DocumentTypesPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: types = [] } = useQuery({
    queryKey: ["document-types-admin"],
    queryFn: () => api.get<DocumentType[]>("/document-types?include_inactive=true"),
  });

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    code: "",
    name: "",
    category: "Academic Permissions",
    short_description: "",
    estimated_days: 4,
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/document-types", {
        ...form,
        estimated_days: Number(form.estimated_days),
        form_fields: [
          { field_key: "purpose", label: "Purpose of request", field_type: "textarea", is_required: true, display_order: 1, affects_approval: true },
        ],
      });
      setOpen(false);
      setForm({ code: "", name: "", category: "Academic Permissions", short_description: "", estimated_days: 4 });
      queryClient.invalidateQueries({ queryKey: ["document-types-admin"] });
      queryClient.invalidateQueries({ queryKey: ["document-types"] });
      notify("New document service added without touching code!");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not add document service.", "error");
    }
  };

  const toggleActive = async (id: string) => {
    await api.patch(`/document-types/${id}/toggle-active`);
    queryClient.invalidateQueries({ queryKey: ["document-types-admin"] });
    notify("Service availability updated.");
  };

  return (
    <AppShell>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal">Document services</h1>
          <p className="mt-1 text-sm text-inkMuted">Configure available campus request types without modifying source code.</p>
        </div>
        <button onClick={() => setOpen(true)} className="btn-primary self-start text-xs sm:self-auto">
          <FilePlus2 className="h-4 w-4" /> Add new service
        </button>
      </div>

      <div className="mt-7 grid gap-4 md:grid-cols-2">
        {types.map((dt) => (
          <div key={dt.id} className={`glass-card flex items-start justify-between gap-4 rounded-2xl p-5 ${!dt.is_active ? "opacity-60" : ""}`}>
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                <ServiceIcon name={dt.icon_name} className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-charcoal">{dt.name}</h2>
                <p className="text-xs text-inkMuted">{dt.category} · ~{dt.estimated_days} working days · {dt.workflow_preview.length} stages</p>
                <p className="mt-1 text-xs text-inkMuted">{dt.short_description}</p>
              </div>
            </div>
            <button onClick={() => toggleActive(dt.id)} className="btn-secondary shrink-0 py-1 text-xs">
              {dt.is_active ? "Active" : "Paused"}
            </button>
          </div>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add a document service" description="Creates the request form and default approval workflow automatically.">
        <form onSubmit={handleCreate} className="space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Service code</label>
            <input required className="input-field" placeholder="e.g., library_clearance" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Service name</label>
            <input required className="input-field" placeholder="e.g., Library Clearance Certificate" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Category</label>
            <input required className="input-field" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Short description</label>
            <textarea required rows={2} className="input-field" value={form.short_description} onChange={(e) => setForm({ ...form, short_description: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-charcoal">Estimated working days</label>
            <input type="number" min={1} max={60} className="input-field" value={form.estimated_days} onChange={(e) => setForm({ ...form, estimated_days: Number(e.target.value) })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create service</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}

export function WorkflowsPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: workflows = [] } = useQuery({
    queryKey: ["workflows"],
    queryFn: () => api.get<Workflow[]>("/workflows"),
  });

  const [editing, setEditing] = useState<Workflow | null>(null);
  const [stages, setStages] = useState<WorkflowStage[]>([]);
  const [summary, setSummary] = useState("");

  const startEdit = (wf: Workflow) => {
    setEditing(wf);
    setStages(wf.stages.map((s) => ({ ...s })));
    setSummary("");
  };

  const publishVersion = async () => {
    if (!editing) return;
    try {
      await api.post(`/workflows/${editing.id}/versions`, {
        change_summary: summary || "Updated approval hierarchy",
        stages: stages.map((s, idx) => ({ ...s, stage_order: idx + 1 })),
      });
      setEditing(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      notify("New workflow version published. Existing active requests remain safely on their locked version.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not publish version.", "error");
    }
  };

  return (
    <AppShell>
      <h1 className="font-serif text-3xl font-medium text-charcoal">Approval workflows</h1>
      <p className="mt-1 text-sm text-inkMuted">Edit multi-stage approval hierarchies with full versioning so active applications are never disrupted.</p>

      <div className="mt-7 space-y-4">
        {workflows.map((wf) => (
          <div key={wf.id} className="glass-card rounded-2xl p-6">
            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <div>
                <h2 className="text-base font-semibold text-charcoal">{wf.name}</h2>
                <p className="text-xs text-inkMuted">Active version v{wf.active_version_number} · {wf.stages.length} stage(s)</p>
              </div>
              <button onClick={() => startEdit(wf)} className="btn-secondary text-xs self-start sm:self-auto">
                Publish new version
              </button>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              {wf.stages.map((st, idx) => (
                <React.Fragment key={st.stage_key + idx}>
                  <div className="rounded-xl border border-sage-200 bg-sage-50/70 px-3 py-1.5 text-xs">
                    <span className="font-medium text-charcoal">{st.office_label}</span>
                    <span className="ml-1.5 text-inkMuted">({st.sla_working_days}d)</span>
                  </div>
                  {idx < wf.stages.length - 1 && <span className="text-inkMuted">→</span>}
                </React.Fragment>
              ))}
            </div>
          </div>
        ))}
      </div>

      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={editing ? `Edit ${editing.name}` : ""}
        description={`Publishing creates v${(editing?.active_version_number || 0) + 1}. Existing active applications stay on their original version.`}
      >
        <div className="space-y-3">
          {stages.map((st, i) => (
            <div key={i} className="grid grid-cols-12 gap-2 rounded-xl border border-sage-700/10 bg-ivory/70 p-2.5">
              <input
                className="input-field col-span-5 py-1.5 text-xs"
                value={st.stage_name}
                onChange={(e) => setStages((prev) => prev.map((x, idx) => idx === i ? { ...x, stage_name: e.target.value } : x))}
                placeholder="Stage name"
              />
              <input
                className="input-field col-span-4 py-1.5 text-xs"
                value={st.office_label}
                onChange={(e) => setStages((prev) => prev.map((x, idx) => idx === i ? { ...x, office_label: e.target.value } : x))}
                placeholder="Office label"
              />
              <input
                type="number"
                min={1}
                className="input-field col-span-2 py-1.5 text-xs"
                value={st.sla_working_days}
                onChange={(e) => setStages((prev) => prev.map((x, idx) => idx === i ? { ...x, sla_working_days: Number(e.target.value) } : x))}
              />
              <button
                type="button"
                onClick={() => setStages((prev) => prev.filter((_, idx) => idx !== i))}
                className="col-span-1 flex items-center justify-center text-inkMuted hover:text-roseMuted-600"
                disabled={stages.length <= 1}
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
          <button
            type="button"
            onClick={() =>
              setStages((prev) => [
                ...prev,
                {
                  stage_order: prev.length + 1,
                  stage_key: `stage_${Date.now()}`,
                  stage_name: "Additional Review",
                  office_label: "Department Office",
                  approver_role_type: "hod",
                  is_optional: false,
                  sla_working_days: 2,
                  invalidate_on_edit: true,
                  allow_delegation: true,
                },
              ])
            }
            className="btn-ghost text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add approval stage
          </button>
          <input
            className="input-field text-xs"
            placeholder="Summary of policy change"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-2">
            <button onClick={() => setEditing(null)} className="btn-secondary">Cancel</button>
            <button onClick={publishVersion} className="btn-primary">Publish version</button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
}

export function UsersDepartmentsPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: users = [] } = useQuery({ queryKey: ["admin-users"], queryFn: () => api.get<User[]>("/admin/users") });
  const { data: departments = [] } = useQuery({ queryKey: ["departments"], queryFn: () => api.get<Department[]>("/departments") });

  const toggleUser = async (id: string) => {
    try {
      await api.patch(`/admin/users/${id}/toggle-active`);
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      notify("User account status updated.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not update user.", "error");
    }
  };

  return (
    <AppShell>
      <h1 className="font-serif text-3xl font-medium text-charcoal">Users & departments</h1>
      <p className="mt-1 text-sm text-inkMuted">Manage institutional accounts, roles, and department offices.</p>

      <div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {departments.map((d) => (
          <div key={d.id} className="glass-card rounded-2xl p-5">
            <div className="text-xs font-medium text-sage-700">{d.code}</div>
            <div className="mt-1 text-sm font-semibold text-charcoal">{d.name}</div>
            <div className="mt-1 text-xs text-inkMuted">{d.office_location || "Main Campus"}</div>
          </div>
        ))}
      </div>

      <div className="glass-card mt-8 overflow-x-auto rounded-3xl p-4 sm:p-6">
        <table className="w-full min-w-[600px] text-left text-sm">
          <thead>
            <tr className="border-b border-sage-700/10 text-xs font-medium text-inkMuted">
              <th className="pb-3">Name</th>
              <th className="pb-3">Email</th>
              <th className="pb-3">Role</th>
              <th className="pb-3">Status</th>
              <th className="pb-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-sage-700/5">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-3 font-medium text-charcoal">{u.full_name}</td>
                <td className="py-3 text-xs text-inkMuted">{u.email}</td>
                <td className="py-3 text-xs capitalize text-inkMuted">{u.primary_role.replace(/_/g, " ")}</td>
                <td className="py-3 text-xs">
                  <span className={`rounded-full px-2.5 py-0.5 font-medium ${u.is_active ? "bg-sage-100 text-sage-800" : "bg-roseMuted-50 text-roseMuted-700"}`}>
                    {u.is_active ? "Active" : "Deactivated"}
                  </span>
                </td>
                <td className="py-3 text-right">
                  <button onClick={() => toggleUser(u.id)} className="btn-ghost py-1 text-xs">
                    {u.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}

export function EscalationsPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: escalations = [], isLoading } = useQuery({
    queryKey: ["escalations"],
    queryFn: () => api.get<Escalation[]>("/escalations"),
  });

  const resolve = async (id: string) => {
    await api.patch(`/escalations/${id}/resolve`);
    queryClient.invalidateQueries({ queryKey: ["escalations"] });
    notify("Escalation marked as resolved.");
  };

  return (
    <AppShell>
      <h1 className="font-serif text-3xl font-medium text-charcoal">Escalations</h1>
      <p className="mt-1 text-sm text-inkMuted">Delayed, no-alternate, and student-raised escalations awaiting attention.</p>

      <div className="mt-7 space-y-3">
        {isLoading ? (
          <SkeletonCard rows={2} />
        ) : escalations.length === 0 ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-inkMuted">No escalations right now.</div>
        ) : (
          escalations.map((e) => (
            <div key={e.id} className="glass-card flex flex-col justify-between gap-4 rounded-2xl p-5 sm:flex-row sm:items-center">
              <div className="flex items-start gap-3">
                <AlertTriangle className={`mt-0.5 h-5 w-5 shrink-0 ${e.status === "open" ? "text-roseMuted-600" : "text-sage-600"}`} />
                <div>
                  <p className="text-sm font-semibold text-charcoal">
                    {e.document_type_name || "Request"} · {e.request_reference}
                  </p>
                  <p className="mt-0.5 text-xs text-charcoal/85">{e.reason}</p>
                  <p className="mt-1 text-[11px] text-inkMuted">
                    Trigger: {e.trigger_type.replace(/_/g, " ")} · Raised by {e.raised_by_name} · {formatDateTime(e.created_at)}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Link to={`/faculty/review/${e.request_id}`} className="btn-secondary text-xs">Open request</Link>
                {e.status === "open" && (
                  <button onClick={() => resolve(e.id)} className="btn-primary text-xs">Resolve</button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}

export function HolidaysTemplatesPage() {
  const { notify } = useToast();
  const queryClient = useQueryClient();
  const { data: holidays = [] } = useQuery({ queryKey: ["holidays"], queryFn: () => api.get<Holiday[]>("/admin/holidays") });
  const { data: templates = [] } = useQuery({ queryKey: ["templates"], queryFn: () => api.get<DocumentTemplate[]>("/admin/templates") });

  const [hDate, setHDate] = useState("");
  const [hName, setHName] = useState("");

  const addHoliday = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/admin/holidays", { holiday_date: hDate, name: hName, holiday_type: "institutional" });
      setHDate("");
      setHName("");
      queryClient.invalidateQueries({ queryKey: ["holidays"] });
      notify("Holiday added to SLA working-day calendar.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not add holiday.", "error");
    }
  };

  return (
    <AppShell>
      <h1 className="font-serif text-3xl font-medium text-charcoal">Institutional calendar & templates</h1>
      <p className="mt-1 text-sm text-inkMuted">Deadlines skip weekends and holidays listed here automatically.</p>

      <div className="mt-7 grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-3xl p-6">
          <h2 className="font-serif text-lg font-medium text-charcoal">Holidays & non-working days</h2>
          <form onSubmit={addHoliday} className="mt-4 flex flex-col gap-2 sm:flex-row">
            <input required type="date" className="input-field" value={hDate} onChange={(e) => setHDate(e.target.value)} />
            <input required className="input-field" placeholder="Holiday name" value={hName} onChange={(e) => setHName(e.target.value)} />
            <button type="submit" className="btn-primary shrink-0 text-xs">Add</button>
          </form>
          <ul className="mt-5 space-y-2">
            {holidays.map((h) => (
              <li key={h.id} className="flex items-center justify-between rounded-xl border border-sage-700/10 bg-white/70 px-3.5 py-2.5 text-sm">
                <span className="inline-flex items-center gap-2 text-charcoal">
                  <Calendar className="h-4 w-4 text-sage-700" />
                  <span>{h.name}</span>
                </span>
                <span className="flex items-center gap-3 text-xs text-inkMuted">
                  <span>{formatDate(h.holiday_date)}</span>
                  <button
                    onClick={async () => {
                      await api.del(`/admin/holidays/${h.id}`);
                      queryClient.invalidateQueries({ queryKey: ["holidays"] });
                    }}
                    className="hover:text-roseMuted-600"
                    aria-label="Delete holiday"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div className="glass-card rounded-3xl p-6">
          <h2 className="font-serif text-lg font-medium text-charcoal">Issued PDF templates</h2>
          <p className="mt-1 text-xs text-inkMuted">Templates render live student details, reference IDs, and QR verification codes.</p>
          <ul className="mt-4 space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
            {templates.map((t) => (
              <li key={t.id} className="rounded-xl border border-sage-700/10 bg-white/70 p-3.5">
                <div className="text-sm font-medium text-charcoal">{t.name}</div>
                <div className="mt-0.5 text-xs text-inkMuted">{t.title_heading} · {t.signatory_title}</div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </AppShell>
  );
}

export function AuditLogsPage() {
  const { data: logs = [], isLoading } = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => api.get<AuditLog[]>("/admin/audit-logs?limit=120"),
  });

  return (
    <AppShell>
      <div className="flex items-center gap-3">
        <ShieldCheck className="h-7 w-7 text-sage-700" />
        <div>
          <h1 className="font-serif text-3xl font-medium text-charcoal">Audit history</h1>
          <p className="text-sm text-inkMuted">Chronological log of submissions, delegations, workflow versions, and decisions.</p>
        </div>
      </div>

      <div className="glass-card mt-7 overflow-x-auto rounded-3xl p-4 sm:p-6">
        {isLoading ? (
          <SkeletonCard rows={4} />
        ) : (
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-sage-700/10 text-xs font-medium text-inkMuted">
                <th className="pb-3">When</th>
                <th className="pb-3">Actor</th>
                <th className="pb-3">Action</th>
                <th className="pb-3">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sage-700/5 text-xs">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2.5 text-inkMuted whitespace-nowrap">{formatDateTime(l.created_at)}</td>
                  <td className="py-2.5 font-medium text-charcoal">{l.actor_email || "System"}</td>
                  <td className="py-2.5 text-sage-700">{l.action}</td>
                  <td className="py-2.5 text-charcoal/90">{l.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
