// frontend/src/stores/auth.js
import { create } from 'zustand';
import { Storage } from '../services/storage';

export const useAuthStore = create((set) => ({
  isAuthenticated: false,
  sessionId: null,
  user: null,

  initialize: async () => {
    try {
      const token = await Storage.getItemAsync('jwt_token');
      const sessionId = await Storage.getItemAsync('session_id');
      if (token) {
        set({
          isAuthenticated: true,
          sessionId: sessionId || generateUUID(),
          user: 'user',
        });
      }
    } catch (error) {
      console.error('Failed to initialize auth:', error);
    }
  },

  login: async (token, user) => {
    try {
      await Storage.setItemAsync('jwt_token', token);
      const sessionId = generateUUID();
      await Storage.setItemAsync('session_id', sessionId);
      set({ isAuthenticated: true, sessionId, user });
    } catch (error) {
      console.error('Failed to login:', error);
    }
  },

  logout: async () => {
    try {
      await Storage.deleteItemAsync('jwt_token');
      await Storage.deleteItemAsync('session_id');
      set({ isAuthenticated: false, sessionId: null, user: null });
    } catch (error) {
      console.error('Failed to logout:', error);
    }
  },
}));

function generateUUID() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export default useAuthStore;
