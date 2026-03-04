// frontend/app/(tabs)/_layout.js
import React from 'react';
import { Text, Platform, StyleSheet } from 'react-native';
import { Tabs } from 'expo-router';

// ─ Unicode-based tab icons (no external icon library needed) ─
function TabIcon({ label, focused }) {
  const icons = {
    Chat: '💬',
    Normativas: '📋',
    Perfil: '👤',
  };
  return (
    <Text style={{ fontSize: focused ? 22 : 20, opacity: focused ? 1 : 0.5 }}>
      {icons[label] || '●'}
    </Text>
  );
}

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: true,
        headerStyle: {
          backgroundColor: '#FFFFFF',
          ...Platform.select({
            web: { boxShadow: '0 1px 3px rgba(0,0,0,0.06)' },
            ios: {
              shadowColor: '#000',
              shadowOffset: { width: 0, height: 1 },
              shadowOpacity: 0.06,
              shadowRadius: 3,
            },
            android: { elevation: 2 },
          }),
        },
        headerTitleStyle: {
          fontWeight: '700',
          fontSize: 17,
          color: '#1E293B',
          letterSpacing: -0.3,
        },
        tabBarStyle: {
          backgroundColor: '#FFFFFF',
          borderTopWidth: 1,
          borderTopColor: '#E2E8F0',
          height: Platform.OS === 'ios' ? 88 : 64,
          paddingBottom: Platform.OS === 'ios' ? 28 : 8,
          paddingTop: 8,
        },
        tabBarActiveTintColor: '#2563EB',
        tabBarInactiveTintColor: '#94A3B8',
        tabBarLabelStyle: {
          fontSize: 12,
          fontWeight: '600',
          letterSpacing: 0.2,
        },
      }}
    >
      <Tabs.Screen
        name="chat"
        options={{
          title: 'Asistente',
          tabBarLabel: 'Chat',
          tabBarIcon: ({ focused }) => <TabIcon label="Chat" focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="knowledge"
        options={{
          title: 'Normativas y Oficios',
          tabBarLabel: 'Normativas',
          tabBarIcon: ({ focused }) => <TabIcon label="Normativas" focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: 'Mi Perfil',
          tabBarLabel: 'Perfil',
          tabBarIcon: ({ focused }) => <TabIcon label="Perfil" focused={focused} />,
        }}
      />
    </Tabs>
  );
}
