
import { configureStore } from '@reduxjs/toolkit';
import chatReducer from '../features/chat/chatSlice';
import journalReducer from '../features/journal/journalSlice';

export const store = configureStore({
  reducer: {
    chat: chatReducer,
    journal: journalReducer,
  },
  // Middleware is automatically set up by RTK, 
  // but you can add custom logging or persistence here.
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: false, // Useful when handling dates from Supabase
    }),
});