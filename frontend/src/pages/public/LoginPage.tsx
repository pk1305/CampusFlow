import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, Info } from "lucide-react";
import { CampusArchIllustration } from "../../components/ui/CampusIllustrations";
import { BrandLogo } from "../../components/ui/Primitives";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../contexts/ToastContext";

const DEMO_ACCOUNTS = [
  { label: "Student (Pooja)", email: "pooja.sharma@alderwood.edu", role: "Student" },
  { label: "Advisor (Dr. Meera)", email: "meera.nair@alderwood.edu", role: "Faculty" },
  { label: "Coordinator (Dr. Arjun)", email: "arjun.menon@alderwood.edu", role: "Faculty" },
  { label: "HOD CSE (Dr. Kavita)", email: "hod.cse@alderwood.edu", role: "Dept authority" },
  { label: "Admin (Priya)", email: "admin@alderwood.edu", role: "Admin officer" },
];

export function LoginPage() {
  const { login } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      notify(`Welcome back, ${user.full_name.split(" ")[0]}.`, "success");
      navigate(getHomePathForRole(user));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string) => {
    setEmail(demoEmail);
    setPassword("CampusFlow@2026");
    setError(null);
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12">
      {/* Left auth form */}
      <div className="flex flex-col justify-between p-6 sm:p-10 lg:col-span-6 lg:px-16">
        <div>
          <BrandLogo to="/" />
        </div>

        <div className="mx-auto my-10 w-full max-w-md">
          <h1 className="font-serif text-3xl font-medium text-charcoal sm:text-4xl">Welcome back</h1>
          <p className="mt-2 text-sm text-inkMuted">
            Sign in with your institutional email to track requests or manage approvals.
          </p>

          <form onSubmit={handleSubmit} className="mt-7 space-y-4">
            {error && (
              <div
                role="alert"
                className="rounded-xl border border-roseMuted-100 bg-roseMuted-50 px-4 py-3 text-sm text-roseMuted-700"
              >
                {error}
              </div>
            )}

            <div>
              <label htmlFor="email" className="mb-1.5 block text-sm font-medium text-charcoal">
                Institutional email
              </label>
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@alderwood.edu"
                className="input-field"
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label htmlFor="password" className="block text-sm font-medium text-charcoal">
                  Password
                </label>
                <Link to="/forgot-password" className="text-xs font-medium text-sage-700 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  id="password"
                  type={showPw ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="input-field pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((s) => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-inkMuted hover:text-charcoal"
                  aria-label={showPw ? "Hide password" : "Show password"}
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting ? "Signing in…" : "Sign in"}
              {!submitting && <ArrowRight className="h-4 w-4" />}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-inkMuted">
            New student?{" "}
            <Link to="/register" className="font-medium text-sage-700 hover:underline">
              Create your student account
            </Link>
          </p>

          {/* Clearly labelled development demo accounts */}
          <div className="mt-8 rounded-2xl border border-sage-200 bg-white/65 p-4 backdrop-blur-sm">
            <div className="flex items-center gap-2 text-xs font-medium text-sage-800">
              <Info className="h-3.5 w-3.5" />
              Development demo accounts (fictional Alderwood University)
            </div>
            <p className="mt-1 text-[11px] text-inkMuted">
              Click any role below to fill credentials. Password: <span className="font-medium text-charcoal">CampusFlow@2026</span>
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => fillDemo(acc.email)}
                  className="rounded-lg border border-sage-700/15 bg-ivory/90 px-2.5 py-1 text-xs text-charcoal transition-colors hover:border-sage-600 hover:bg-sage-100"
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <p className="text-xs text-inkMuted">
          Protected institutional access · <Link to="/verify" className="hover:underline">Verify a document</Link>
        </p>
      </div>

      {/* Right sunlit cloister illustration */}
      <div className="relative hidden p-6 lg:col-span-6 lg:block">
        <div className="relative h-full min-h-[640px] w-full overflow-hidden rounded-[2rem] border border-white/80 shadow-glass">
          <CampusArchIllustration className="h-full w-full object-cover" />
          <div className="glass-card absolute bottom-8 left-8 right-8 rounded-2xl p-6">
            <p className="font-serif text-xl font-medium text-charcoal">
              Every approval stage, calm and transparent.
            </p>
            <p className="mt-1.5 text-sm text-inkMuted">
              No more walking between offices to ask for updates. CampusFlow keeps students, faculty, and administrative offices gently in sync.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
