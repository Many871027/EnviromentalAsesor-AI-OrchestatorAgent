// frontend/app/(tabs)/knowledge.js
import React, { useState } from 'react';
import {
  View,
  Text,
  Pressable,
  StyleSheet,
  ActivityIndicator,
  Alert,
  ScrollView,
  Platform,
} from 'react-native';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import * as DocumentPicker from 'expo-document-picker';
import { getKnowledgeStatus, uploadDocuments } from '../../src/services/api/knowledge';

export default function KnowledgeScreen() {
  const [uploading, setUploading] = useState(false);
  const queryClient = useQueryClient();

  const { data: status, isLoading, error } = useQuery({
    queryKey: ['knowledge-status'],
    queryFn: getKnowledgeStatus,
    staleTime: 30000,
  });

  const uploadMutation = useMutation({
    mutationFn: uploadDocuments,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['knowledge-status'] });
      Alert.alert(
        'Éxito',
        `Subido: ${data.filename}\nFragmentos: ${data.chunks_stored}`
      );
    },
    onError: () => {
      Alert.alert('Error', 'No se pudieron subir los documentos');
    },
  });

  const handlePick = async () => {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: 'application/pdf',
        allowMultiSelection: true,
      });

      if (!result.canceled && result.assets && result.assets.length > 0) {
        setUploading(true);
        const uris = result.assets.map((asset) => asset.uri);
        await uploadMutation.mutateAsync(uris);
      }
    } catch (err) {
      Alert.alert('Error', 'Fallo al seleccionar documentos');
    } finally {
      setUploading(false);
    }
  };

  if (isLoading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#2563EB" />
        <Text style={styles.loadingText}>Cargando estado...</Text>
      </View>
    );
  }

  if (error) {
    return (
      <View style={styles.center}>
        <Text style={styles.errorIcon}>⚠️</Text>
        <Text style={styles.errorText}>Error al cargar el estado de normativas</Text>
        <Text style={styles.errorHint}>Verifique la conexión con el servidor</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* ── Header ── */}
      <View style={styles.header}>
        <Text style={styles.title}>Normativas y Oficios</Text>
        <Text style={styles.subtitle}>Gestión de documentos regulatorios</Text>
      </View>

      {/* ── Stats Grid ── */}
      <View style={styles.statsRow}>
        <View style={[styles.statCard, styles.statCardPrimary]}>
          <Text style={styles.statIcon}>📄</Text>
          <Text style={styles.statValue}>{status?.total_documents ?? 0}</Text>
          <Text style={styles.statLabel}>Total Documentos</Text>
        </View>
        <View style={styles.statCard}>
          <Text style={styles.statIcon}>✅</Text>
          <Text style={[styles.statValue, { color: '#10B981' }]}>
            {status?.status ?? 'Listo'}
          </Text>
          <Text style={styles.statLabel}>Estado</Text>
        </View>
      </View>

      {/* ── Collection Info ── */}
      <View style={styles.infoCard}>
        <View style={styles.infoRow}>
          <Text style={styles.infoLabel}>Colección Activa</Text>
          <Text style={styles.infoValue}>
            {status?.collection_name ?? 'N/A'}
          </Text>
        </View>
        <View style={styles.infoDivider} />
        <View style={styles.infoRow}>
          <Text style={styles.infoLabel}>Motor de Embeddings</Text>
          <Text style={styles.infoValue}>Tóarim Embedder v1.0</Text>
        </View>
      </View>

      {/* ── Upload Button ── */}
      <Pressable
        onPress={handlePick}
        style={({ pressed }) => [
          styles.button,
          pressed && styles.buttonPressed,
          uploading && styles.buttonDisabled,
        ]}
        disabled={uploading}
      >
        {uploading ? (
          <View style={styles.buttonInner}>
            <ActivityIndicator color="#fff" style={{ marginRight: 8 }} />
            <Text style={styles.buttonText}>Subiendo...</Text>
          </View>
        ) : (
          <View style={styles.buttonInner}>
            <Text style={{ fontSize: 18, marginRight: 8 }}>📤</Text>
            <Text style={styles.buttonText}>Subir Documentos PDF</Text>
          </View>
        )}
      </Pressable>

      <Text style={styles.hint}>
        Seleccione archivos PDF de normativas, oficios o lineamientos institucionales
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  center: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#F8FAFC',
    padding: 24,
  },
  loadingText: {
    fontSize: 14,
    color: '#64748B',
    marginTop: 12,
  },
  errorIcon: {
    fontSize: 48,
    marginBottom: 16,
  },
  errorText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#DC2626',
    textAlign: 'center',
  },
  errorHint: {
    fontSize: 14,
    color: '#94A3B8',
    marginTop: 8,
  },
  container: {
    flex: 1,
    backgroundColor: '#F8FAFC',
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 40,
  },
  header: {
    marginBottom: 24,
  },
  title: {
    fontSize: 26,
    fontWeight: '700',
    color: '#1E293B',
    letterSpacing: -0.5,
  },
  subtitle: {
    fontSize: 15,
    color: '#64748B',
    marginTop: 4,
  },

  // ── Stats ──
  statsRow: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 16,
  },
  statCard: {
    flex: 1,
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 20,
    alignItems: 'center',
    ...Platform.select({
      web: { boxShadow: '0 4px 16px rgba(148, 163, 184, 0.1)' },
      ios: {
        shadowColor: '#94A3B8',
        shadowOffset: { width: 0, height: 4 },
        shadowOpacity: 0.1,
        shadowRadius: 12,
      },
      android: { elevation: 3 },
    }),
  },
  statCardPrimary: {
    backgroundColor: '#EFF6FF',
    borderWidth: 1,
    borderColor: '#BFDBFE',
  },
  statIcon: {
    fontSize: 28,
    marginBottom: 8,
  },
  statValue: {
    fontSize: 28,
    fontWeight: '800',
    color: '#1E293B',
    marginBottom: 4,
  },
  statLabel: {
    fontSize: 12,
    fontWeight: '600',
    color: '#64748B',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },

  // ── Info Card ──
  infoCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 20,
    marginBottom: 24,
    ...Platform.select({
      web: { boxShadow: '0 4px 16px rgba(148, 163, 184, 0.1)' },
      ios: {
        shadowColor: '#94A3B8',
        shadowOffset: { width: 0, height: 4 },
        shadowOpacity: 0.1,
        shadowRadius: 12,
      },
      android: { elevation: 3 },
    }),
  },
  infoRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 8,
  },
  infoLabel: {
    fontSize: 14,
    color: '#64748B',
    fontWeight: '500',
  },
  infoValue: {
    fontSize: 14,
    fontWeight: '700',
    color: '#1E293B',
  },
  infoDivider: {
    height: 1,
    backgroundColor: '#E2E8F0',
    marginVertical: 4,
  },

  // ── Button ──
  button: {
    backgroundColor: '#2563EB',
    padding: 18,
    borderRadius: 16,
    alignItems: 'center',
  },
  buttonPressed: {
    opacity: 0.85,
  },
  buttonDisabled: {
    backgroundColor: '#94A3B8',
  },
  buttonInner: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  buttonText: {
    color: '#fff',
    fontWeight: '700',
    fontSize: 16,
    letterSpacing: 0.3,
  },
  hint: {
    fontSize: 13,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 14,
    lineHeight: 18,
  },
});
