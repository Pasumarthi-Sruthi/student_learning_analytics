import React, { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { ArrowRight, GraduationCap, ShieldCheck, Sparkles, BarChart3, Clock } from "lucide-react";
import { roleHomePath, useAuth } from "../../context/AuthContext";
import { getApiErrorMessage } from "../../api/client";
import { Alert } from "../../components/common/UI";

const ROLE_OPTIONS = [
  {
    value: "ADMIN",
    label: "Admin",
    description: "Manage users, courses, enrollments & platform stats",
    idleClass: "text-violet-700 bg-violet-50 border-violet-200 hover:bg-violet-100",
    activeClass: "text-white bg-violet-600 border-violet-600 shadow-sm",
  },
  {
    value: "INSTRUCTOR",
    label: "Instructor",
    description: "Upload materials, review AI questions & track classes",
    idleClass: "text-sky-700 bg-sky-50 border-sky-200 hover:bg-sky-100",
    activeClass: "text-white bg-sky-600 border-sky-600 shadow-sm",
  },
  {
    value: "STUDENT",
    label: "Student",
    description: "Access courses, attempt tests & view recommendations",
    idleClass: "text-emerald-700 bg-emerald-50 border-emerald-200 hover:bg-emerald-100",
    activeClass: "text-white bg-emerald-600 border-emerald-600 shadow-sm",
  },
];

export default function LoginPage() {
  const { login, isAuthenticated, user } = useAuth();
  const navigate = useNavigate();
  const [selectedRole, setSelectedRole] = useState("STUDENT");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated && user) {
    return <Navigate to={roleHomePath(user.role)} replace />;
  }

  const activeRole = ROLE_OPTIONS.find((r) => r.value === selectedRole) || ROLE_OPTIONS[2];

  const handleRoleSelect = (roleValue) => {
    setSelectedRole(roleValue);
    setEmail("");
    setPassword("");
    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const loggedIn = await login(email.trim(), password, selectedRole);
      navigate(roleHomePath(loggedIn.role), { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left Hero Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-slate-900 text-white p-12 relative overflow-hidden">
        <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-brand-600/20 blur-3xl" />
        <div className="absolute bottom-0 left-0 w-80 h-80 rounded-full bg-indigo-500/10 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-brand-600 flex items-center justify-center shadow-lg shadow-brand-600/40">
            <GraduationCap className="w-6 h-6" />
          </div>
          <div>
            <p className="font-bold text-lg tracking-tight">Student learn AI</p>
            <p className="text-xs text-slate-400">Learning & Performance Analytics Platform</p>
          </div>
        </div>

        <div className="relative space-y-8 max-w-lg">
          <div>
            <h1 className="text-4xl font-extrabold tracking-tight leading-tight">
              AI-Powered Assessments, Human-Verified Quality.
            </h1>
            <p className="mt-4 text-slate-300 text-base leading-relaxed">
              Generate topic-grounded MCQs, enforce instructor review before publishing, run tamper-proof timed tests, and deliver automatic remediation whenever a student scores below 50%.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-4 pt-2">
            {[
              { icon: Sparkles, title: "AI Question Engine", desc: "Grounded in course materials with mandatory review gate." },
              { icon: Clock, title: "Persistent Timer", desc: "Server-synced UTC deadline survives page refreshes." },
              { icon: ShieldCheck, title: "Answer Protection", desc: "Zero answer leakage until results are released." },
              { icon: BarChart3, title: "Real DB Analytics", desc: "Topic mastery charts & <50% smart recommendations." },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} className="rounded-xl bg-white/5 border border-white/10 p-4">
                <Icon className="w-5 h-5 text-brand-400 mb-2" />
                <p className="text-sm font-semibold">{title}</p>
                <p className="text-xs text-slate-400 mt-1">{desc}</p>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-slate-500">
          Student Learning & Performance Analytics Platform · React + Django DRF + PostgreSQL
        </p>
      </div>

      {/* Right Login Card */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-3 justify-center mb-2">
            <div className="w-10 h-10 rounded-xl bg-brand-600 flex items-center justify-center text-white">
              <GraduationCap className="w-6 h-6" />
            </div>
            <span className="text-xl font-bold text-slate-900">Student learn AI</span>
          </div>

          <div className="card p-7 sm:p-8">
            <h2 className="text-2xl font-bold text-slate-900 tracking-tight">Sign in</h2>
            <p className="mt-1 text-sm text-slate-500">
              Signing in as <span className="font-semibold text-slate-800">{activeRole.label}</span> — {activeRole.description}
            </p>

            {error && (
              <div className="mt-4">
                <Alert type="error" message={error} onClose={() => setError("")} />
              </div>
            )}

            <form onSubmit={handleSubmit} autoComplete="off" className="mt-6 space-y-4">
              <div>
                <label className="label-text" htmlFor="email">Email Address</label>
                <input
                  id="email"
                  name="login-email"
                  type="email"
                  required
                  autoComplete="off"
                  className="input-field"
                  placeholder="Enter your email address"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div>
                <label className="label-text" htmlFor="password">Password</label>
                <input
                  id="password"
                  name="login-password"
                  type="password"
                  required
                  autoComplete="new-password"
                  className="input-field"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                {submitting ? "Signing in..." : `Sign in as ${activeRole.label}`}
                {!submitting && <ArrowRight className="w-4 h-4" />}
              </button>
            </form>

            <div className="mt-6 pt-5 border-t border-slate-100">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                Select Account Role
              </p>
              <div className="grid grid-cols-3 gap-2">
                {ROLE_OPTIONS.map((role) => {
                  const isSelected = selectedRole === role.value;
                  return (
                    <button
                      key={role.value}
                      type="button"
                      onClick={() => handleRoleSelect(role.value)}
                      className={`rounded-lg border px-2 py-2 text-xs font-semibold transition ${
                        isSelected ? role.activeClass : role.idleClass
                      }`}
                    >
                      {role.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
