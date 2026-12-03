
import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import { supabase } from '../../services/supabaseClient';

const API_URL = import.meta.env.VITE_BACKEND_URL;

export const postMessage = createAsyncThunk(
  'chat/postMessage',
  async ({ message }, { rejectWithValue }) => {
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      const accessToken = sessionData?.session?.access_token;
      if (!accessToken) {
        throw new Error('Not authenticated');
      }
      if (!API_URL) {
        throw new Error('Backend URL is not configured');
      }

      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${accessToken}`
        },
        body: JSON.stringify({ message })
      });

      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        throw new Error(detail?.detail || 'Failed to get response');
      }

      return await response.json();
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

export const fetchChatHistory = createAsyncThunk(
  'chat/fetchHistory',
  async (_, { rejectWithValue }) => {
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      const accessToken = sessionData?.session?.access_token;
      if (!accessToken) {
        throw new Error('Not authenticated');
      }
      if (!API_URL) {
        throw new Error('Backend URL is not configured');
      }

      const response = await fetch(`${API_URL}/chat/history`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      if (!response.ok) {
        throw new Error('Failed to fetch chat history');
      }
      const data = await response.json();
      return data.history || [];
    } catch (error) {
      return rejectWithValue(error.message);
    }
  }
);

const chatSlice = createSlice({
  name: 'chat',
  initialState: {
    history: [],
    currentEmotion: 'neutral',
    loading: false,
    isEmergency: false,
    emergencyResources: [],
    error: null,
  },

  reducers: {
    addLocalMessage: (state, action) => {
      state.history.push({ text: action.payload, sender: 'user', timestamp: new Date().toISOString() });
    },
    clearEmergency: (state) => {
      state.isEmergency = false;
    },
    clearChat: (state) => {
      state.history = [];
      state.currentEmotion = 'neutral';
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
      .addCase(postMessage.pending, (state) => { state.loading = true; state.error = null;})
      .addCase(postMessage.fulfilled, (state, action) => {
        state.loading = false;
        state.currentEmotion = action.payload.emotion;
        state.isEmergency = action.payload.is_emergency || false; 
        state.emergencyResources = action.payload.resources || [];
        state.history.push({ 
            text: action.payload.reply, 
            sender: 'ai', 
            emotion: action.payload.emotion,
            timestamp: new Date().toISOString() 
        });
      })
      .addCase(postMessage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      });
    builder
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
              sender: 'user',
              timestamp: row.created_at,
            });
          }
          if (row.ai_response) {
            items.push({
              dbId: row.id,
              text: row.ai_response,
              sender: 'ai',
              emotion: row.emotion,
              timestamp: row.created_at,
            });
          }
          return items;
        });
        const seen = new Set();
        state.history = hydrated.filter((msg) => {
          const key = msg.dbId ? `${msg.dbId}-${msg.sender}` : `${msg.timestamp}-${msg.sender}-${msg.text}`;
          if (seen.has(key)) return false;
          seen.add(key);
          return true;
        });
      })
      .addCase(fetchChatHistory.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      });
  }
});

export const { addLocalMessage, clearEmergency, clearChat, setHistory } = chatSlice.actions;
export default chatSlice.reducer;
