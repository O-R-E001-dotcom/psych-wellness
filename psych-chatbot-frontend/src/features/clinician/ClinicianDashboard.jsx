import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "../../services/api";
import { useI18n } from "../../i18n";

const ClinicianDashboard = () => {
  const { t } = useI18n();
  const [shares, setShares] = useState([]);
  const [referrals, setReferrals] = useState([]);
  const [email, setEmail] = useState("");
  const [expires, setExpires] = useState(14);
  const [scopes, setScopes] = useState(["summary", "assessments", "mood"]);
  const [code, setCode] = useState("");
  const [report, setReport] = useState(null);
  const [referralForm, setReferralForm] = useState({
    clinician_email: "",
    reason: "",
    urgency: "routine",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [shareData, referralData] = await Promise.all([
        apiFetch("/api/v1/clinician/shares"),
        apiFetch("/api/v1/clinician/referrals"),
      ]);
      setShares(shareData.shares || []);
      setReferrals(referralData.referrals || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state updates happen after await
    load();
  }, [load]);

  const toggleScope = (scope) => {
    setScopes((prev) =>
      prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope],
    );
  };

  const createShare = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/v1/clinician/share", {
        method: "POST",
        body: JSON.stringify({
          clinician_email: email,
          scopes,
          expires_in_days: Number(expires),
        }),
      });
      setEmail("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const revokeShare = async (shareId) => {
    try {
      await apiFetch(`/api/v1/clinician/share/${shareId}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const loadReport = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    setReport(null);
    try {
      const data = await apiFetch(
        `/api/v1/clinician/report/${encodeURIComponent(code.trim())}`,
      );
      setReport(data.report);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const requestReferral = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/v1/clinician/referral", {
        method: "POST",
        body: JSON.stringify(referralForm),
      });
      setReferralForm({ clinician_email: "", reason: "", urgency: "routine" });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-8">
      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h2 className="text-2xl font-black text-teal-800">{t("clinician.title")}</h2>
        <p className="text-sm text-slate-500 mt-2">{t("clinician.intro")}</p>
        {error && (
          <p className="mt-3 text-sm text-red-600 bg-red-50 rounded-lg p-2">{error}</p>
        )}
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <form onSubmit={createShare} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <label className="block text-sm">
              <span className="text-xs font-semibold text-slate-500">
                {t("clinician.email")}
              </span>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
              />
            </label>
            <label className="block text-sm">
              <span className="text-xs font-semibold text-slate-500">
                {t("clinician.expires")}
              </span>
              <input
                type="number"
                min="1"
                max="90"
                value={expires}
                onChange={(e) => setExpires(e.target.value)}
                className="mt-1 w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-3">
            {["summary", "assessments", "mood"].map((scope) => (
              <label key={scope} className="flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  checked={scopes.includes(scope)}
                  onChange={() => toggleScope(scope)}
                />
                {scope}
              </label>
            ))}
          </div>

          <button
            type="submit"
            disabled={busy}
            className="px-6 py-2.5 rounded-xl bg-teal-600 text-white font-bold disabled:bg-slate-300"
          >
            {t("clinician.create")}
          </button>
        </form>
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinician.shares")}</h3>
        {shares.length === 0 ? (
          <p className="text-sm text-slate-400">{t("clinician.empty")}</p>
        ) : (
          <ul className="space-y-3">
            {shares.map((share) => (
              <li
                key={share.id}
                className="flex flex-wrap items-center justify-between gap-3 border border-slate-100 rounded-2xl p-4"
              >
                <div className="text-sm">
                  <p className="font-bold text-slate-700">{share.clinician_email}</p>
                  <p className="text-xs text-slate-400">
                    {(share.scopes || []).join(", ")} · {share.status} ·{" "}
                    {new Date(share.expires_at).toLocaleDateString()}
                  </p>
                </div>
                {share.status === "active" && (
                  <button
                    onClick={() => revokeShare(share.id)}
                    className="text-xs font-bold px-3 py-1.5 rounded-lg border border-red-200 text-red-600"
                  >
                    {t("clinician.revoke")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinician.loadReport")}</h3>
        <form onSubmit={loadReport} className="flex flex-wrap gap-3">
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder={t("clinician.code")}
            className="flex-1 min-w-[200px] p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
          />
          <button
            type="submit"
            disabled={busy || !code.trim()}
            className="px-6 py-2.5 rounded-xl bg-slate-800 text-white font-bold disabled:bg-slate-300"
          >
            {t("clinician.loadReport")}
          </button>
        </form>

        {report && (
          <div className="mt-5 bg-slate-50 rounded-2xl p-4 text-sm space-y-3">
            <p className="text-xs text-slate-400">
              Scopes: {(report.scopes || []).join(", ")} · Generated{" "}
              {new Date(report.generatedAt).toLocaleString()}
            </p>
            {report.summary && (
              <p className="text-slate-700">
                Sessions: <strong>{report.summary.sessions}</strong> · Journal
                entries: <strong>{report.summary.journalEntries}</strong>
              </p>
            )}
            {report.mood && (
              <p className="text-slate-700">
                Mood average: <strong>{report.mood.average}</strong> (latest{" "}
                {report.mood.latest})
              </p>
            )}
            {report.assessments && (
              <ul className="space-y-1 text-slate-600">
                {report.assessments.map((row, index) => (
                  <li key={`${row.instrument}-${index}`}>
                    {row.instrument.toUpperCase()}: {row.score} ({row.severity})
                    {row.flagged ? " — flagged" : ""}
                  </li>
                ))}
              </ul>
            )}
            <p className="text-[11px] text-slate-400">{report.disclaimer}</p>
          </div>
        )}
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinician.referral")}</h3>
        <form onSubmit={requestReferral} className="space-y-3">
          <input
            type="email"
            required
            value={referralForm.clinician_email}
            onChange={(e) =>
              setReferralForm((p) => ({ ...p, clinician_email: e.target.value }))
            }
            placeholder={t("clinician.email")}
            className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
          />
          <textarea
            required
            value={referralForm.reason}
            onChange={(e) =>
              setReferralForm((p) => ({ ...p, reason: e.target.value }))
            }
            placeholder={t("clinician.reason")}
            rows={3}
            className="w-full p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-400"
          />
          <select
            value={referralForm.urgency}
            onChange={(e) =>
              setReferralForm((p) => ({ ...p, urgency: e.target.value }))
            }
            className="p-3 rounded-xl border border-slate-200"
          >
            <option value="routine">routine</option>
            <option value="soon">soon</option>
            <option value="urgent">urgent</option>
          </select>
          <button
            type="submit"
            disabled={busy}
            className="px-6 py-2.5 rounded-xl bg-teal-600 text-white font-bold disabled:bg-slate-300"
          >
            {t("clinician.requestReferral")}
          </button>
        </form>

        {referrals.length > 0 && (
          <ul className="mt-4 space-y-2 text-sm text-slate-600">
            {referrals.map((referral) => (
              <li key={referral.id}>
                {referral.clinician_email} · {referral.urgency} ·{" "}
                {referral.status}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};

export default ClinicianDashboard;
