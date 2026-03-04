import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ScrollView,
  SafeAreaView,
  ActivityIndicator,
  Platform,
  StyleSheet,
  KeyboardAvoidingView,
  Keyboard,
  Animated,
  Easing,
} from 'react-native';
import LottieView from 'lottie-react-native';
import { globalStyles } from '../../src/styles';
import api from '../../src/services/api/client';
import { useAuthStore } from '../../src/stores/auth';

// ─────────────────────────────────────────────────────────────────────────────
// ASTRO-CLEAN ROBOT ASSISTANT — Animated with state-aware reactions
// ─────────────────────────────────────────────────────────────────────────────
export function RobotAssistant({ isThinking }) {
  const pulseAnim = useRef(new Animated.Value(1)).current;
  const glowAnim = useRef(new Animated.Value(0.3)).current;

  useEffect(() => {
    if (isThinking) {
      // Pulse animation when thinking
      Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.08,
            duration: 600,
            easing: Easing.inOut(Easing.ease),
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 600,
            easing: Easing.inOut(Easing.ease),
            useNativeDriver: true,
          }),
        ])
      ).start();
      // Glow ring animation
      Animated.loop(
        Animated.sequence([
          Animated.timing(glowAnim, {
            toValue: 0.8,
            duration: 800,
            useNativeDriver: true,
          }),
          Animated.timing(glowAnim, {
            toValue: 0.3,
            duration: 800,
            useNativeDriver: true,
          }),
        ])
      ).start();
    } else {
      pulseAnim.stopAnimation();
      glowAnim.stopAnimation();
      Animated.timing(pulseAnim, {
        toValue: 1,
        duration: 200,
        useNativeDriver: true,
      }).start();
      Animated.timing(glowAnim, {
        toValue: 0.3,
        duration: 200,
        useNativeDriver: true,
      }).start();
    }
  }, [isThinking]);

  return (
    <View
      style={chatStyles.robotWrapper}
      accessibilityLabel={
        isThinking
          ? 'Astro-Limpieza procesando la normativa...'
          : 'Astro-Limpieza saludando'
      }
      accessibilityRole="image"
    >
      {/* Glow ring behind robot when thinking */}
      {isThinking && (
        <Animated.View
          style={[
            chatStyles.glowRing,
            { opacity: glowAnim },
          ]}
        />
      )}
      <Animated.View style={{ transform: [{ scale: pulseAnim }] }}>
        <LottieView
          source={require('../../assets/robot-animation.json')}
          autoPlay={true}
          loop={true}
          speed={isThinking ? 1.8 : 0.7}
          style={chatStyles.robotLottie}
        />
      </Animated.View>
      <Text style={chatStyles.robotLabel}>
        {isThinking ? '🔍 Consultando normativa...' : '🤖 Astro-Limpieza'}
      </Text>
    </View>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// TIME-AWARE GREETING
// ─────────────────────────────────────────────────────────────────────────────
function getGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return 'Buenos días';
  if (hour < 18) return 'Buenas tardes';
  return 'Buenas noches';
}

// ─────────────────────────────────────────────────────────────────────────────
// TIMESTAMP FORMATTER
// ─────────────────────────────────────────────────────────────────────────────
function formatTime(timestamp) {
  const date = new Date(parseInt(timestamp));
  return date.toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit' });
}

// ─────────────────────────────────────────────────────────────────────────────
// MAIN DASHBOARD SCREEN
// ─────────────────────────────────────────────────────────────────────────────
export default function DashboardScreen() {
  const [message, setMessage] = useState('');
  const [feed, setFeed] = useState([]);
  const [loading, setLoading] = useState(false);
  const [activeRole, setActiveRole] = useState('Supervisor de Recursos Humanos');
  const scrollViewRef = useRef(null);

  const roles = [
    'Supervisor de Recursos Humanos',
    'Líder de Cuadrilla',
    'Auditor de Seguridad',
  ];
  const sessionId = useAuthStore((state) => state.sessionId);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (feed.length > 0 && scrollViewRef.current) {
      setTimeout(() => {
        scrollViewRef.current?.scrollToEnd({ animated: true });
      }, 150);
    }
  }, [feed.length]);

  const handleSend = useCallback(async () => {
    const trimmed = message.trim();
    if (!trimmed || loading) return;

    // Capture and clear immediately to prevent double-send
    setMessage('');
    Keyboard.dismiss();

    const userMsg = {
      id: Date.now().toString(),
      type: 'user',
      text: trimmed,
    };
    setFeed((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const response = await api.post('/v1/chat', {
        session_id: sessionId,
        message: trimmed,
        user_role: activeRole,
      });

      setFeed((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'ai',
          text: response.data.response_text,
          error: response.data.error,
        },
      ]);
    } catch (error) {
      console.error('Error de conexión al orquestador', error);
      setFeed((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'ai',
          text: 'Lo sentimos, ocurrió un error sistémico al conectar con el orquestador. Verifique su conexión e intente de nuevo.',
          error: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }, [message, loading, sessionId, activeRole]);

  // ── RENDER ──────────────────────────────────────────────────────────────
  return (
    <SafeAreaView style={globalStyles.safeArea}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
      >
        <View style={globalStyles.container}>
          {/* ── Robot Assistant ── */}
          <RobotAssistant isThinking={loading} />

          {/* ── Header ── */}
          <View style={[globalStyles.cardHeader, { marginTop: 4 }]}>
            <View style={chatStyles.headerBadge}>
              <Text style={chatStyles.headerBadgeText}>🏥</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={globalStyles.headerTitle}>{getGreeting()}</Text>
              <Text style={globalStyles.bodyText}>
                Área de Rehabilitación — 32 trabajadores activos
              </Text>
            </View>
          </View>

          {/* ── Role Chips ── */}
          <View style={globalStyles.chipHorizontalScroll}>
            <ScrollView horizontal showsHorizontalScrollIndicator={false}>
              {roles.map((role) => (
                <TouchableOpacity
                  key={role}
                  style={[
                    globalStyles.chip,
                    activeRole === role && globalStyles.chipActive,
                  ]}
                  onPress={() => setActiveRole(role)}
                  activeOpacity={0.7}
                >
                  <Text
                    style={[
                      globalStyles.chipText,
                      activeRole === role && globalStyles.chipTextActive,
                    ]}
                  >
                    {role}
                  </Text>
                </TouchableOpacity>
              ))}
            </ScrollView>
          </View>

          {/* ── Chat Feed ── */}
          <ScrollView
            ref={scrollViewRef}
            style={{ flex: 1 }}
            contentContainerStyle={chatStyles.feedContent}
            showsVerticalScrollIndicator={false}
            keyboardShouldPersistTaps="handled"
          >
            {feed.length === 0 && !loading && (
              <View style={chatStyles.emptyState}>
                <Text style={chatStyles.emptyIcon}>💬</Text>
                <Text style={chatStyles.emptyTitle}>
                  Asistente Inteligente
                </Text>
                <Text style={chatStyles.emptySubtitle}>
                  Solicite un oficio, distribuya personal o consulte normativas...
                </Text>
              </View>
            )}

            {feed.map((item) => {
              const isUser = item.type === 'user';
              return (
                <View
                  key={item.id}
                  style={[
                    chatStyles.bubbleRow,
                    isUser ? chatStyles.bubbleRowUser : chatStyles.bubbleRowAI,
                  ]}
                >
                  {!isUser && (
                    <View style={chatStyles.avatarAI}>
                      <Text style={{ fontSize: 14 }}>🤖</Text>
                    </View>
                  )}
                  <View
                    style={[
                      chatStyles.bubble,
                      isUser ? chatStyles.userBubble : chatStyles.aiBubble,
                      item.error && chatStyles.errorBubble,
                    ]}
                  >
                    <Text style={chatStyles.bubbleSender}>
                      {isUser ? 'Usted (Supervisor)' : 'Asistente Inteligente'}
                    </Text>
                    <Text
                      style={[
                        chatStyles.bubbleText,
                        isUser && chatStyles.userBubbleText,
                        item.error && chatStyles.errorText,
                      ]}
                      selectable
                    >
                      {item.text}
                    </Text>
                    <Text
                      style={[
                        chatStyles.bubbleTime,
                        isUser && { color: 'rgba(255,255,255,0.6)' },
                      ]}
                    >
                      {formatTime(item.id)}
                    </Text>
                  </View>
                </View>
              );
            })}

            {loading && (
              <View style={chatStyles.typingIndicator}>
                <ActivityIndicator size="small" color="#2563EB" />
                <Text style={chatStyles.typingText}>
                  Procesando consulta...
                </Text>
              </View>
            )}
          </ScrollView>

          {/* ── Sticky Input Bar ── */}
          <View style={chatStyles.inputBar}>
            <TextInput
              style={chatStyles.input}
              placeholder="Escriba una consulta, solicite un oficio o distribuya turnos..."
              placeholderTextColor="#94A3B8"
              value={message}
              onChangeText={setMessage}
              onSubmitEditing={handleSend}
              enablesReturnKeyAutomatically
              multiline
              maxLength={1000}
              returnKeyType="send"
              editable={!loading}
            />
            <TouchableOpacity
              onPress={handleSend}
              style={[
                chatStyles.sendButton,
                (!message.trim() || loading) && chatStyles.sendButtonDisabled,
              ]}
              disabled={!message.trim() || loading}
              activeOpacity={0.7}
            >
              <Text style={chatStyles.sendButtonText}>Enviar</Text>
            </TouchableOpacity>
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// CHAT-SPECIFIC STYLES
// ─────────────────────────────────────────────────────────────────────────────
const chatStyles = StyleSheet.create({
  // ── Robot ──
  robotWrapper: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 4,
  },
  robotLottie: {
    width: 110,
    height: 110,
  },
  robotLabel: {
    fontSize: 12,
    fontWeight: '600',
    color: '#64748B',
    marginTop: 2,
    letterSpacing: 0.3,
  },
  glowRing: {
    position: 'absolute',
    width: 130,
    height: 130,
    borderRadius: 65,
    backgroundColor: '#2563EB',
    ...Platform.select({
      web: { boxShadow: '0 0 30px rgba(37, 99, 235, 0.4)' },
      ios: {
        shadowColor: '#2563EB',
        shadowOffset: { width: 0, height: 0 },
        shadowOpacity: 0.4,
        shadowRadius: 20,
      },
      android: { elevation: 8 },
    }),
  },

  // ── Header Badge ──
  headerBadge: {
    width: 48,
    height: 48,
    borderRadius: 16,
    backgroundColor: '#DBEAFE',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  headerBadgeText: {
    fontSize: 22,
  },

  // ── Feed ──
  feedContent: {
    paddingTop: 8,
    paddingBottom: 16,
  },

  // ── Empty State ──
  emptyState: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingTop: 60,
    paddingHorizontal: 32,
  },
  emptyIcon: {
    fontSize: 48,
    marginBottom: 12,
  },
  emptyTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#1E293B',
    marginBottom: 8,
  },
  emptySubtitle: {
    fontSize: 14,
    color: '#94A3B8',
    textAlign: 'center',
    lineHeight: 20,
  },

  // ── Chat Bubbles ──
  bubbleRow: {
    flexDirection: 'row',
    marginBottom: 12,
    paddingHorizontal: 4,
  },
  bubbleRowUser: {
    justifyContent: 'flex-end',
  },
  bubbleRowAI: {
    justifyContent: 'flex-start',
  },
  avatarAI: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#EEF2FF',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 8,
    marginTop: 4,
  },
  bubble: {
    maxWidth: '78%',
    borderRadius: 18,
    paddingHorizontal: 16,
    paddingVertical: 10,
    ...Platform.select({
      web: { boxShadow: '0 2px 8px rgba(0,0,0,0.06)' },
      ios: {
        shadowColor: '#000',
        shadowOffset: { width: 0, height: 2 },
        shadowOpacity: 0.06,
        shadowRadius: 8,
      },
      android: { elevation: 2 },
    }),
  },
  userBubble: {
    backgroundColor: '#2563EB',
    borderBottomRightRadius: 4,
  },
  aiBubble: {
    backgroundColor: '#FFFFFF',
    borderBottomLeftRadius: 4,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  errorBubble: {
    backgroundColor: '#FEF2F2',
    borderColor: '#FECACA',
  },
  bubbleSender: {
    fontSize: 11,
    fontWeight: '700',
    color: '#94A3B8',
    marginBottom: 4,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  bubbleText: {
    fontSize: 15,
    color: '#1E293B',
    lineHeight: 22,
  },
  userBubbleText: {
    color: '#FFFFFF',
  },
  errorText: {
    color: '#DC2626',
  },
  bubbleTime: {
    fontSize: 10,
    color: '#94A3B8',
    marginTop: 4,
    textAlign: 'right',
  },

  // ── Typing Indicator ──
  typingIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: '#F8FAFC',
    borderRadius: 16,
    marginHorizontal: 4,
    alignSelf: 'flex-start',
  },
  typingText: {
    fontSize: 13,
    color: '#64748B',
    marginLeft: 8,
    fontStyle: 'italic',
  },

  // ── Input Bar ──
  inputBar: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    paddingVertical: 8,
    paddingHorizontal: 4,
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0',
    backgroundColor: '#F8FAFC',
    borderRadius: 20,
    marginBottom: Platform.OS === 'ios' ? 16 : 4,
    marginTop: 4,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 100,
    fontSize: 15,
    color: '#1E293B',
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: '#FFFFFF',
    borderRadius: 22,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    marginRight: 8,
    ...Platform.select({
      web: { outlineStyle: 'none' },
    }),
  },
  sendButton: {
    backgroundColor: '#2563EB',
    borderRadius: 22,
    paddingHorizontal: 20,
    paddingVertical: 12,
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: 44,
  },
  sendButtonDisabled: {
    backgroundColor: '#94A3B8',
  },
  sendButtonText: {
    color: '#FFFFFF',
    fontWeight: '700',
    fontSize: 14,
    letterSpacing: 0.3,
  },
});
