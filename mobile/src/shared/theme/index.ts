export const palette = {
  primary: {
    50: '#F5F3FF',
    100: '#EDE9FE',
    200: '#DDD6FE',
    300: '#C4B5FD',
    400: '#A78BFA',
    500: '#8B5CF6',
    600: '#7C3AED',
    700: '#6D28D9',
    800: '#5B21B6',
    900: '#4C1D95',
  },
  slate: {
    50: '#F8FAFC',
    100: '#F1F5F9',
    200: '#E2E8F0',
    300: '#CBD5E1',
    400: '#94A3B8',
    500: '#64748B',
    600: '#475569',
    700: '#334155',
    800: '#1E293B',
    900: '#0F172A',
    950: '#020617',
  },
  emerald: {
    500: '#10B981',
    600: '#059669',
  },
  rose: {
    500: '#F43F5E',
    600: '#E11D48',
  },
  amber: {
    500: '#F59E0B',
    600: '#D97706',
  },
};

export const theme = {
  colors: {
    background: palette.slate[950],
    surface: palette.slate[900],
    surfaceLight: palette.slate[800],
    primary: palette.primary[600],
    text: palette.slate[50],
    textMuted: palette.slate[400],
    textInverse: palette.slate[950],
    border: palette.slate[800],
    success: palette.emerald[500],
    error: palette.rose[500],
    warning: palette.amber[500],
  },
  spacing: {
    xs: 4,
    sm: 8,
    md: 16,
    lg: 24,
    xl: 32,
    xxl: 48,
  },
  borderRadius: {
    sm: 4,
    md: 8,
    lg: 12,
    xl: 20,
    full: 9999,
  },
  typography: {
    fontFamily: 'Inter-Regular', // Placeholder for actual font
    sizes: {
      xs: 12,
      sm: 14,
      md: 16,
      lg: 18,
      xl: 20,
      xxl: 24,
      xxxl: 32,
    },
  },
};
