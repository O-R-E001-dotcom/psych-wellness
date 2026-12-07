import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "../../services/api";
import { useI18n } from "../../i18n";

// Instrument items and response options are served by the backend so the UI
// always renders the licensed, verbatim questionnaire wording.

const ClinicalPanel = () => {
  const { t } = useI18n();
  const [modules, setModules] = useState([]);
  const [plan, setPlan] = useState(null);
  const [progress, setProgress] = useState(null);
  const [instruments, setInstruments] = useState({});
  const [instrument, setInstrument] = useState("phq-9");
  const [answersByInstrument, setAnswersByInstrument] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [moduleData, planData, progressData, instrumentData] =
        await Promise.all([
          apiFetch("/api/v1/clinical/modules"),
          apiFetch("/api/v1/clinical/plan"),
          apiFetch("/api/v1/clinical/progress"),
          apiFetch("/api/v1/clinical/assessments"),
        ]);
      setModules(moduleData.modules || []);
      setPlan(planData.plan || null);
      setProgress(progressData || null);
      setInstruments(
        Object.fromEntries(
          (instrumentData.instruments || []).map((entry) => [entry.id, entry]),
        ),
      );
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state updates happen after await
    load();
  }, [load]);

  const items = instruments[instrument]?.items || [];
  const options = instruments[instrument]?.options || [];
  const answers = answersByInstrument[instrument] ?? Array(items.length).fill(0);

  const setAnswer = (index, value) => {
    setAnswersByInstrument((prev) => {
      const current = prev[instrument] ?? Array(items.length).fill(0);
      return { ...prev, [instrument]: current.map((v, i) => (i === index ? value : v)) };
    });
  };

  const submitAssessment = async () => {
    setBusy(true);
    setError("");
    try {
      const data = await apiFetch("/api/v1/clinical/assessments", {
        method: "POST",
        body: JSON.stringify({ instrument, answers }),
      });
      setResult(data.result);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const buildPlan = async () => {
    setBusy(true);
    try {
      const data = await apiFetch("/api/v1/clinical/plan", { method: "POST" });
      setPlan(data.plan);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const completeModule = async (moduleId) => {
    try {
      await apiFetch(`/api/v1/clinical/modules/${moduleId}/progress`, {
        method: "POST",
        body: JSON.stringify({ status: "completed", steps_completed: [] }),
      });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-8">
      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h2 className="text-2xl font-black text-teal-800">{t("clinical.title")}</h2>
        <p className="text-sm text-slate-500 mt-2">{t("clinical.intro")}</p>
        {error && (
          <p className="mt-3 text-sm text-red-600 bg-red-50 rounded-lg p-2">{error}</p>
        )}
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinical.modules")}</h3>
        <div className="grid gap-4 md:grid-cols-2">
          {modules.map((module) => {
            const done = (progress?.modules || []).find(
              (m) => m.module_id === module.id && m.status === "completed",
            );
            return (
              <article
                key={module.id}
                className="border border-slate-100 rounded-2xl p-4 bg-slate-50/60"
              >
                <div className="flex items-start justify-between gap-2">
                  <h4 className="font-bold text-slate-800">{module.title}</h4>
                  <span className="text-xs text-slate-400">
                    {module.durationMinutes} min
                  </span>
                </div>
                <p className="text-sm text-slate-600 mt-1">{module.goal}</p>
                <ol className="mt-3 space-y-1 text-xs text-slate-500 list-decimal list-inside">
                  {module.steps.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
                <p className="mt-2 text-[11px] text-amber-700">
                  {module.contraindications}
                </p>
                <p className="mt-2 text-[11px] text-slate-400 italic">
                  {module.evidenceBase}
                </p>
                <button
                  onClick={() => completeModule(module.id)}
                  disabled={Boolean(done)}
                  className="mt-3 text-xs font-bold px-3 py-1.5 rounded-lg bg-teal-600 text-white disabled:bg-slate-200 disabled:text-slate-400"
                >
                  {done ? "✓ Completed" : t("clinical.markDone")}
                </button>
              </article>
            );
          })}
        </div>
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinical.screening")}</h3>
        <div className="flex gap-2 mb-4">
          {Object.keys(instruments).map((key) => (
            <button
              key={key}
              onClick={() => {
                setInstrument(key);
                setResult(null);
              }}
              className={`px-4 py-2 rounded-xl text-sm font-bold ${
                instrument === key
                  ? "bg-teal-600 text-white"
                  : "bg-slate-100 text-slate-500"
              }`}
            >
              {key.toUpperCase()}
            </button>
          ))}
        </div>

        <div className="space-y-3">
          {items.map((item, index) => (
            <fieldset key={item} className="border border-slate-100 rounded-xl p-3">
              <legend className="text-sm text-slate-700 px-1">
                {index + 1}. {item}
              </legend>
              <div className="flex flex-wrap gap-2 mt-2">
                {options.map((option) => (
                  <label
                    key={option.value}
                    className={`text-xs px-3 py-1.5 rounded-lg cursor-pointer border ${
                      answers[index] === option.value
                        ? "bg-teal-600 text-white border-teal-600"
                        : "bg-white text-slate-500 border-slate-200"
                    }`}
                  >
                    <input
                      type="radio"
                      className="sr-only"
                      name={`item-${index}`}
                      value={option.value}
                      checked={answers[index] === option.value}
                      onChange={() => setAnswer(index, option.value)}
                    />
                    {option.label}
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
        </div>

        <button
          onClick={submitAssessment}
          disabled={busy || items.length === 0}
          className="mt-4 px-6 py-2.5 rounded-xl bg-teal-600 text-white font-bold disabled:bg-slate-300"
        >
          {t("clinical.submit")}
        </button>

        {result && (
          <div
            className={`mt-4 rounded-2xl p-4 border ${
              result.flagged
                ? "bg-red-50 border-red-200"
                : "bg-emerald-50 border-emerald-100"
            }`}
          >
            <p className="font-bold text-slate-800">
              {t("clinical.score")}: {result.score}/{result.maxScore} ·{" "}
              {t("clinical.severity")}: {result.severity}
            </p>
            <p className="text-sm text-slate-600 mt-1">{result.recommendedAction}</p>
            <p className="text-xs text-slate-500 mt-2">{result.safetyProtocol}</p>
            {result.resources && (
              <ul className="mt-2 text-sm text-red-700 space-y-1">
                {result.resources.map((contact) => (
                  <li key={contact.number}>
                    {contact.name}: <strong>{contact.number}</strong>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <p className="mt-3 text-[11px] text-slate-400">{t("clinical.disclaimer")}</p>
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-bold text-teal-800">{t("clinical.plan")}</h3>
          <button
            onClick={buildPlan}
            disabled={busy}
            className="px-4 py-2 rounded-xl bg-teal-600 text-white text-sm font-bold disabled:bg-slate-300"
          >
            {t("clinical.generatePlan")}
          </button>
        </div>
        {plan ? (
          <div className="space-y-3">
            <ul className="space-y-2">
              {(plan.modules || []).map((module) => (
                <li key={module.id} className="text-sm text-slate-700">
                  <strong>{module.title}</strong> — {module.goal}
                </li>
              ))}
            </ul>
            <ul className="text-xs text-slate-500 list-disc list-inside">
              {(plan.rationale || []).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
            <p className="text-xs text-amber-700">{plan.escalation}</p>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No plan yet.</p>
        )}
      </section>

      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <h3 className="font-bold text-teal-800 mb-4">{t("clinical.progress")}</h3>
        {progress ? (
          <div className="grid gap-4 md:grid-cols-3 text-sm">
            <div className="bg-slate-50 rounded-2xl p-4">
              <p className="text-xs text-slate-400">Modules</p>
              <p className="text-2xl font-black text-teal-700">
                {progress.moduleCompletion?.completed ?? 0}/
                {progress.moduleCompletion?.total ?? 0}
              </p>
            </div>
            <div className="bg-slate-50 rounded-2xl p-4">
              <p className="text-xs text-slate-400">Mood average</p>
              <p className="text-2xl font-black text-teal-700">
                {progress.mood?.average ?? "—"}
              </p>
            </div>
            <div className="bg-slate-50 rounded-2xl p-4">
              <p className="text-xs text-slate-400">Screenings</p>
              <p className="text-2xl font-black text-teal-700">
                {Object.keys(progress.instruments || {}).length}
              </p>
            </div>
            {Object.entries(progress.instruments || {}).map(([key, value]) => (
              <div key={key} className="bg-white border border-slate-100 rounded-2xl p-4">
                <p className="text-xs text-slate-400">{key.toUpperCase()}</p>
                <p className="font-bold text-slate-700">
                  {value.firstScore} → {value.latestScore} ({value.direction})
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No progress recorded yet.</p>
        )}
      </section>
    </div>
  );
};

export default ClinicalPanel;
