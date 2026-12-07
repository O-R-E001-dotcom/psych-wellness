import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "../../services/api";
import { useI18n } from "../../i18n";

const TABS = [
  { id: "events", key: "admin.events" },
  { id: "resources", key: "admin.resources" },
  { id: "quality", key: "admin.modelQuality" },
  { id: "analytics", key: "admin.analytics" },
];

const Stat = ({ label, value }) => (
  <div className="bg-slate-50 rounded-2xl p-4">
    <p className="text-xs text-slate-400">{label}</p>
    <p className="text-2xl font-black text-teal-700">{value ?? "—"}</p>
  </div>
);

const AdminConsole = () => {
  const { t } = useI18n();
  const [tab, setTab] = useState("events");
  const [events, setEvents] = useState([]);
  const [resources, setResources] = useState([]);
  const [quality, setQuality] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [newResource, setNewResource] = useState({ name: "", number: "" });

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      if (tab === "events") {
        const data = await apiFetch("/api/v1/admin/safety-events?status=open");
        setEvents(data.events || []);
      } else if (tab === "resources") {
        const data = await apiFetch("/api/v1/admin/crisis-resources");
        setResources(data.resources || []);
      } else if (tab === "quality") {
        setQuality(await apiFetch("/api/v1/admin/model-quality"));
      } else if (tab === "analytics") {
        setAnalytics(await apiFetch("/api/v1/admin/analytics"));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [tab]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state updates happen after await
    load();
  }, [load]);

  const reviewEvent = async (eventId) => {
    try {
      await apiFetch(`/api/v1/admin/safety-events/${eventId}/review`, {
        method: "POST",
        body: JSON.stringify({ notes: "reviewed from safety console" }),
      });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const addResource = async (event) => {
    event.preventDefault();
    try {
      await apiFetch("/api/v1/admin/crisis-resources", {
        method: "POST",
        body: JSON.stringify({ name: newResource.name, number: newResource.number }),
      });
      setNewResource({ name: "", number: "" });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleResource = async (resource) => {
    try {
      await apiFetch(`/api/v1/admin/crisis-resources/${resource.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          name: resource.name,
          number: resource.number,
          country_code: resource.country_code || "NG",
          url: resource.url || null,
          sort_order: resource.sort_order || 0,
          active: !resource.active,
        }),
      });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-black text-teal-800">{t("admin.title")}</h2>
            <p className="text-sm text-slate-500 mt-1">
              Crisis review, content management and model quality.
            </p>
          </div>
          <button
            onClick={load}
            disabled={busy}
            className="px-4 py-2 rounded-xl border border-teal-200 text-teal-700 text-sm font-bold disabled:opacity-50"
          >
            {t("admin.refresh")}
          </button>
        </div>

        <div className="flex flex-wrap gap-2 mt-5">
          {TABS.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`px-4 py-2 rounded-xl text-sm font-bold ${
                tab === item.id
                  ? "bg-teal-600 text-white"
                  : "bg-slate-100 text-slate-500"
              }`}
            >
              {t(item.key)}
            </button>
          ))}
        </div>

        {error && (
          <p className="mt-4 text-sm text-red-600 bg-red-50 rounded-lg p-2">
            {error === "Insufficient role" ? t("admin.forbidden") : error}
          </p>
        )}
      </section>

      {tab === "events" && (
        <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
          {events.length === 0 ? (
            <p className="text-sm text-slate-400">{t("admin.noEvents")}</p>
          ) : (
            <ul className="space-y-3">
              {events.map((event) => (
                <li
                  key={event.id}
                  className="border border-slate-100 rounded-2xl p-4 bg-slate-50/50"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-bold text-slate-800">
                        {event.severity} · {event.detected_by}
                      </p>
                      <p className="text-xs text-slate-400">
                        {new Date(event.created_at).toLocaleString()} · user{" "}
                        {event.user_id?.slice(0, 8)}
                      </p>
                    </div>
                    <button
                      onClick={() => reviewEvent(event.id)}
                      className="text-xs font-bold px-3 py-1.5 rounded-lg bg-teal-600 text-white"
                    >
                      {t("admin.markReviewed")}
                    </button>
                  </div>
                  {event.message_excerpt && (
                    <p className="mt-2 text-sm text-slate-600 italic">
                      “{event.message_excerpt}”
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {tab === "resources" && (
        <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100">
          <ul className="space-y-2">
            {resources.map((resource) => (
              <li
                key={resource.id}
                className="flex flex-wrap items-center justify-between gap-2 border border-slate-100 rounded-xl p-3 text-sm"
              >
                <div>
                  <p className="font-bold text-slate-700">{resource.name}</p>
                  <p className="text-xs text-slate-400">
                    {resource.number} · {resource.locale || "en-NG"} ·{" "}
                    {resource.active ? "active" : "inactive"}
                  </p>
                </div>
                <button
                  onClick={() => toggleResource(resource)}
                  className="text-xs font-bold px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600"
                >
                  {resource.active ? "Disable" : "Enable"}
                </button>
              </li>
            ))}
          </ul>

          <form onSubmit={addResource} className="mt-5 flex flex-wrap gap-3">
            <input
              required
              value={newResource.name}
              onChange={(e) =>
                setNewResource((p) => ({ ...p, name: e.target.value }))
              }
              placeholder="Resource name"
              className="flex-1 min-w-[180px] p-2.5 rounded-xl border border-slate-200"
            />
            <input
              required
              value={newResource.number}
              onChange={(e) =>
                setNewResource((p) => ({ ...p, number: e.target.value }))
              }
              placeholder="Phone number"
              className="w-40 p-2.5 rounded-xl border border-slate-200"
            />
            <button
              type="submit"
              className="px-4 py-2.5 rounded-xl bg-teal-600 text-white text-sm font-bold"
            >
              Add
            </button>
          </form>
        </section>
      )}

      {tab === "quality" && quality && (
        <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100 space-y-4">
          <div className="grid gap-4 md:grid-cols-4">
            <Stat label="Turns" value={quality.turns} />
            <Stat label="Avg confidence" value={quality.confidence?.average} />
            <Stat label="Low-confidence %" value={quality.confidence?.lowConfidenceShare} />
            <Stat label="Avg latency (ms)" value={quality.latencyMs?.average} />
          </div>

          <div>
            <h4 className="text-xs font-bold text-slate-500 mb-2">Emotions</h4>
            <div className="flex flex-wrap gap-2 text-xs">
              {Object.entries(quality.emotionDistribution || {}).map(([key, value]) => (
                <span key={key} className="bg-slate-100 rounded-lg px-2 py-1">
                  {key}: {value}
                </span>
              ))}
            </div>
          </div>

          <div>
            <h4 className="text-xs font-bold text-slate-500 mb-2">Providers</h4>
            <div className="flex flex-wrap gap-2 text-xs">
              {Object.entries(quality.providerDistribution || {}).map(([key, value]) => (
                <span key={key} className="bg-slate-100 rounded-lg px-2 py-1">
                  {key}: {value}
                </span>
              ))}
            </div>
          </div>

          <p className="text-xs text-slate-400">
            Negative feedback: {quality.feedback?.negative ?? 0} of{" "}
            {quality.feedback?.total ?? 0}
          </p>
        </section>
      )}

      {tab === "analytics" && analytics && (
        <section className="bg-white p-6 rounded-3xl shadow-sm border border-slate-100 space-y-4">
          <div className="grid gap-4 md:grid-cols-4">
            <Stat label="Activation %" value={analytics.activation?.rate} />
            <Stat label="D7 retention %" value={analytics.retention?.d7?.rate} />
            <Stat label="D30 retention %" value={analytics.retention?.d30?.rate} />
            <Stat label="MAU" value={analytics.users?.monthlyActive} />
            <Stat label="Sessions / week" value={analytics.sessionsPerWeek} />
            <Stat label="Mood Δ" value={analytics.moodImprovement} />
            <Stat label="Crisis incidents" value={analytics.crisis?.incidents} />
            <Stat label="NPS" value={analytics.nps?.score} />
            <Stat
              label="Cost / active user (USD)"
              value={analytics.cost?.perActiveUserUsd}
            />
          </div>
          <p className="text-xs text-slate-400">
            Generated {new Date(analytics.generatedAt).toLocaleString()} · review
            rate {analytics.crisis?.reviewRate ?? "—"}%
          </p>
        </section>
      )}
    </div>
  );
};

export default AdminConsole;
