import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

/**
 * A wrapper around SecureStore that safely falls back to localStorage on the Web.
 * Since expo-secure-store crashes Web builds, this is essential for cross-platform JWT ops.
 */
export const Storage = {
  getItemAsync: async (key) => {
    if (Platform.OS === 'web') {
      try {
        return localStorage.getItem(key);
      } catch (e) {
        console.error('Local storage unavailable', e);
        return null;
      }
    }
    return await SecureStore.getItemAsync(key);
  },
  
  setItemAsync: async (key, value) => {
    if (Platform.OS === 'web') {
      try {
        localStorage.setItem(key, value);
        return;
      } catch (e) {
        console.error('Local storage unavailable', e);
        return;
      }
    }
    return await SecureStore.setItemAsync(key, value);
  },

  deleteItemAsync: async (key) => {
    if (Platform.OS === 'web') {
      try {
        localStorage.removeItem(key);
        return;
      } catch (e) {
        console.error('Local storage unavailable', e);
        return;
      }
    }
    return await SecureStore.deleteItemAsync(key);
  }
};
