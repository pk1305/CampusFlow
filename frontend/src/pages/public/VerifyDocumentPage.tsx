import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { CheckCircle2, Search, ShieldCheck, XCircle, Info } from "lucide-react";
import { PublicLayout } from "../../components/layout/Layouts";
import { api } from "../../services/api";
import type { PublicVerifyResult } from "../../types";
import { formatDateTime } from "../../utils/helpers";

export function VerifyDocumentPage() {
  const { code: routeCode } = useParams();
  const [inputCode, setInputCode] = useState(routeCode || "CFV-AWU6-2026-DEMO");
  const [result, setResult] = useState<PublicVerifyResult | null>(null);
  const [loading, setLoading] = useState(false);

  const checkCode = async (target: string) => {
    if (!target.trim()) return;
    setLoading(true);
    try {
      const res = await api.get<PublicVerifyResult>(`/verify/${encodeURIComponent(target.trim())}`);
      setResult(res);
    } catch {
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (routeCode) {
      setInputCode(routeCode);
      checkCode(routeCode);
    }
  }, [routeCode]);

  return (
    <PublicLayout>
      <div className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="mt-4 font-serif text-3xl font-medium text-charcoal">Verify an issued document</h1>
          <p className="mt-2 text-sm text-inkMuted">
            Enter the verification identifier printed near the QR code to confirm authenticity. Only minimal, non-sensitive metadata is shown publicly.
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            checkCode(inputCode);
          }}
          className="glass-card mt-8 flex flex-col gap-3 rounded-2xl p-4 sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-inkMuted" />
            <input
              value={inputCode}
              onChange={(e) => setInputCode(e.target.value)}
              placeholder="e.g., CFV-AWU6-2026-DEMO"
              className="input-field pl-10"
            />
          </div>
          <button type="submit" disabled={loading} className="btn-primary shrink-0">
            {loading ? "Checking…" : "Verify record"}
          </button>
        </form>

        {result && (
          <div className="glass-card mt-6 rounded-3xl p-7">
            <div className="flex items-start gap-3">
              {result.valid ? (
                <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-sage-700" />
              ) : (
                <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-roseMuted-600" />
              )}
              <div>
                <h2 className="text-lg font-medium text-charcoal">
                  {result.valid ? "Valid institutional record" : "No matching record found"}
                </h2>
                <p className="mt-1 text-sm text-inkMuted">{result.status_message}</p>
              </div>
            </div>

            {result.valid && (
              <dl className="mt-6 grid gap-4 border-t border-sage-700/10 pt-5 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs text-inkMuted">Institution</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{result.institution_name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-inkMuted">Document type</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{result.document_type_name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-inkMuted">Reference number</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{result.document_reference_number}</dd>
                </div>
                <div>
                  <dt className="text-xs text-inkMuted">Student initials</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{result.student_initials}</dd>
                </div>
                <div>
                  <dt className="text-xs text-inkMuted">Department</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{result.department_name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-inkMuted">Issued on</dt>
                  <dd className="mt-0.5 font-medium text-charcoal">{formatDateTime(result.issued_at)}</dd>
                </div>
              </dl>
            )}

            {result.valid && (
              <div className="mt-5 flex items-start gap-2 rounded-xl border border-mist-200 bg-mist-50/75 p-3 text-xs text-mist-600">
                <Info className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  {result.signature_status === "institutionally_signed"
                    ? "Digitally signed by the authorized institutional office."
                    : "System-generated official record — does not carry a handwritten faculty signature or ink seal unless countersigned in person."}
                </span>
              </div>
            )}
          </div>
        )}
      </div>
    </PublicLayout>
  );
}
