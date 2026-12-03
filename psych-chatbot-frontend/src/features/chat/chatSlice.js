import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { supabase } from "../../services/supabaseClient";

const API_URL = import.meta.env.VITE_BACKEND_URL;

function parseSseChunk(raw) {
  let event = "message";
  let data = "";
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  }
  if (!data) return null;
  try {
    return { event, data: JSON.parse(data) };
  } catch {
    return null;
  }
}

async function accessToken() {
  const { data: sessionData } = await supabase.auth.getSession();
  const token = sessionData?.session?.access_token;
  if (!token) throw new Error("Not authenticated");
  if (!API_URL) throw new Error("Backend URL is not configured");
  return token;
}

/**
 * Streaming chat over Server-Sent Events.
 *
 * Events: meta -> delta* -> done, or resources -> done on the crisis path.
 */
export const streamMessage = createAsyncThunk(
  "chat/streamMessage",
  async ({ message, locale }, { dispatch, rejectWithValue }) => {
    try {
      const token = await accessToken();
      const response = await fetch(`${API_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
          "Accept-Language": locale || "en-NG",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message, locale }),
      });

      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        throw new Error(detail?.detail || "Failed to start the reply stream");
      }
      if (!response.body) throw new Error("Streaming is not supported here");

      dispatch(streamStarted());
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finished = {};

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let boundary = buffer.indexOf("\n\n");
        while (boundary !== -1) {
          const raw = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const parsed = parseSseChunk(raw);
          if (parsed) {
            if (parsed.event === "delta" && parsed.data?.text) {
              dispatch(streamDelta(parsed.data.text));
            } else if (parsed.event === "meta") {
              dispatch(streamMeta(parsed.data));
            } else if (parsed.event === "resources") {
              dispatch(streamResources(parsed.data));
            } else if (parsed.event === "done") {
              finished = parsed.data || {};
            } else if (parsed.event === "error") {
              throw new Error(parsed.data?.message || "The stream was interrupted");
            }
          }
          boundary = buffer.indexOf("\n\n");
        }
      }
      return finished;
    } catch (error) {
      return rejectWithValue(error.message);
    }
  },
);

/** Non-streaming reply, kept as a fallback for older backends. */
export const postMessage = createAsyncThunk(
  "chat/postMessage",
  async ({ message, locale }, { rejectWithValue }) => {
    try {
      const token = await accessToken();
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept-Language": locale || "en-NG",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message, locale }),
      });
      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        throw new Error(detail?.detail || "Failed to get response");
      }
      return await response.json();
    } catch (error) {
      return rejectWithValue(error.message);
    }
  },
);

export const fetchChatHistory = createAsyncThunk(
  "chat/fetchHistory",
  async (_, { rejectWithValue }) => {
    try {
      const token = await accessToken();
      const response = await fetch(`${API_URL}/chat/history`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error("Failed to fetch chat history");
      const data = await response.json();
      return data.history || [];
    } catch (error) {
      return rejectWithValue(error.message);
    }
  },
);

const chatSlice = createSlice({
  name: "chat",
  initialState: {
    history: [],
    currentEmotion: "neutral",
    loading: false,
    isEmergency: false,
    emergencyResources: [],
    error: null,
  },

  reducers: {
    addLocalMessage: (state, action) => {
      state.history.push({
        text: action.payload,
        sender: "user",
        timestamp: new Date().toISOString(),
      });
    },
    streamStarted: (state) => {
      state.loading = true;
      state.error = null;
      state.history.push({
        text: "",
        sender: "ai",
        streaming: true,
        timestamp: new Date().toISOString(),
      });
    },
    streamDelta: (state, action) => {
      for (let i = state.history.length - 1; i >= 0; i -= 1) {
        if (state.history[i].sender === "ai" && state.history[i].streaming) {
          state.history[i].text += action.payload;
          return;
        }
      }
    },
    streamMeta: (state, action) => {
      state.currentEmotion = action.payload?.emotion || "neutral";
    },
    streamResources: (state, action) => {
      const payload = action.payload || {};
      state.isEmergency = true;
      state.emergencyResources = payload.resources || [];
      const last = state.history[state.history.length - 1];
      if (last && last.sender === "ai" && last.streaming) {
        last.text = payload.reply || "";
        last.emotion = "crisis";
        last.streaming = false;
      }
    },
    clearEmergency: (state) => {
      state.isEmergency = false;
    },
    clearChat: (state) => {
      state.history = [];
      state.currentEmotion = "neutral";
      state.loading = false;
      state.isEmergency = false;
      state.emergencyResources = [];
      state.error = null;
    },
    setHistory: (state, action) => {
      state.history = action.payload || [];
    },
  },

  extraReducers: (builder) => {
    builder
      .addCase(streamMessage.fulfilled, (state, action) => {
        state.loading = false;
        const last = state.history[state.history.length - 1];
        if (last && last.sender === "ai") last.streaming = false;
        if (action.payload?.emotion) state.currentEmotion = action.payload.emotion;
        if (action.payload?.is_emergency) state.isEmergency = true;
      })
      .addCase(streamMessage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
        const last = state.history[state.history.length - 1];
        if (last && last.sender === "ai" && !last.text) state.history.pop();
      })
      .addCase(postMessage.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(postMessage.fulfilled, (state, action) => {
        state.loading = false;
        state.currentEmotion = action.payload.emotion;
        state.isEmergency = action.payload.is_emergency || false;
        state.emergencyResources = action.payload.resources || [];
        state.history.push({
          text: action.payload.reply,
          sender: "ai",
          emotion: action.payload.emotion,
          timestamp: new Date().toISOString(),
        });
      })
      .addCase(postMessage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(fetchChatHistory.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchChatHistory.fulfilled, (state, action) => {
        state.loading = false;
        const history = action.payload || [];
        const hydrated = history.flatMap((row) => {
          const items = [];
          if (row.user_message) {
            items.push({
              dbId: row.id,
              text: row.user_message,
              sender: "user",
              timestamp: row.created_at,
            });
          }
          if (row.ai_response) {
            items.push({
              dbId: row.id,
              text: row.ai_response,
              sender: "ai",
              emotion: row.emotion,
              timestamp: row.created_at,
            });
          }
          return items;
        });
        const seen = new Set();
        state.history = hydrated.filter((msg) => {
          const key = msg.dbId
            ? `${msg.dbId}-${msg.sender}`
            : `${msg.timestamp}-${msg.sender}-${msg.text}`;
          if (seen.has(key)) return false;
          seen.add(key);
          return true;
        });
      })
      .addCase(fetchChatHistory.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      });
  },
});

export const {
  addLocalMessage,
  streamStarted,
  streamDelta,
  streamMeta,
  streamResources,
  clearEmergency,
  clearChat,
  setHistory,
} = chatSlice.actions;

export default chatSlice.reducer;
