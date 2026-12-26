import React, { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Clock,
  FileUp,
  Save,
  Search,
  Trash2,
  AlertCircle,
} from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../contexts/ToastContext";
import { api } from "../../services/api";
import type { DocumentType, RequestDetail, UploadedDoc } from "../../types";
import { ServiceIcon } from "../../utils/helpers";

const STEPS = ["Choose service", "Application details", "Supporting documents", "Review & submit", "Confirmation"];

export function NewRequestWizard() {
  const { user } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params] = useSearchParams();
  const preselectId = params.get("service");

  const { data: services = [], isLoading } = useQuery({
    queryKey: ["document-types"],
    queryFn: () => api.get<DocumentType[]>("/document-types"),
  });

  const [step, setStep] = useState(preselectId ? 1 : 0);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const [selectedServiceId, setSelectedServiceId] = useState<string>(preselectId || "");
  const [draftId, setDraftId] = useState<string | null>(null);
  const [purposeSummary, setPurposeSummary] = useState("");
  const [neededByDate, setNeededByDate] = useState("");
  const [priority, setPriority] = useState<"normal" | "urgent">("normal");
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [uploadedDocs, setUploadedDocs] = useState<UploadedDoc[]>([]);
  const [uploadingKey, setUploadingKey] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedRequest, setSubmittedRequest] = useState<RequestDetail | null>(null);

  const selectedService = useMemo(
    () => services.find((s) => s.id === selectedServiceId) || null,
    [services, selectedServiceId]
  );

  const categories = useMemo(
    () => ["All", ...Array.from(new Set(services.map((s) => s.category)))],
    [services]
  );

  const filteredServices = useMemo(
    () =>
      services.filter((s) => {
        const matchesCat = category === "All" || s.category === category;
        const q = search.trim().toLowerCase();
        const matchesSearch =
          !q ||
          s.name.toLowerCase().includes(q) ||
          s.short_description.toLowerCase().includes(q) ||
          s.category.toLowerCase().includes(q);
        return matchesCat && matchesSearch;
      }),
    [services, category, search]
  );

  const ensureDraftSaved = async (): Promise<RequestDetail> => {
    const derivedPurpose =
      purposeSummary.trim() ||
      fieldValues["purpose"] ||
      fieldValues["event_name"] ||
      fieldValues["organization"] ||
      selectedService?.name ||
      "Document request";

    if (draftId) {
      return api.patch<RequestDetail>(`/requests/${draftId}`, {
        purpose_summary: derivedPurpose,
        needed_by_date: neededByDate || null,
        priority,
        field_values: fieldValues,
      });
    }
    const created = await api.post<RequestDetail>("/requests", {
      document_type_id: selectedService!.id,
      purpose_summary: derivedPurpose,
      needed_by_date: neededByDate || null,
      priority,
      field_values: fieldValues,
      submit_immediately: false,
    });
    setDraftId(created.id);
    setUploadedDocs(created.uploaded_documents || []);
    return created;
  };

  const handleSaveDraft = async () => {
    if (!selectedService) return;
    setSaving(true);
    setError(null);
    try {
      await ensureDraftSaved();
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      notify("Your draft has been saved. You can finish it anytime from My Requests.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save draft.");
    } finally {
      setSaving(false);
    }
  };

  const handleNextFromDetails = async () => {
    if (!selectedService) return;
    setError(null);
    const missing = selectedService.form_fields.filter(
      (f) => f.is_required && !String(fieldValues[f.field_key] || "").trim()
    );
    if (missing.length > 0) {
      setError(`Please fill in: ${missing.map((m) => m.label).join(", ")}`);
      return;
    }
    setSaving(true);
    try {
      await ensureDraftSaved();
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your details.");
    } finally {
      setSaving(false);
    }
  };

  const handleUpload = async (docKey: string, file: File) => {
    if (!selectedService) return;
    setError(null);
    setUploadingKey(docKey);
    try {
      const draft = await ensureDraftSaved();
      const fd = new FormData();
      fd.append("doc_key", docKey);
      fd.append("file", file);
      const uploaded = await api.post<UploadedDoc>(`/requests/${draft.id}/documents`, fd);
      setUploadedDocs((prev) => [...prev.filter((d) => d.doc_key !== docKey), uploaded]);
      notify(`Uploaded ${uploaded.original_filename}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed. Please use PDF, JPG, or PNG.");
    } finally {
      setUploadingKey(null);
    }
  };

  const handleRemoveDoc = async (doc: UploadedDoc) => {
    if (!draftId) return;
    try {
      await api.del(`/requests/${draftId}/documents/${doc.id}`);
      setUploadedDocs((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not remove file.", "error");
    }
  };

  const handleSubmitFinal = async () => {
    if (!selectedService) return;
    setError(null);
    setSaving(true);
    try {
      const draft = await ensureDraftSaved();
      const submitted = await api.post<RequestDetail>(`/requests/${draft.id}/submit`);
      setSubmittedRequest(submitted);
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      setStep(4);
      notify("Your request has been submitted successfully.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit your request.");
    } finally {
      setSaving(false);
    }
  };

  const sp = user?.student_profile;

  return (
    <AppShell>
      <div className="mb-6">
        <button onClick={() => (step === 0 || step === 4 ? navigate("/student") : setStep(step - 1))} className="btn-ghost -ml-3 text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> {step === 0 ? "Back to home" : "Back"}
        </button>
        <h1 className="mt-2 font-serif text-3xl font-medium text-charcoal">New document request</h1>
        <p className="mt-1 text-sm text-inkMuted">Take your time — you can save a draft and continue later at any step.</p>
      </div>

      {/* Stepper */}
      <div className="mb-8 flex flex-wrap items-center gap-2">
        {STEPS.map((label, idx) => {
          const active = idx === step;
          const done = idx < step;
          return (
            <div key={label} className="flex items-center gap-2">
              <div
                className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-sage-700 bg-sage-700 text-white"
                    : done
                      ? "border-sage-200 bg-sage-100 text-sage-800"
                      : "border-sage-700/10 bg-white/60 text-inkMuted"
                }`}
              >
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white/20 text-[10px]">
                  {done ? <Check className="h-3 w-3" /> : idx + 1}
                </span>
                <span className="hidden sm:inline">{label}</span>
              </div>
              {idx < STEPS.length - 1 && <span className="hidden h-px w-4 bg-sage-200 sm:block" />}
            </div>
          );
        })}
      </div>

      {error && (
        <div role="alert" className="mb-5 flex items-start gap-2.5 rounded-2xl border border-roseMuted-100 bg-roseMuted-50 px-4 py-3 text-sm text-roseMuted-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Step 1: Choose service */}
      {step === 0 && (
        <div>
          <div className="glass-card mb-6 flex flex-col gap-3 rounded-2xl p-4 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-inkMuted" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search certificates, permissions, NOC…"
                className="input-field pl-10"
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategory(cat)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-medium transition-colors ${
                    category === cat
                      ? "bg-sage-700 text-white"
                      : "border border-sage-700/10 bg-white/70 text-inkMuted hover:text-charcoal"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          {isLoading ? (
            <div className="text-sm text-inkMuted">Loading available services…</div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {filteredServices.map((svc) => (
                <button
                  key={svc.id}
                  type="button"
                  onClick={() => {
                    setSelectedServiceId(svc.id);
                    setFieldValues({});
                    setStep(1);
                  }}
                  className="glass-card flex flex-col justify-between rounded-2xl p-5 text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-sage-400 hover:shadow-glass-hover"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                        <ServiceIcon name={svc.icon_name} className="h-5 w-5" />
                      </div>
                      <span className="rounded-full bg-ivory px-2.5 py-0.5 text-[11px] text-inkMuted">{svc.category}</span>
                    </div>
                    <h3 className="mt-3.5 text-sm font-semibold text-charcoal">{svc.name}</h3>
                    <p className="mt-1 text-xs leading-relaxed text-inkMuted">{svc.short_description}</p>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-sage-700/10 pt-3 text-xs">
                    <span className="inline-flex items-center gap-1 text-inkMuted">
                      <Clock className="h-3.5 w-3.5" /> ~{svc.estimated_days} working days
                    </span>
                    <span className="font-medium text-sage-700">Select →</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Step 2: Application details */}
      {step === 1 && selectedService && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="glass-card rounded-3xl p-6 sm:p-8 lg:col-span-8">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                <ServiceIcon name={selectedService.icon_name} className="h-5 w-5" />
              </div>
              <div>
                <h2 className="font-serif text-xl font-medium text-charcoal">{selectedService.name}</h2>
                <p className="text-xs text-inkMuted">Fill in the details specific to this request.</p>
              </div>
            </div>

            {selectedService.eligibility_notes && (
              <div className="mt-5 rounded-xl border border-mist-200 bg-mist-50/75 px-4 py-3 text-xs text-mist-600">
                <strong>Eligibility note:</strong> {selectedService.eligibility_notes}
              </div>
            )}

            <div className="mt-6 grid gap-4 sm:grid-cols-2">
              {selectedService.form_fields.map((field) => {
                const val = fieldValues[field.field_key] || "";
                const fullWidth = field.field_type === "textarea";
                return (
                  <div key={field.id} className={fullWidth ? "sm:col-span-2" : ""}>
                    <label className="mb-1.5 block text-sm font-medium text-charcoal">
                      {field.label} {field.is_required && <span className="text-roseMuted-600">*</span>}
                    </label>
                    {field.field_type === "textarea" ? (
                      <textarea
                        rows={3}
                        className="input-field"
                        value={val}
                        placeholder={field.placeholder || ""}
                        onChange={(e) => setFieldValues({ ...fieldValues, [field.field_key]: e.target.value })}
                      />
                    ) : field.field_type === "select" ? (
                      <select
                        className="input-field"
                        value={val}
                        onChange={(e) => setFieldValues({ ...fieldValues, [field.field_key]: e.target.value })}
                      >
                        <option value="">Choose an option…</option>
                        {(field.options || []).map((opt) => (
                          <option key={opt} value={opt}>{opt}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={field.field_type === "number" ? "number" : field.field_type === "date" ? "date" : "text"}
                        className="input-field"
                        value={val}
                        placeholder={field.placeholder || ""}
                        onChange={(e) => setFieldValues({ ...fieldValues, [field.field_key]: e.target.value })}
                      />
                    )}
                    {field.help_text && <p className="mt-1 text-xs text-inkMuted">{field.help_text}</p>}
                  </div>
                );
              })}

              <div className="sm:col-span-2">
                <label className="mb-1.5 block text-sm font-medium text-charcoal">Short purpose summary</label>
                <input
                  className="input-field"
                  value={purposeSummary}
                  onChange={(e) => setPurposeSummary(e.target.value)}
                  placeholder="A one-line summary shown in your request list"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-sm font-medium text-charcoal">Required completion date (optional)</label>
                <input
                  type="date"
                  className="input-field"
                  value={neededByDate}
                  onChange={(e) => setNeededByDate(e.target.value)}
                />
              </div>

              <div>
                <label className="mb-1.5 block text-sm font-medium text-charcoal">Priority</label>
                <select
                  className="input-field"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as "normal" | "urgent")}
                >
                  <option value="normal">Standard timeline</option>
                  <option value="urgent">Time-sensitive / urgent</option>
                </select>
              </div>
            </div>

            <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-sage-700/10 pt-5">
              <button type="button" onClick={handleSaveDraft} disabled={saving} className="btn-secondary">
                <Save className="h-4 w-4" /> Save draft
              </button>
              <button type="button" onClick={handleNextFromDetails} disabled={saving} className="btn-primary">
                Continue to documents <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Auto-populated profile preview */}
          <div className="space-y-4 lg:col-span-4">
            <div className="glass-card rounded-3xl p-6">
              <h3 className="text-sm font-semibold text-charcoal">Automatically included profile</h3>
              <p className="mt-1 text-xs text-inkMuted">No need to re-type your institutional records.</p>
              <dl className="mt-4 space-y-2.5 text-xs">
                <div><dt className="text-inkMuted">Full name</dt><dd className="font-medium text-charcoal">{user?.full_name}</dd></div>
                <div><dt className="text-inkMuted">Registration no.</dt><dd className="font-medium text-charcoal">{sp?.registration_number || "—"}</dd></div>
                <div><dt className="text-inkMuted">Department</dt><dd className="font-medium text-charcoal">{sp?.department_name || "—"}</dd></div>
                <div><dt className="text-inkMuted">Programme</dt><dd className="font-medium text-charcoal">{sp?.degree_programme} (Yr {sp?.year}, Sem {sp?.semester})</dd></div>
                <div><dt className="text-inkMuted">Academic advisor</dt><dd className="font-medium text-charcoal">{sp?.academic_advisor_name || "Assigned office"}</dd></div>
              </dl>
            </div>
          </div>
        </div>
      )}

      {/* Step 3: Supporting documents */}
      {step === 2 && selectedService && (
        <div className="glass-card rounded-3xl p-6 sm:p-8">
          <h2 className="font-serif text-xl font-medium text-charcoal">Supporting documents</h2>
          <p className="mt-1 text-sm text-inkMuted">
            Upload clear PDF, JPG, or PNG files. All uploads are stored privately and shared only with authorized reviewers.
          </p>

          {selectedService.supporting_requirements.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-sage-200 bg-sage-50/70 p-6 text-sm text-sage-800">
              No mandatory supporting documents are required for this service. You can continue straight to review!
            </div>
          ) : (
            <div className="mt-6 space-y-4">
              {selectedService.supporting_requirements.map((req) => {
                const uploaded = uploadedDocs.find((d) => d.doc_key === req.doc_key);
                const busy = uploadingKey === req.doc_key;
                return (
                  <div key={req.id} className="rounded-2xl border border-sage-700/12 bg-white/75 p-5">
                    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium text-charcoal">{req.name}</span>
                          {req.is_required ? (
                            <span className="rounded-full bg-sand-100 px-2 py-0.5 text-[11px] font-medium text-sand-700">Required</span>
                          ) : (
                            <span className="rounded-full bg-ivory px-2 py-0.5 text-[11px] text-inkMuted">Optional</span>
                          )}
                        </div>
                        {req.description && <p className="mt-0.5 text-xs text-inkMuted">{req.description}</p>}
                        <p className="mt-1 text-[11px] text-inkMuted">
                          PDF, JPG, or PNG · Up to {req.max_size_mb} MB
                        </p>
                      </div>

                      <div className="flex items-center gap-2">
                        {uploaded ? (
                          <div className="flex items-center gap-2 rounded-xl border border-sage-200 bg-sage-50 px-3 py-2 text-xs text-sage-800">
                            <CheckCircle2 className="h-4 w-4 text-sage-700" />
                            <span className="max-w-[160px] truncate">{uploaded.original_filename}</span>
                            <button
                              type="button"
                              onClick={() => handleRemoveDoc(uploaded)}
                              className="ml-1 text-inkMuted hover:text-roseMuted-600"
                              aria-label="Remove file"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ) : null}

                        <label className="btn-secondary cursor-pointer text-xs">
                          <FileUp className="h-3.5 w-3.5" />
                          {busy ? "Uploading…" : uploaded ? "Replace" : "Choose file"}
                          <input
                            type="file"
                            className="sr-only"
                            accept=".pdf,.jpg,.jpeg,.png"
                            disabled={busy}
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) handleUpload(req.doc_key, file);
                              e.target.value = "";
                            }}
                          />
                        </label>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-sage-700/10 pt-5">
            <button type="button" onClick={() => setStep(1)} className="btn-secondary">
              <ArrowLeft className="h-4 w-4" /> Edit details
            </button>
            <button
              type="button"
              onClick={() => {
                const missing = selectedService.supporting_requirements.filter(
                  (r) => r.is_required && !uploadedDocs.some((d) => d.doc_key === r.doc_key)
                );
                if (missing.length > 0) {
                  setError(`Please upload required document(s): ${missing.map((m) => m.name).join(", ")}`);
                  return;
                }
                setError(null);
                setStep(3);
              }}
              className="btn-primary"
            >
              Review application <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Step 4: Review */}
      {step === 3 && selectedService && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="glass-card rounded-3xl p-6 sm:p-8 lg:col-span-7">
            <h2 className="font-serif text-xl font-medium text-charcoal">Review before submitting</h2>
            <p className="mt-1 text-sm text-inkMuted">Confirm that everything looks accurate.</p>

            <dl className="mt-6 grid gap-4 border-t border-sage-700/10 pt-5 text-sm sm:grid-cols-2">
              <div><dt className="text-xs text-inkMuted">Service</dt><dd className="font-medium text-charcoal">{selectedService.name}</dd></div>
              <div><dt className="text-xs text-inkMuted">Estimated duration</dt><dd className="font-medium text-charcoal">~{selectedService.estimated_days} working days</dd></div>
              {selectedService.form_fields.map((f) => (
                <div key={f.id} className={f.field_type === "textarea" ? "sm:col-span-2" : ""}>
                  <dt className="text-xs text-inkMuted">{f.label}</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{fieldValues[f.field_key] || "—"}</dd>
                </div>
              ))}
              <div className="sm:col-span-2">
                <dt className="text-xs text-inkMuted">Uploaded documents</dt>
                <dd className="mt-1 text-charcoal">
                  {uploadedDocs.length === 0 ? "None attached" : uploadedDocs.map((d) => d.original_filename).join(", ")}
                </dd>
              </div>
            </dl>

            <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-sage-700/10 pt-5">
              <button type="button" onClick={handleSaveDraft} disabled={saving} className="btn-secondary">
                <Save className="h-4 w-4" /> Keep as draft
              </button>
              <button type="button" onClick={handleSubmitFinal} disabled={saving} className="btn-primary px-6">
                {saving ? "Submitting…" : "Submit request"} <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="glass-card rounded-3xl p-6 lg:col-span-5">
            <h3 className="text-sm font-semibold text-charcoal">Expected approval journey</h3>
            <p className="mt-1 text-xs text-inkMuted">
              Your application will automatically route through these offices.
            </p>
            <ol className="mt-5 space-y-3">
              {selectedService.workflow_preview.map((stage, i) => (
                <li key={stage.stage_key} className="flex items-start gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-sage-100 text-xs font-medium text-sage-800">
                    {i + 1}
                  </span>
                  <div>
                    <div className="text-sm font-medium text-charcoal">{stage.stage_name}</div>
                    <div className="text-xs text-inkMuted">
                      {stage.office_label} · ~{stage.sla_working_days} working day{stage.sla_working_days > 1 ? "s" : ""}
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}

      {/* Step 5: Confirmation */}
      {step === 4 && submittedRequest && (
        <div className="glass-card mx-auto max-w-xl rounded-3xl p-8 text-center sm:p-10">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <h2 className="mt-5 font-serif text-2xl font-medium text-charcoal">
            Your request has been submitted successfully.
          </h2>
          <p className="mt-2 text-sm text-inkMuted">
            We’ve shared your application with the first designated office and will notify you at every update.
          </p>

          <dl className="mt-6 grid gap-3 rounded-2xl border border-sage-700/10 bg-ivory/80 p-5 text-left text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs text-inkMuted">Request reference ID</dt>
              <dd className="mt-0.5 font-semibold text-charcoal">{submittedRequest.reference_number}</dd>
            </div>
            <div>
              <dt className="text-xs text-inkMuted">Initial approval stage</dt>
              <dd className="mt-0.5 font-medium text-charcoal">{submittedRequest.current_office_label}</dd>
            </div>
            <div>
              <dt className="text-xs text-inkMuted">Estimated duration</dt>
              <dd className="mt-0.5 font-medium text-charcoal">~{selectedService?.estimated_days || 4} working days</dd>
            </div>
            <div>
              <dt className="text-xs text-inkMuted">Expected completion</dt>
              <dd className="mt-0.5 font-medium text-charcoal">{submittedRequest.estimated_completion_date || "Calculated shortly"}</dd>
            </div>
          </dl>

          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Link to={`/student/requests/${submittedRequest.id}`} className="btn-primary">
              Track this request <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/student" className="btn-secondary">Back to home</Link>
          </div>
        </div>
      )}
    </AppShell>
  );
}
