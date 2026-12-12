import React, { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";

export function AuthPage({ initialMode = "login" }: { initialMode?: "login" | "register" }) {
  const [audience, setAudience] = useState<"student" | "staff">("student");
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [department, setDepartment] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { login, register, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const selectAudience = (nextAudience: "student" | "staff") => {
    setAudience(nextAudience);
    setMode("login");
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        const signedInUser = await login(email, password);
        const isStudentAccount = signedInUser.role === "student";
        if (
          (audience === "student" && !isStudentAccount) ||
          (audience === "staff" && isStudentAccount)
        ) {
          await logout();
          setError(
            audience === "student"
              ? "This is an Admin/Staff account. Choose the Admin / Staff sign-in option."
              : "This is a Student account. Choose the Student sign-in option."
          );
          return;
        }
      } else {
        await register({
          email,
          password,
          full_name: fullName,
          department: department || undefined,
          academic_year: academicYear || undefined,
        });
      }
      const state = location.state as { from?: string } | null;
      navigate(state?.from || "/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl border border-slate-200 shadow-sm p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="h-11 w-11 rounded-xl bg-indigo-600 text-white flex items-center justify-center mx-auto">
            <Sparkles className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">CAMPUSCONNECT AI</h1>
          <p className="text-xs text-slate-500">Every Opportunity. One Smart Campus.</p>
        </div>

        <div
          aria-label="Choose account type"
          className="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium"
          role="tablist"
        >
          <button
            type="button"
            role="tab"
            aria-selected={audience === "student"}
            onClick={() => selectAudience("student")}
            className={
              audience === "student"
                ? "rounded-md bg-white py-1.5 text-slate-900 shadow-sm"
                : "py-1.5 text-slate-600"
            }
          >
            Student
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={audience === "staff"}
            onClick={() => selectAudience("staff")}
            className={
              audience === "staff"
                ? "rounded-md bg-white py-1.5 text-slate-900 shadow-sm"
                : "py-1.5 text-slate-600"
            }
          >
            Admin / Staff
          </button>
        </div>

        <div className="space-y-3">
          <h2 className="text-center text-base font-semibold text-slate-900">
            {audience === "student" ? "Student portal" : "Admin / Staff portal"}
          </h2>
          {audience === "student" ? (
            <div
              aria-label="Student account action"
              className="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium"
              role="tablist"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={
                  mode === "login"
                    ? "rounded-md bg-white py-1.5 text-slate-900 shadow-sm"
                    : "py-1.5 text-slate-600"
                }
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "register"}
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={
                  mode === "register"
                    ? "rounded-md bg-white py-1.5 text-slate-900 shadow-sm"
                    : "py-1.5 text-slate-600"
                }
              >
                Register
              </button>
            </div>
          ) : (
            <p className="text-center text-xs text-slate-500">
              Sign in with an existing Admin, HOD, Faculty, or Moderator account. Public staff registration is disabled.
            </p>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label htmlFor="fullName" className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
                <input
                  id="fullName"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Aarav Sharma"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="department" className="mb-1 block text-xs font-medium text-slate-700">Department</label>
                  <input
                    id="department"
                    type="text"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    placeholder="Computer Eng."
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label htmlFor="academicYear" className="mb-1 block text-xs font-medium text-slate-700">Year</label>
                  <input
                    id="academicYear"
                    type="text"
                    value={academicYear}
                    onChange={(e) => setAcademicYear(e.target.value)}
                    placeholder="TE"
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label htmlFor="email" className="mb-1 block text-xs font-medium text-slate-700">College Email</label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@campusconnect.edu"
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-xs font-medium text-slate-700">Password</label>
            <input
              id="password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {error && (
            <p className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-semibold"
          >
            {submitting
              ? "Please wait..."
              : mode === "login"
                ? audience === "student" ? "Sign In as Student" : "Sign In as Admin / Staff"
                : "Create Student Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
