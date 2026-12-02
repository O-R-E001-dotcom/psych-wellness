
import { useEffect, useState } from "react";
import { supabase } from "../../services/supabaseClient";

const WeeklyReflection = ({ userId }) => {
  const [summary, setSummary] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchSummary = async () => {
      if (!userId) return;
      try {
        const { data: sessionData } = await supabase.auth.getSession();
        const accessToken = sessionData?.session?.access_token;
        if (!accessToken) {
          throw new Error("Not authenticated");
        }

        const res = await fetch(
          `${import.meta.env.VITE_BACKEND_URL}/journal/summary`,
          {
            headers: { Authorization: `Bearer ${accessToken}` }
          }
        );
        const data = await res.json();
        setSummary(data.summary);
      } catch (err) {
        setSummary("Your journey is unfolding. Keep writing!");
        console.error("Failed to fetch summary", err);
      } finally {
        setLoading(false);
      }
    };
    fetchSummary();
  }, [userId]);

  return (
    <div className="bg-gradient-to-r from-teal-500 to-emerald-600 p-6 rounded-2xl text-white shadow-inner mb-6">
      <h3 className="text-xl font-bold mb-2 flex items-center gap-2">
        🌟 Wellness Reflection
      </h3>
      {loading ? (
        <div className="h-4 bg-teal-600 animate-pulse rounded"></div>
      ) : (
        <p className="italic">"{summary}"</p>
      )}
    </div>
  );
};

export default WeeklyReflection;
