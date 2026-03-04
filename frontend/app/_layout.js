// frontend/app/_layout.js
import React, { useEffect } from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { QueryProvider } from '../src/services/query';
import { useAuthStore } from '../src/stores/auth';

export default function RootLayout() {
  const { isAuthenticated, initialize } = useAuthStore();

  useEffect(() => {
    initialize();
  }, []);

  return (
    <QueryProvider>
      <StatusBar style="auto" />
      <Stack
        screenOptions={{
          headerShown: false,
        }}
      >
        {!isAuthenticated ? (
          <Stack.Screen name="(auth)/auth" />
        ) : (
          <Stack.Screen name="(tabs)" />
        )}
      </Stack>
    </QueryProvider>
  );
}
