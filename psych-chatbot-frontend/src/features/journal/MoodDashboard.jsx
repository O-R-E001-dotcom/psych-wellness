import { useEffect, useRef } from "react";
import { useDispatch, useSelector } from "react-redux";
import { fetchJournalEntries } from "./journalSlice";
import WeeklyReflection from "./WeeklyReflection";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
const MoodDashboard = ({ userId }) => {
  const dispatch = useDispatch();
  const { entries, loading } = useSelector((state) => state.journal);
  const reportRef = useRef(); // Reference for PDF export

  useEffect(() => {
    if (userId) dispatch(fetchJournalEntries(userId));
  }, [dispatch, userId]);

  const downloadPDF = async () => {
    const element = reportRef.current;
    if (!element) return;

    try {
      // Load the heavy PDF libraries only when the user asks for an export.
      const [{ default: html2canvas }, { default: jsPDF }] = await Promise.all([
        import("html2canvas"),
        import("jspdf"),
      ]);

      const canvas = await html2canvas(element, { scale: 2 });
      const data = canvas.toDataURL("image/png");

      const pdf = new jsPDF("p", "mm", "a4");
      const imgProps = pdf.getImageProperties(data);
      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = (imgProps.height * pdfWidth) / imgProps.width;

      pdf.text("SoulSync Wellness Report", 10, 10);
      pdf.addImage(data, "PNG", 0, 15, pdfWidth, pdfHeight);
      pdf.save(`SoulSync_Report_${new Date().toLocaleDateString()}.pdf`);
    } catch (error) {
      console.error("PDF export failed", error);
      alert("Could not create the PDF. Please try again.");
    }
  };

  // Format data for the chart (taking last 7 entries)
  const chartData = [...entries]
    .reverse()
    .slice(-7)
    .map((entry) => ({
      date: new Date(entry.created_at).toLocaleDateString("en-NG", {
        weekday: "short",
      }),
      mood: entry.mood_score,
    }));

  if (loading)
    return (
      <div className="p-10 text-center animate-pulse text-teal-600 font-medium">
        Analyzing your journey...
      </div>
    );

  return (
    <div className="space-y-6">
      {/* Action Button */}
      <div className="flex justify-end">
        <button
          onClick={downloadPDF}
          className="flex items-center gap-2 px-4 py-2 bg-white border border-teal-200 text-teal-700 rounded-xl font-bold hover:bg-teal-50 transition shadow-sm"
        >
          <span>📥</span> Download PDF for Therapist
        </button>
      </div>

      {/* This ref captures the content below */}
      <div ref={reportRef} className="bg-slate-50 p-4 rounded-3xl">
        <WeeklyReflection userId={userId} />

        {/* The "What": Data Visualization */}
        <div className="bg-white p-6 rounded-3xl shadow-sm border border-gray-100">
          <div className="flex justify-between items-center mb-6">
            <h3 className="text-xl font-bold text-gray-800">Mood Trends</h3>
            <div className="flex gap-2">
              <span className="w-3 h-3 bg-teal-500 rounded-full animate-pulse"></span>
              <span className="text-xs text-gray-400 font-medium">
                Real-time Analysis
              </span>
            </div>
          </div>

          <div className="h-64 w-full">
            {entries.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="colorMood" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0d9488" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#0d9488" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="#f1f5f9"
                  />
                  <XAxis dataKey="date" axisLine={false} tickLine={false} />
                  <YAxis hide domain={[0, 10]} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "15px",
                      border: "none",
                      boxShadow: "0 10px 15px rgba(0,0,0,0.1)",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="mood"
                    stroke="#0d9488"
                    strokeWidth={3}
                    fill="url(#colorMood)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-gray-400 italic">
                No data points yet. Start journaling to see your trends!
              </div>
            )}
          </div>

          {/* 3. Quick Stats Footer */}
          <div className="mt-6 pt-6 border-t border-gray-50 flex justify-around">
            <div className="text-center">
              <p className="text-2xl font-black text-teal-800">
                {entries.length}
              </p>
              <p className="text-[10px] uppercase text-gray-400 font-bold">
                Total entries
              </p>
            </div>
            <div className="text-center border-x border-gray-100 px-8">
              <p className="text-2xl font-black text-teal-800">
                {entries.length > 0
                  ? (
                      entries.reduce((a, b) => a + b.mood_score, 0) /
                      entries.length
                    ).toFixed(1)
                  : "-"}
              </p>
              <p className="text-[10px] uppercase text-gray-400 font-bold">
                Average Mood
              </p>
            </div>
          </div>
        </div>

        {/* Footer for the PDF */}
        <p className="mt-4 text-[10px] text-gray-400 text-center italic">
          Generated by SoulSync AI - Wellness Support System
        </p>
      </div>
    </div>
  );
};

export default MoodDashboard;
