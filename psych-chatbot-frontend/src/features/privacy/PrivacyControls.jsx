import { useState } from "react";
import { apiFetch } from "../../services/api";
import { supabase } from "../../services/supabaseClient";
import { useI18n } from "../../i18n";

const PrivacyControls = () => {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [showDelete, setShowDelete] = useState(false);

  const exportData = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = await apiFetch("/api/v1/account/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `soulsync-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setNotice(t("privacy.exported"));
    } catch (err) {
      setError(err.message || t("privacy.error"));
    } finally {
      setBusy(false);
    }
  };

  const deleteAccount = async () => {
    if (confirmText !== "DELETE") return;
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/v1/account", { method: "DELETE" });
      await supabase.auth.signOut();
      setNotice(t("privacy.deleted"));
      setShowDelete(false);
      setConfirmText("");
    } catch (err) {
      setError(err.message || t("privacy.error"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100 space-y-5">
      <div>
        <h2 className="text-2xl font-black text-teal-800">{t("privacy.title")}</h2>
        <p className="text-sm text-slate-500 mt-2">{t("privacy.intro")}</p>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600 bg-red-50 rounded-lg p-3">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="text-sm text-emerald-700 bg-emerald-50 rounded-lg p-3">
          {notice}
        </p>
      )}

      <button
        onClick={exportData}
        disabled={busy}
        className="px-5 py-2.5 rounded-xl bg-teal-600 text-white font-bold disabled:bg-slate-300"
      >
        {busy ? t("privacy.busy") : t("privacy.export")}
      </button>

      <div className="border-t border-slate-100 pt-5">
        <button
          onClick={() => setShowDelete((value) => !value)}
          disabled={busy}
          className="px-5 py-2.5 rounded-xl border border-red-200 text-red-700 font-bold hover:bg-red-50 disabled:opacity-50"
        >
          {t("privacy.delete")}
        </button>

        {showDelete && (
          <div className="mt-4 space-y-3 rounded-2xl bg-red-50/60 p-4">
            <label className="block text-sm text-slate-700" htmlFor="delete-confirm">
              {t("privacy.deletePrompt")}
            </label>
            <input
              id="delete-confirm"
              value={confirmText}
              onChange={(event) => setConfirmText(event.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-red-200 bg-white"
              autoComplete="off"
            />
            <button
              onClick={deleteAccount}
              disabled={busy || confirmText !== "DELETE"}
              className="px-5 py-2.5 rounded-xl bg-red-600 text-white font-bold disabled:bg-slate-300"
            >
              {t("privacy.deleteButton")}
            </button>
          </div>
        )}
      </div>
    </section>
  );
};

export default PrivacyControls;
