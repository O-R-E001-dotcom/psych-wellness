
import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import { supabase } from '../../services/supabaseClient';

export const fetchJournalEntries = createAsyncThunk('journal/fetch', async (userId) => {
  const { data, error } = await supabase
    .from('gratitude_journal')
    .select('*')
    .eq('user_id', userId)
    .order('created_at', { ascending: false });
  if (error) throw error;
  return data;
});

const journalSlice = createSlice({
  name: 'journal',
  initialState: {
    entries: [],
    loading: false,  // <-- Track Dashboard loading
    error: null,
  },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchJournalEntries.pending, (state) => {
        state.loading = true;
      })
      .addCase(fetchJournalEntries.fulfilled, (state, action) => {
        state.loading = false;
        state.entries = action.payload;
      })
      .addCase(fetchJournalEntries.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      });
  }
});

export default journalSlice.reducer;