import React from "react";
import { Link } from "react-router-dom";
import { Mail, Phone, Clock, MapPin, ShieldCheck, FileText, ArrowRight } from "lucide-react";
import { PublicLayout } from "../../components/layout/Layouts";

export function HelpCenterPage() {
  return (
    <PublicLayout>
      <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6">
        <div className="max-w-2xl">
          <p className="text-xs font-medium text-sage-700">Help centre</p>
          <h1 className="mt-1 font-serif text-4xl font-medium text-charcoal">We’re here to help</h1>
          <p className="mt-3 text-sm leading-relaxed text-inkMuted">
            Whether you need guidance on supporting documents, tracking an urgent permission, or reaching your department office, here’s how to get assistance.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          <div className="glass-card rounded-2xl p-6">
            <Mail className="h-5 w-5 text-sage-700" />
            <h2 className="mt-3 text-base font-medium text-charcoal">Student Services Desk</h2>
            <p className="mt-1 text-sm text-inkMuted">studentservices@alderwood.edu</p>
            <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-inkMuted">
              <Clock className="h-3.5 w-3.5" /> Typical response within 1 working day
            </p>
          </div>
          <div className="glass-card rounded-2xl p-6">
            <Phone className="h-5 w-5 text-sage-700" />
            <h2 className="mt-3 text-base font-medium text-charcoal">Campus Office Line</h2>
            <p className="mt-1 text-sm text-inkMuted">+1 (555) 014-8200</p>
            <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-inkMuted">
              <MapPin className="h-3.5 w-3.5" /> Admin Wing 104 · Mon–Fri, 9:00 AM – 5:00 PM
            </p>
          </div>
          <div className="glass-card rounded-2xl p-6">
            <FileText className="h-5 w-5 text-sage-700" />
            <h2 className="mt-3 text-base font-medium text-charcoal">File upload requirements</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-inkMuted">
              Supporting files may be uploaded as PDF, JPG, or PNG images (up to 5–10 MB depending on the service). Files are stored privately and visible only to authorized reviewers.
            </p>
          </div>
          <div className="glass-card rounded-2xl p-6">
            <ShieldCheck className="h-5 w-5 text-sage-700" />
            <h2 className="mt-3 text-base font-medium text-charcoal">Escalation & delays</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-inkMuted">
              Working-day deadlines skip weekends and institutional holidays. If a request passes its expected window, the department authority is automatically notified.
            </p>
          </div>
        </div>

        <div className="glass-card mt-8 flex flex-col justify-between gap-4 rounded-2xl p-6 sm:flex-row sm:items-center">
          <div>
            <h3 className="font-medium text-charcoal">Looking to verify an issued certificate?</h3>
            <p className="text-sm text-inkMuted">Check a document’s authenticity using its QR code or verification ID.</p>
          </div>
          <Link to="/verify" className="btn-primary shrink-0">
            Verify document <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </PublicLayout>
  );
}
