import { StyleSheet, Platform } from 'react-native';

const COLORS = {
  primary: '#2563EB',      // Trust-inducing medical blue
  primaryLight: '#DBEAFE', // Soft blue for active states/chips
  background: '#F8FAFC',   // Cool off-white for the app background
  surface: '#FFFFFF',      // Pure white for cards
  textMain: '#1E293B',     // Deep slate for readable primary text
  textMuted: '#64748B',    // Gray for secondary info 
  border: '#E2E8F0',       // Subtle dividers
  success: '#10B981',      // Green for active status
};

export const globalStyles = StyleSheet.create({
  // --- LAYOUT ---
  safeArea: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  container: {
    flex: 1,
    paddingHorizontal: 20,
    paddingTop: 16,
  },
  
  // --- TYPOGRAPHY ---
  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: COLORS.textMain,
    letterSpacing: -0.5,
  },
  subHeader: {
    fontSize: 16,
    fontWeight: '600',
    color: COLORS.textMain,
    marginTop: 24,
    marginBottom: 12,
  },
  bodyText: {
    fontSize: 14,
    fontWeight: '400',
    color: COLORS.textMuted,
    lineHeight: 20,
  },

  // --- COMPONENT STYLES (Cards & Modals) ---
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 20,
    padding: 16,
    marginBottom: 16,
    // Modern soft shadow
    ...Platform.select({
      ios: {
        shadowColor: '#94A3B8',
        shadowOffset: { width: 0, height: 8 },
        shadowOpacity: 0.15,
        shadowRadius: 12,
      },
      android: {
        elevation: 4,
      },
      web: {
        boxShadow: '0 8px 24px rgba(148, 163, 184, 0.15)',
      }
    }),
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  avatarImg: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: COLORS.primaryLight,
    marginRight: 12,
  },

  // --- SEARCH & INPUTS ---
  searchContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    paddingHorizontal: 16,
    height: 56,
    marginTop: 16,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  searchInput: {
    flex: 1,
    fontSize: 15,
    color: COLORS.textMain,
    marginLeft: 8,
    outlineStyle: 'none', // Needed to strip focus rings on web
  },

  // --- BUTTONS & CHIPS ---
  chipHorizontalScroll: {
    flexDirection: 'row',
    marginTop: 16,
    marginBottom: 16,
    // Provide a reasonable max height so it doesn't push the feed down too far
    maxHeight: 48, 
  },
  chip: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    backgroundColor: COLORS.surface,
    borderRadius: 20,
    marginRight: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    justifyContent: 'center',
    height: 38,
  },
  chipActive: {
    backgroundColor: COLORS.primary,
    borderColor: COLORS.primary,
  },
  chipText: {
    color: COLORS.textMuted,
    fontSize: 14,
    fontWeight: '500',
  },
  chipTextActive: {
    color: COLORS.surface,
  },
  
  // --- STICKY CTA ---
  primaryButton: {
    backgroundColor: COLORS.primary,
    borderRadius: 16,
    height: 56,
    alignItems: 'center',
    justifyContent: 'center',
    width: '100%',
  },
  primaryButtonText: {
    color: COLORS.surface,
    fontSize: 16,
    fontWeight: '600',
  }
});
