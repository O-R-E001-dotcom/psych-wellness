import { useState, useEffect, useRef } from "react";
import { useSelector, useDispatch } from "react-redux";
import ChatInterface from "./features/chat/ChatInterface";
import TherapeuticVisual from "./features/chat/TherapeuticVisual";
import MoodDashboard from "./features/journal/MoodDashboard";
import SafetyModal from "./components/SafetyModal";
import GratitudeInput from "./features/journal/GratitudeInput";
import {
  requestNotificationPermission,
  scheduleReminder,
} from "./utils/notifications";
import { usePWAInstall } from "./features/auth/usePWAInstall";
import LegalPage from "./legal/LegalPage";
import { supabase } from "./services/supabaseClient";
import { clearChat, fetchChatHistory } from "./features/chat/chatSlice";
import ClinicalPanel from "./features/clinical/ClinicalPanel";
import ClinicianDashboard from "./features/clinician/ClinicianDashboard";
import AdminConsole from "./features/admin/AdminConsole";
import PrivacyControls from "./features/privacy/PrivacyControls";
import { useI18n } from "./i18n";
import { apiFetch } from "./services/api";

const AuthScreen = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [mode, setMode] = useState("signin");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "signup") {
        const { error: signUpError } = await supabase.auth.signUp({
          email,
          password,
        });
        if (signUpError) throw signUpError;
        setNotice("Check your email to confirm your account.");
      } else if (mode === "reset") {
        const { error: resetError } = await supabase.auth.resetPasswordForEmail(
          email,
          { redirectTo: `${window.location.origin}/reset-password` }
        );
        if (resetError) throw resetError;
        setNotice("Password reset link sent. Check your email.");
      } else {
        const { error: signInError } = await supabase.auth.signInWithPassword({
          email,
          password,
        });
        if (signInError) throw signInError;
      }
    } catch (err) {
      setError(err?.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-3xl shadow-xl border border-slate-100 p-8">
        <h1 className="text-3xl font-black text-teal-800 mb-2">
          SoulSync AI
        </h1>
        <p className="text-sm text-slate-500 mb-6">
          Sign in to continue your wellness journey.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-500 mb-2">
              Email
            </label>
            <input
              type="email"
              className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          {mode !== "reset" && (
            <div>
              <label className="block text-xs font-semibold text-slate-500 mb-2">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400 pr-12"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={6}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-teal-600 transition"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  title={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? (
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-5 w-5"
                    >
                      <path d="M17.94 17.94A10.94 10.94 0 0 1 12 20C7 20 2.73 16.11 1 12c.74-1.76 2.1-3.76 3.94-5.48" />
                      <path d="M9.9 4.24A10.94 10.94 0 0 1 12 4c5 0 9.27 3.89 11 8-0.67 1.59-1.9 3.4-3.56 5.02" />
                      <path d="M14.12 14.12a3 3 0 0 1-4.24-4.24" />
                      <path d="M1 1l22 22" />
                    </svg>
                  ) : (
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-5 w-5"
                    >
                      <path d="M1 12S5 4 12 4s11 8 11 8-4 8-11 8S1 12 1 12z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </button>
              </div>
            </div>
          )}

          {notice && (
            <div className="text-sm text-emerald-700 bg-emerald-50 border border-emerald-100 rounded-lg p-2">
              {notice}
            </div>
          )}
          {error && (
            <div className="text-sm text-red-600 bg-red-50 border border-red-100 rounded-lg p-2">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 rounded-2xl bg-teal-600 text-white font-bold hover:bg-teal-700 transition disabled:bg-slate-300"
          >
            {loading ? "Please wait..." : mode === "signup" ? "Create Account" : mode === "reset" ? "Send Reset Link" : "Sign In"}
          </button>
        </form>

        <div className="mt-4 text-center text-sm text-slate-500">
          {mode === "signup" ? "Already have an account?" : "New here?"}{" "}
          <button
            onClick={() => setMode(mode === "signup" ? "signin" : "signup")}
            className="text-teal-600 font-semibold hover:underline"
          >
            {mode === "signup" ? "Sign in" : "Create one"}
          </button>
        </div>
        <div className="mt-2 text-center text-sm">
          <button
            onClick={() => setMode(mode === "reset" ? "signin" : "reset")}
            className="text-slate-500 hover:text-teal-600 transition"
          >
            {mode === "reset" ? "Back to Sign In" : "Forgot password?"}
          </button>
        </div>
      </div>
    </div>
  );
};

const UpdatePasswordScreen = () => {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  const handleUpdate = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      const { error: updateError } = await supabase.auth.updateUser({
        password,
      });
      if (updateError) throw updateError;
      setNotice("Password updated. You can now sign in.");
    } catch (err) {
      setError(err?.message || "Failed to update password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-3xl shadow-xl border border-slate-100 p-8">
        <h1 className="text-2xl font-black text-teal-800 mb-2">
          Reset Password
        </h1>
        <p className="text-sm text-slate-500 mb-6">
          Enter a new password for your account.
        </p>

        <form onSubmit={handleUpdate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-500 mb-2">
              New Password
            </label>
            <input
              type="password"
              className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-500 mb-2">
              Confirm Password
            </label>
            <input
              type="password"
              className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
              minLength={6}
            />
          </div>

          {notice && (
            <div className="text-sm text-emerald-700 bg-emerald-50 border border-emerald-100 rounded-lg p-2">
              {notice}
            </div>
          )}
          {error && (
            <div className="text-sm text-red-600 bg-red-50 border border-red-100 rounded-lg p-2">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 rounded-2xl bg-teal-600 text-white font-bold hover:bg-teal-700 transition disabled:bg-slate-300"
          >
            {loading ? "Updating..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
  );
};

const App = () => {
  const [view, setView] = useState("chat");
  const { entries } = useSelector((state) => state.journal);
  const { isInstallable, handleInstallClick } = usePWAInstall();
  const [session, setSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [roleState, setRoleState] = useState({ userId: null, role: "user" });
  const userIdRef = useRef(null);
  const dispatch = useDispatch();
  const { t, locale, setLocale, locales } = useI18n();

  useEffect(() => {
    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (mounted) {
        userIdRef.current = data.session?.user?.id ?? null;
        setSession(data.session);
        setAuthLoading(false);
      }
    });
    const { data: subscription } = supabase.auth.onAuthStateChange(
      (_event, newSession) => {
        const prevUserId = userIdRef.current;
        const nextUserId = newSession?.user?.id ?? null;
        userIdRef.current = nextUserId;
        setSession(newSession);
        setAuthLoading(false);
        if (prevUserId && prevUserId !== nextUserId) {
          dispatch(clearChat());
          dispatch(fetchChatHistory());
        }
        if (!nextUserId) {
          dispatch(clearChat());
        }
        if (!prevUserId && nextUserId) {
          dispatch(fetchChatHistory());
        }
      }
    );
    return () => {
      mounted = false;
      subscription?.subscription?.unsubscribe();
    };
  }, [dispatch]);

  useEffect(() => {
    // Ask for permission on mount; browsers may defer until a user gesture.
    requestNotificationPermission();
  }, []);

  useEffect(() => {
    // Schedule the evening reminder and clean it up when entries change.
    return scheduleReminder(entries);
  }, [entries]);

  const userId = session?.user?.id;
  const path = window.location.pathname;

  const role = roleState.userId === userId ? roleState.role : "user";

  useEffect(() => {
    if (!userId) return undefined;
    let active = true;
    apiFetch("/api/v1/me")
      .then((data) => {
        if (active) setRoleState({ userId, role: data.role || "user" });
      })
      .catch(() => {
        if (active) setRoleState({ userId, role: "user" });
      });
    return () => {
      active = false;
    };
  }, [userId]);

  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-teal-700 font-semibold">
        Loading...
      </div>
    );
  }

  if (path === "/reset-password") {
    return <UpdatePasswordScreen />;
  }

  if (!session) {
    return <AuthScreen />;
  }

  const isLegalView = view === "terms" || view === "privacy";

  return (
    <div className="min-h-screen bg-slate-50 p-4 md:p-10 font-sans text-gray-900">
      <SafetyModal />

      {isInstallable && (
        <div className="fixed bottom-6 right-6 z-50 animate-bounce">
          <button
            onClick={handleInstallClick}
            className="bg-teal-800 text-white px-6 py-3 rounded-full shadow-2xl font-bold flex items-center gap-2 border-2 border-teal-300 cursor-pointer"
          >
            📲 Install SoulSync App
          </button>
        </div>
      )}

      <div className="max-w-6xl mx-auto">
        <header className="sticky top-0 z-40 -mx-4 md:-mx-10 px-4 md:px-10 pt-4 md:pt-6 pb-4 mb-8 flex flex-col md:flex-row md:items-end justify-between gap-4 bg-slate-50/90 backdrop-blur border-b border-slate-100">
          <div>
            <h1 className="text-4xl font-black text-teal-800 tracking-tight">
              SoulSync AI
            </h1>
            <p className="text-gray-500">
              {t("app.tagline")}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <nav className="flex bg-white p-1 rounded-2xl shadow-sm border border-gray-100">
              {[
                ["chat", t("nav.chat")],
                ["progress", t("nav.progress")],
                ["clinical", t("nav.clinical")],
                ...(role === "clinician" || role === "admin"
                  ? [["clinician", t("nav.clinician")]]
                  : []),
                ...(role === "admin" ? [["admin", t("nav.admin")]] : []),
                ["privacy", t("nav.privacy")],
              ].map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setView(key)}
                  className={`px-4 py-2 rounded-xl font-bold transition-all ${view === key ? "bg-teal-600 text-white shadow-md" : "text-slate-400 hover:text-teal-600"}`}
                >
                  {label}
                </button>
              ))}
            </nav>
            <label className="flex items-center gap-2 text-xs text-slate-500">
              <span className="sr-only">{t("lang.label")}</span>
              <select
                value={locale}
                onChange={(event) => setLocale(event.target.value)}
                aria-label={t("lang.label")}
                className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-slate-600 font-semibold"
              >
                {locales.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.native}
                  </option>
                ))}
              </select>
            </label>
            <button
              onClick={() => supabase.auth.signOut()}
              className="px-4 py-2 rounded-xl border border-teal-200 text-teal-700 font-semibold hover:bg-teal-50 transition"
            >
              {t("nav.signOut")}
            </button>
          </div>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 md:gap-10">
          <main className={isLegalView ? "col-span-1 lg:col-span-12" : "col-span-1 lg:col-span-8"}>
            {view === "chat" && <ChatInterface userId={userId} />}
            {view === "progress" && (
              <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
                <GratitudeInput />
                <MoodDashboard userId={userId} />
              </div>
            )}
            {view === "clinical" && <ClinicalPanel />}
            {view === "clinician" && <ClinicianDashboard />}
            {view === "admin" && <AdminConsole />}
            {view === "privacy" && <PrivacyControls />}
            {/* Add this for the Legal view */}
            {view === "terms" && <LegalPage type="terms" onBack={() => setView('chat')}/>}
            {view === "privacy" && <LegalPage type="privacy" onBack={() => setView('chat')}/>}
          </main>

          {/* Right Column: Only show if NOT in a legal view */}
          {(view === "chat" || view === "progress") && (
            <aside className="col-span-1 lg:col-span-4 space-y-6">
              <TherapeuticVisual />
              <div className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
                <h4 className="font-bold text-teal-800 mb-2 flex items-center gap-2">
                  <span>💡</span> Daily Affirmation
                </h4>
                <p className="text-sm text-slate-600 leading-relaxed italic">
                  "I am allowed to take up space and be heard."
                </p>
              </div>
            </aside>
          )}
        </div>
      </div>

      <footer className="mt-10 pt-6 border-t border-gray-100 flex gap-4 text-xs text-gray-400">
        <button
          onClick={() => setView("terms")}
          className="hover:text-teal-600 transition cursor-pointer"
        >
          Terms of Service
        </button>
        <button
          onClick={() => setView("privacy")}
          className="hover:text-teal-600 transition cursor-pointer"
        >
          Privacy Policy
        </button>
        <span>© 2026 SoulSync AI Wellness • Built with care in Nigeria 🇳🇬</span>
      </footer>
    </div>
  );
};

export default App;
