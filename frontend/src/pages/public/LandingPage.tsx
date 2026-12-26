import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Clock,
  Eye,
  FileCheck2,
  HeartHandshake,
  Mail,
  Phone,
  ShieldCheck,
  Users,
} from "lucide-react";
import { PublicLayout } from "../../components/layout/Layouts";
import { CampusCourtyardIllustration } from "../../components/ui/CampusIllustrations";
import { ServiceIcon } from "../../utils/helpers";
import { api } from "../../services/api";
import type { DocumentType } from "../../types";

const FAQS = [
  {
    q: "How do I know which office currently has my application?",
    a: "Every submitted request shows a clear step-by-step approval journey with the exact office handling your application, expected update window, and student-visible remarks.",
  },
  {
    q: "What happens if my faculty advisor is on leave?",
    a: "CampusFlow automatically routes your request to their authorized alternate approver. If no alternate is designated, the department authority is notified immediately so your request never gets stuck.",
  },
  {
    q: "Do I have to restart if I forget a detail or document?",
    a: "No. Reviewers can request specific corrections right on your existing application. You can update only the missing details or files and resubmit directly.",
  },
  {
    q: "How can external organizations verify an issued certificate?",
    a: "Each issued PDF includes a unique verification ID and QR code linking to our public verification page, which confirms authenticity without exposing private student information.",
  },
];

export function LandingPage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const { data: popularServices = [] } = useQuery({
    queryKey: ["public-services"],
    queryFn: () => api.get<DocumentType[]>("/document-types?popular_only=true"),
  });

  return (
    <PublicLayout>
      {/* Hero section */}
      <section id="top" className="mx-auto max-w-6xl px-4 pb-16 pt-10 sm:px-6 md:pb-24 md:pt-14">
        <div className="relative overflow-hidden rounded-[2rem] border border-white/80 bg-ivory/80 shadow-glass">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
              className="relative z-10 p-8 sm:p-12 lg:col-span-6 lg:pr-4"
            >
              <div className="inline-flex items-center gap-2 rounded-full border border-sage-200 bg-white/80 px-3.5 py-1.5 text-xs font-medium text-sage-700 backdrop-blur-sm">
                <span className="h-2 w-2 rounded-full bg-sage-600" />
                Alderwood University · Student Services Portal
              </div>
              <h1 className="mt-6 font-serif text-4xl font-medium leading-[1.15] tracking-tight text-charcoal sm:text-5xl">
                Less paperwork. More campus life.
              </h1>
              <p className="mt-5 max-w-lg text-base leading-relaxed text-inkMuted sm:text-lg">
                Request, track and receive your academic documents — all in one place.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link to="/register" className="btn-primary px-6 py-3">
                  Get started <ArrowRight className="h-4 w-4" />
                </Link>
                <a href="#services" className="btn-secondary px-6 py-3">
                  Explore services
                </a>
              </div>
              <div className="mt-8 flex flex-wrap gap-6 text-xs text-inkMuted">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-sage-600" /> Clear approval tracking
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-4 w-4 text-sage-600" /> Working-day timelines
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-sage-600" /> QR-verified records
                </span>
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, delay: 0.1 }}
              className="relative px-4 pb-4 lg:col-span-6 lg:p-6"
            >
              <div className="overflow-hidden rounded-3xl border border-white/80 shadow-soft">
                <CampusCourtyardIllustration className="h-auto w-full" />
              </div>
              {/* Subtle floating glass preview */}
              <div className="glass-card absolute bottom-8 left-8 hidden max-w-[240px] rounded-2xl p-3.5 sm:block">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-sage-100 text-sage-700">
                    <FileCheck2 className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="text-xs font-medium text-charcoal">Bonafide Certificate</div>
                    <div className="text-[11px] text-inkMuted">Ready to download</div>
                  </div>
                </div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Popular document services */}
      <section id="services" className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-medium text-sage-700">Document catalogue</p>
            <h2 className="mt-1 font-serif text-3xl font-medium text-charcoal">
              Popular campus services
            </h2>
            <p className="mt-2 max-w-xl text-sm text-inkMuted">
              Every service follows the authentic institutional approval chain — tailored for your department and clearly explained before you apply.
            </p>
          </div>
          <Link to="/login" className="btn-secondary shrink-0 self-start sm:self-auto">
            View all 14 services <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {popularServices.slice(0, 6).map((svc) => (
            <div
              key={svc.id}
              className="glass-card flex flex-col justify-between rounded-2xl p-6 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-glass-hover"
            >
              <div>
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
                  <ServiceIcon name={svc.icon_name} className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-charcoal">{svc.name}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-inkMuted">{svc.short_description}</p>
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-sage-700/10 pt-4">
                <span className="inline-flex items-center gap-1.5 text-xs text-inkMuted">
                  <Clock className="h-3.5 w-3.5" /> ~{svc.estimated_days} working days
                </span>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1 text-xs font-medium text-sage-700 hover:text-sage-800"
                >
                  Start request <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="glass-card rounded-[2rem] p-8 sm:p-12">
          <div className="max-w-xl">
            <p className="text-xs font-medium text-sage-700">How it works</p>
            <h2 className="mt-1 font-serif text-3xl font-medium text-charcoal">
              Three quiet steps from request to document
            </h2>
          </div>

          <div className="mt-10 grid gap-8 md:grid-cols-3">
            {[
              {
                step: "01",
                title: "Choose a service & apply",
                desc: "Select the certificate or permission you need. Your profile details fill in automatically — just add your purpose and upload any required proof.",
                tone: "bg-sage-100 text-sage-700",
              },
              {
                step: "02",
                title: "Follow every approval stage",
                desc: "Your application moves through your academic advisor, department office, and administration with clear updates and automatic alternate routing if someone is away.",
                tone: "bg-mist-100 text-mist-600",
              },
              {
                step: "03",
                title: "Download & verify anytime",
                desc: "Once all approvals are complete, download your issued PDF from My Documents — complete with a unique QR verification identifier.",
                tone: "bg-sand-100 text-sand-700",
              },
            ].map((item) => (
              <div key={item.step} className="space-y-3">
                <span className={`inline-flex h-10 w-10 items-center justify-center rounded-2xl text-sm font-semibold ${item.tone}`}>
                  {item.step}
                </span>
                <h3 className="text-lg font-medium text-charcoal">{item.title}</h3>
                <p className="text-sm leading-relaxed text-inkMuted">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Benefits for Students & Faculty */}
      <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="grid gap-6 md:grid-cols-2">
          <div className="glass-card rounded-3xl p-8">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-sage-100 text-sage-700">
              <HeartHandshake className="h-5 w-5" />
            </div>
            <h3 className="mt-4 font-serif text-2xl font-medium text-charcoal">For students</h3>
            <ul className="mt-4 space-y-3 text-sm text-inkMuted">
              {[
                "Save drafts and finish applications whenever you are ready.",
                "See exactly which office holds your request and when to expect an update.",
                "Fix missing details without restarting from scratch.",
                "Keep every issued document safely organized in one place.",
              ].map((line) => (
                <li key={line} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage-600" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="glass-card rounded-3xl p-8">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-mist-100 text-mist-600">
              <Users className="h-5 w-5" />
            </div>
            <h3 className="mt-4 font-serif text-2xl font-medium text-charcoal">For faculty & offices</h3>
            <ul className="mt-4 space-y-3 text-sm text-inkMuted">
              {[
                "Review complete applications and attached files side by side.",
                "Separate student-visible feedback from confidential internal notes.",
                "Delegate approvals smoothly during leave, travel, or examination duties.",
                "Maintain a transparent audit trail without chasing paper files.",
              ].map((line) => (
                <li key={line} className="flex items-start gap-2.5">
                  <Eye className="mt-0.5 h-4 w-4 shrink-0 text-mist-600" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="mx-auto max-w-4xl px-4 py-14 sm:px-6">
        <div className="text-center">
          <p className="text-xs font-medium text-sage-700">Questions</p>
          <h2 className="mt-1 font-serif text-3xl font-medium text-charcoal">Frequently asked questions</h2>
        </div>
        <div className="mt-8 space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="glass-card rounded-2xl overflow-hidden">
                <button
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left text-sm font-medium text-charcoal"
                  aria-expanded={isOpen}
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-inkMuted transition-transform duration-200 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {isOpen && (
                  <div className="border-t border-sage-700/10 px-6 py-4 text-sm leading-relaxed text-inkMuted">
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Support strip */}
      <section className="mx-auto max-w-6xl px-4 pt-6 sm:px-6">
        <div className="glass-card flex flex-col justify-between gap-6 rounded-3xl p-8 md:flex-row md:items-center">
          <div>
            <h3 className="font-serif text-2xl font-medium text-charcoal">Need a hand from Student Services?</h3>
            <p className="mt-1 text-sm text-inkMuted">
              Our institutional support desk is available Monday to Friday, 9:00 AM – 5:00 PM.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 text-sm">
            <span className="inline-flex items-center gap-2 rounded-xl border border-sage-700/10 bg-white/80 px-4 py-2.5 text-charcoal">
              <Mail className="h-4 w-4 text-sage-700" /> studentservices@alderwood.edu
            </span>
            <span className="inline-flex items-center gap-2 rounded-xl border border-sage-700/10 bg-white/80 px-4 py-2.5 text-charcoal">
              <Phone className="h-4 w-4 text-sage-700" /> +1 (555) 014-8200
            </span>
          </div>
        </div>
      </section>
    </PublicLayout>
  );
}
