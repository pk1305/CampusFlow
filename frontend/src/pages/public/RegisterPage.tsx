import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { CampusArchIllustration } from "../../components/ui/CampusIllustrations";
import { BrandLogo } from "../../components/ui/Primitives";
import { api } from "../../services/api";
import type { Department } from "../../types";

export function RegisterPage() {
  const { data: departments = [] } = useQuery({
    queryKey: ["departments"],
    queryFn: () => api.get<Department[]>("/departments"),
  });

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    registration_number: "",
    department_id: "",
    degree_programme: "B.Tech",
    year: 1,
    semester: 1,
    section: "A",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ message: string; dev_verification_token?: string } | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const deptId = form.department_id || departments[0]?.id || "";
      const res = await api.post<{ message: string; dev_verification_token?: string }>("/auth/register", {
        ...form,
        department_id: deptId,
        year: Number(form.year),
        semester: Number(form.semester),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed. Please check your details.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12">
      <div className="flex flex-col justify-between p-6 sm:p-10 lg:col-span-7 lg:px-14">
        <BrandLogo to="/" />

        <div className="mx-auto my-8 w-full max-w-lg">
          {result ? (
            <div className="glass-card rounded-3xl p-8 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <h1 className="mt-4 font-serif text-2xl font-medium text-charcoal">Account created</h1>
              <p className="mt-2 text-sm text-inkMuted">{result.message}</p>
              {result.dev_verification_token && (
                <div className="mt-5 rounded-xl border border-mist-200 bg-mist-50/90 p-3 text-left text-xs text-mist-600">
                  <p className="font-medium">Development email verification shortcut:</p>
                  <Link
                    to={`/verify-email?token=${encodeURIComponent(result.dev_verification_token)}`}
                    className="mt-1 inline-block font-medium text-sage-700 underline"
                  >
                    Verify this email now →
                  </Link>
                </div>
              )}
              <Link to="/login" className="btn-primary mt-6">
                Go to sign in
              </Link>
            </div>
          ) : (
            <>
              <h1 className="font-serif text-3xl font-medium text-charcoal">Create student account</h1>
              <p className="mt-1.5 text-sm text-inkMuted">
                Your academic details automatically pre-fill future document requests. Faculty and administrative accounts are assigned by the registrar office.
              </p>

              <form onSubmit={handleSubmit} className="mt-6 grid gap-4 sm:grid-cols-2">
                {error && (
                  <div className="sm:col-span-2 rounded-xl border border-roseMuted-100 bg-roseMuted-50 px-4 py-3 text-sm text-roseMuted-700">
                    {error}
                  </div>
                )}

                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-charcoal">Full name</label>
                  <input
                    required
                    className="input-field"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    placeholder="e.g., Ananya Verma"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Institutional email</label>
                  <input
                    required
                    type="email"
                    className="input-field"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    placeholder="you@alderwood.edu"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Registration number</label>
                  <input
                    required
                    className="input-field"
                    value={form.registration_number}
                    onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
                    placeholder="AWU2026CSE001"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Department</label>
                  <select
                    className="input-field"
                    value={form.department_id || departments[0]?.id || ""}
                    onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                    required
                  >
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Degree programme</label>
                  <input
                    required
                    className="input-field"
                    value={form.degree_programme}
                    onChange={(e) => setForm({ ...form, degree_programme: e.target.value })}
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Year</label>
                  <select
                    className="input-field"
                    value={form.year}
                    onChange={(e) => setForm({ ...form, year: Number(e.target.value) })}
                  >
                    {[1, 2, 3, 4, 5].map((y) => (
                      <option key={y} value={y}>Year {y}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-charcoal">Semester</label>
                  <select
                    className="input-field"
                    value={form.semester}
                    onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })}
                  >
                    {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((s) => (
                      <option key={s} value={s}>Semester {s}</option>
                    ))}
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-charcoal">Password (minimum 8 characters)</label>
                  <input
                    required
                    minLength={8}
                    type="password"
                    className="input-field"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    placeholder="Choose a strong password"
                  />
                </div>

                <button type="submit" disabled={submitting} className="btn-primary sm:col-span-2 py-3">
                  {submitting ? "Creating account…" : "Create account"}
                  {!submitting && <ArrowRight className="h-4 w-4" />}
                </button>
              </form>

              <p className="mt-5 text-center text-sm text-inkMuted">
                Already registered?{" "}
                <Link to="/login" className="font-medium text-sage-700 hover:underline">
                  Sign in here
                </Link>
              </p>
            </>
          )}
        </div>

        <p className="text-xs text-inkMuted">CampusFlow student onboarding</p>
      </div>

      <div className="relative hidden p-6 lg:col-span-5 lg:block">
        <div className="h-full min-h-[600px] overflow-hidden rounded-[2rem] border border-white/80 shadow-glass">
          <CampusArchIllustration className="h-full w-full object-cover" />
        </div>
      </div>
    </div>
  );
}
