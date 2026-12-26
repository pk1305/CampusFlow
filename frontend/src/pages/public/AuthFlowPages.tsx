import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, MailCheck, AlertCircle } from "lucide-react";
import { PublicLayout } from "../../components/layout/Layouts";
import { api } from "../../services/api";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Verification link is missing a token.");
      return;
    }
    api
      .post<{ message: string }>("/auth/verify-email", { token })
      .then((res) => {
        setStatus("ok");
        setMessage(res.message);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err instanceof Error ? err.message : "Could not verify your email.");
      });
  }, [token]);

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-20">
        <div className="glass-card rounded-3xl p-8 text-center">
          {status === "loading" && <p className="text-sm text-inkMuted">Verifying your institutional email…</p>}
          {status === "ok" && (
            <>
              <CheckCircle2 className="mx-auto h-10 w-10 text-sage-700" />
              <h1 className="mt-4 font-serif text-2xl font-medium text-charcoal">Email verified</h1>
              <p className="mt-2 text-sm text-inkMuted">{message}</p>
              <Link to="/login" className="btn-primary mt-6">Sign in</Link>
            </>
          )}
          {status === "error" && (
            <>
              <AlertCircle className="mx-auto h-10 w-10 text-roseMuted-600" />
              <h1 className="mt-4 font-serif text-2xl font-medium text-charcoal">Couldn’t verify email</h1>
              <p className="mt-2 text-sm text-inkMuted">{message}</p>
              <Link to="/login" className="btn-secondary mt-6">Back to sign in</Link>
            </>
          )}
        </div>
      </div>
    </PublicLayout>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<{ message: string; dev_reset_token?: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.post<{ message: string; dev_reset_token?: string }>("/auth/forgot-password", { email });
      setSent(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process request.");
    }
  };

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-16">
        <div className="glass-card rounded-3xl p-8">
          <MailCheck className="h-8 w-8 text-sage-700" />
          <h1 className="mt-4 font-serif text-2xl font-medium text-charcoal">Reset your password</h1>
          <p className="mt-1.5 text-sm text-inkMuted">Enter your institutional email and we’ll prepare reset instructions.</p>
          {sent ? (
            <div className="mt-5 space-y-3">
              <p className="rounded-xl border border-sage-200 bg-sage-50 p-3 text-sm text-charcoal">{sent.message}</p>
              {sent.dev_reset_token && (
                <Link
                  to={`/reset-password?token=${encodeURIComponent(sent.dev_reset_token)}`}
                  className="btn-secondary w-full text-xs"
                >
                  Open dev reset link →
                </Link>
              )}
              <Link to="/login" className="btn-primary w-full">Return to sign in</Link>
            </div>
          ) : (
            <form onSubmit={onSubmit} className="mt-6 space-y-4">
              {error && <div className="rounded-xl bg-roseMuted-50 p-3 text-sm text-roseMuted-700">{error}</div>}
              <input
                type="email"
                required
                className="input-field"
                placeholder="name@alderwood.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
              <button type="submit" className="btn-primary w-full">Send reset instructions</button>
            </form>
          )}
        </div>
      </div>
    </PublicLayout>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [newPassword, setNewPassword] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.post<{ message: string }>("/auth/reset-password", { token, new_password: newPassword });
      setDone(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reset password.");
    }
  };

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-16">
        <div className="glass-card rounded-3xl p-8">
          <h1 className="font-serif text-2xl font-medium text-charcoal">Choose a new password</h1>
          {done ? (
            <div className="mt-5 space-y-4">
              <p className="rounded-xl bg-sage-50 p-3 text-sm text-charcoal">{done}</p>
              <Link to="/login" className="btn-primary w-full">Sign in now</Link>
            </div>
          ) : (
            <form onSubmit={onSubmit} className="mt-5 space-y-4">
              {error && <div className="rounded-xl bg-roseMuted-50 p-3 text-sm text-roseMuted-700">{error}</div>}
              <input
                type="password"
                minLength={8}
                required
                className="input-field"
                placeholder="New password (min 8 characters)"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <button type="submit" className="btn-primary w-full">Update password</button>
            </form>
          )}
        </div>
      </div>
    </PublicLayout>
  );
}
