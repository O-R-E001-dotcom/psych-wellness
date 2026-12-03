import { useSelector } from "react-redux";

const themes = {
  joy: {
    gradient: "from-amber-100 via-yellow-50 to-white",
    msg: "The world blooms with you.",
  },
  sadness: {
    gradient: "from-sky-100 via-blue-50 to-white",
    msg: "Rest in the quiet calm of the water.",
  },
  fear: {
    gradient: "from-violet-100 via-purple-50 to-white",
    msg: "The forest is deep and steady. Breathe.",
  },
  anger: {
    gradient: "from-rose-100 via-red-50 to-white",
    msg: "Mountains stay steady through the storm.",
  },
  neutral: {
    gradient: "from-slate-100 via-slate-50 to-white",
    msg: "A moment of peace for your soul.",
  },
};

const TherapeuticVisual = () => {
  const emotion = useSelector((state) => state.chat.currentEmotion);
  const theme = themes[emotion] || themes.neutral;

  return (
    <div
      className={`relative rounded-3xl overflow-hidden shadow-sm border border-white h-64 mb-6 transition-colors duration-1000 bg-gradient-to-br ${theme.gradient}`}
      aria-label={theme.msg}
    >
      <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-white/40 blur-2xl" />
      <div className="absolute -left-12 bottom-0 h-48 w-48 rounded-full bg-white/30 blur-2xl" />
      <div className="absolute inset-0 flex items-end p-6">
        <p className="text-slate-700 italic text-sm leading-relaxed">
          {theme.msg}
        </p>
      </div>
    </div>
  );
};

export default TherapeuticVisual;
