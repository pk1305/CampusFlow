import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Download, FileCheck2, ShieldCheck } from "lucide-react";
import { AppShell } from "../../components/layout/Layouts";
import { EmptyStateArt } from "../../components/ui/CampusIllustrations";
import { SkeletonCard } from "../../components/ui/Primitives";
import { useToast } from "../../contexts/ToastContext";
import { api, downloadAuthorizedFile } from "../../services/api";
import type { IssuedDocument } from "../../types";
import { formatDate } from "../../utils/helpers";

export function MyDocumentsPage() {
  const { notify } = useToast();
  const { data: docs = [], isLoading } = useQuery({
    queryKey: ["issued-documents", "mine"],
    queryFn: () => api.get<IssuedDocument[]>("/issued-documents/mine"),
  });

  return (
    <AppShell>
      <div>
        <h1 className="font-serif text-3xl font-medium text-charcoal">My documents</h1>
        <p className="mt-1 text-sm text-inkMuted">Securely download your issued university certificates and verification codes.</p>
      </div>

      <div className="mt-7">
        {isLoading ? (
          <SkeletonCard rows={3} />
        ) : docs.length === 0 ? (
          <div className="glass-card rounded-3xl p-10 text-center">
            <EmptyStateArt />
            <h2 className="mt-2 font-serif text-xl font-medium text-charcoal">No issued documents yet</h2>
            <p className="mt-1 text-sm text-inkMuted">Approved documents appear here as soon as the administrative office issues them.</p>
            <Link to="/student/new-request" className="btn-primary mt-5">Start a request</Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {docs.map((doc) => (
              <div key={doc.id} className="glass-card flex flex-col justify-between rounded-2xl p-6">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
                      <FileCheck2 className="h-5 w-5" />
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full border border-sage-200 bg-sage-50 px-2.5 py-0.5 text-[11px] font-medium text-sage-700">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      {doc.signature_status === "institutionally_signed" ? "Signed" : "System-generated"}
                    </span>
                  </div>
                  <h2 className="mt-4 text-base font-semibold text-charcoal">{doc.document_type_name || "Official Document"}</h2>
                  <p className="mt-1 text-xs text-inkMuted">Reference: {doc.document_reference_number}</p>
                  <p className="mt-0.5 text-xs text-inkMuted">Issued {formatDate(doc.issued_at)} · Verification ID: {doc.verification_code}</p>
                </div>

                <div className="mt-5 flex flex-wrap gap-2 border-t border-sage-700/10 pt-4">
                  <button
                    onClick={() =>
                      downloadAuthorizedFile(`/requests/${doc.request_id}/issued-document/download`, `${doc.document_reference_number}.pdf`)
                        .catch((err) => notify(err.message, "error"))
                    }
                    className="btn-primary flex-1 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" /> Download PDF
                  </button>
                  <Link to={`/verify/${doc.verification_code}`} className="btn-secondary text-xs">
                    Verify
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
