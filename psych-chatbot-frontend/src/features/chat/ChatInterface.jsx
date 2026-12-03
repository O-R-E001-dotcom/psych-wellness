import { useState, useEffect, useRef } from "react";
import { useDispatch, useSelector } from "react-redux";
import { postMessage, addLocalMessage } from "./chatSlice";

const ChatWindow = ({ userId }) => {
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const lang = "en-NG";
  const consentKey = userId ? `soulsync_consent_${userId}` : "soulsync_consent";
  const [hasConsented, setHasConsented] = useState(
    localStorage.getItem(consentKey) === "true",
  );

  const dispatch = useDispatch();
  const scrollRef = useRef();

  // Get state from Redux
  const { history, loading, isEmergency, currentEmotion, error } = useSelector(
    (state) => state.chat,
  );

  const getEmotionClass = (emotion) => {
    const map = {
      joy: "bg-joy",
      surprise: "bg-joy",
      sadness: "bg-sadness",
      loneliness: "bg-sadness",
      stress: "bg-sadness",
      fear: "bg-fear",
      anger: "bg-anger",
      disgust: "bg-neutral",
      confusion: "bg-neutral",
    };
    return map[emotion] || "bg-neutral";
  };

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    scrollRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history, loading]);

  const handleConsent = () => {
    localStorage.setItem(consentKey, "true");
    setHasConsented(true);
  };

  const handleSend = (e) => {
    e.preventDefault();
    if (!input.trim() || loading || isEmergency) return;

    // 1. Add message to local UI immediately
    dispatch(addLocalMessage(input));

    // 2. Send to Backend
    dispatch(postMessage({ message: input }));

    setInput("");
  };

  const startSpeechRecognition = () => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert("SpeechRecognition not supported");
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang =
      lang === "en-NG" ? "en-NG" : lang === "yo" ? "yo-NG" : "en-US";
    recognition.start();
    setListening(true);
    recognition.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      setInput(transcript);
      setListening(false);
    };
    recognition.onerror = () => setListening(false);
  };

  // --- 1. CONSENT VIEW ---
  if (!hasConsented) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] p-8 bg-white rounded-3xl border-2 border-dashed border-teal-100 text-center">
        <div className="bg-teal-50 p-4 rounded-full mb-4">🤝</div>
        <h2 className="text-xl font-bold text-teal-900 mb-2">
          Welcome to your safe space
        </h2>
        <p className="text-sm text-gray-500 mb-6 max-w-sm">
          SoulSync is an AI wellness companion. By clicking "I Accept," you
          understand I am not a doctor, and this is not a medical service.
        </p>
        <button
          onClick={handleConsent}
          className="bg-teal-600 text-white px-10 py-3 rounded-full font-bold hover:bg-teal-700 transition shadow-lg shadow-teal-100"
        >
          I Accept & Understand
        </button>
      </div>
    );
  }

  // --- 2. MAIN CHAT VIEW ---
  return (
    <div className="flex flex-col h-[80vh] bg-white rounded-2xl md:rounded-3xl shadow-xl overflow-hidden border border-gray-100 relative">
      {/* Messages Area */}
      <div className={`flex-1 overflow-y-auto p-4 md:p-6 space-y-4 emotion-bg ${getEmotionClass(currentEmotion)}`}>
        {history.length === 0 && (
          <div className="text-center py-10">
            <p className="text-gray-400 text-sm italic">
              How are you feeling today, friend?
            </p>
          </div>
        )}

        {history.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[85%] p-4 rounded-2xl shadow-sm ${
                msg.sender === "user"
                  ? "bg-teal-600 text-white rounded-br-none"
                  : "bg-slate-100 text-slate-800 rounded-bl-none border border-slate-200"
              }`}
            >
              <p className="text-sm leading-relaxed">{msg.text}</p>
              <span className="text-[10px] opacity-50 mt-1 block">
                {new Date(msg.timestamp).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 p-4 rounded-2xl animate-pulse flex gap-2">
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-100"></div>
              <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-200"></div>
            </div>
          </div>
        )}
        <div ref={scrollRef} />
      </div>

      {/* Input Area */}
      <form
        onSubmit={handleSend}
        className="p-1 md:p-4 bg-white border-t border-gray-100 pb-safe"
      >
        <div className="flex items-center gap-1 md:gap-2 bg-slate-50 p-1 rounded-xl md:rounded-2xl border border-slate-200 focus-within:border-teal-400 transition-all">
          <button
            type="button"
            onClick={startSpeechRecognition}
            className="p-2 md:p-3 text-gray-400 hover:text-teal-600 transition shrink-0"
            title="Speak in English or Pidgin"
          >
            🎙️{listening ? "Listening..." : "Speak"}
          </button>

          <input
            className="flex-1 bg-transparent p-1 md:p-2 focus:outline-none text-slate-700"
            placeholder={
              isEmergency
                ? "Chat disabled for your safety..."
                : "Type your heart out..."
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isEmergency || loading}
          />

          <button
            type="submit"
            disabled={!input.trim() || loading || isEmergency}
            className={`px-3 md:px-6 py-1 md:py-2 rounded-xl font-bold transition-all ${
              !input.trim() || loading || isEmergency
                ? "bg-slate-200 text-slate-400 cursor-not-allowed"
                : "bg-teal-600 text-white hover:bg-teal-700 shadow-md shadow-teal-100"
            }`}
          >
            Send
          </button>
        </div>
        {error && (
          <p className="text-[11px] text-center text-red-600 mt-2">{error}</p>
        )}
        <p className="text-[10px] text-center text-gray-400 mt-2">
          Your conversations are private to your account. SoulSync is not a
          medical service.
        </p>
      </form>

      {/* Emergency Overlay */}
      {isEmergency && (
        <div className="absolute inset-0 bg-white/60 backdrop-blur-sm flex items-center justify-center p-6 text-center">
          <div className="bg-white p-6 rounded-3xl shadow-2xl border border-red-100 max-w-xs">
            <p className="text-red-600 font-bold mb-2">Safety Notice</p>
            <p className="text-xs text-gray-600 mb-4">
              Please refer to the emergency resources provided in the modal.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default ChatWindow;
