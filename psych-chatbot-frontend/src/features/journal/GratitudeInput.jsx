
import { useState } from 'react';
import axios from 'axios';
import { useDispatch } from 'react-redux';
import { fetchJournalEntries } from './journalSlice';
import { supabase } from '../../services/supabaseClient';

const GratitudeInput = () => {
  const [entry, setEntry] = useState('');
  const [moodScore, setMoodScore] = useState(5);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const dispatch = useDispatch();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!entry.trim() || isSubmitting) return;

    setIsSubmitting(true);
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      const accessToken = sessionData?.session?.access_token;
      if (!accessToken) {
        throw new Error("Not authenticated");
      }

      await axios.post(
        `${import.meta.env.VITE_BACKEND_URL}/api/v1/journal`,
        {
          entry: entry,
          mood_score: moodScore
        },
        {
          headers: { Authorization: `Bearer ${accessToken}` }
        }
      );
      
      setEntry('');
      setMoodScore(5);
      // Refresh the dashboard data
      const userId = sessionData?.session?.user?.id;
      if (userId) dispatch(fetchJournalEntries(userId));
      alert("Entry saved! Proud of you for checking in.");
    } catch (err) {
      console.error("Save failed:", err);
      alert("Small problem saving that. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="bg-white p-6 rounded-3xl shadow-sm border border-gray-100 mb-6">
      <h3 className="font-bold text-teal-800 mb-4 text-lg">Morning Reflection ☀️</h3>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm text-gray-500 mb-2">What are you grateful for today?</label>
          <textarea 
            className="w-full p-4 rounded-2xl bg-slate-50 border-none focus:ring-2 focus:ring-teal-500 min-h-[100px] text-gray-700"
            placeholder="I'm thankful for..."
            value={entry}
            onChange={(e) => setEntry(e.target.value)}
          />
        </div>

        <div>
          <label className="block text-sm text-gray-500 mb-2">How's your mood? (1 - 10)</label>
          <input 
            type="range" 
            min="1" 
            max="10" 
            value={moodScore} 
            onChange={(e) => setMoodScore(parseInt(e.target.value))}
            className="w-full h-2 bg-teal-100 rounded-lg appearance-none cursor-pointer accent-teal-600"
          />
          <div className="flex justify-between text-xs font-bold text-teal-600 mt-1">
            <span>Low</span>
            <span className="bg-teal-600 text-white px-2 py-0.5 rounded-full">{moodScore}</span>
            <span>Great</span>
          </div>
        </div>

        <button 
          type="submit" 
          disabled={isSubmitting}
          className="w-full py-3 bg-teal-600 text-white rounded-2xl font-bold hover:bg-teal-700 transition disabled:bg-gray-300"
        >
          {isSubmitting ? "Saving..." : "Log Reflection"}
        </button>
      </form>
    </div>
  );
};

export default GratitudeInput;
