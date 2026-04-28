/**
 * Triage Domain Entities — Pure domain models with no framework dependencies.
 * These represent the core business objects for symptom triage.
 */

export type UrgencyLevel = 'emergency' | 'urgent' | 'semi_urgent' | 'routine' | 'self_care';

export type SessionState = 'active' | 'completed' | 'escalated' | 'expired';

export interface TriageSession {
  id: string;
  patientId: string;
  state: SessionState;
  initialComplaint: string;
  urgencyLevel?: UrgencyLevel;
  confidenceScore?: number;
  createdAt: Date;
  completedAt?: Date;
  modelUsed?: string;
}

export interface TriageMessage {
  id: string;
  sessionId: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  confidenceScore?: number;
  citations?: Citation[];
  followUpSuggestions?: string[];
  createdAt: Date;
}

export interface Citation {
  source: string;
  title: string;
}

export interface TriageAssessment {
  sessionId: string;
  urgencyLevel: UrgencyLevel;
  confidenceScore: number;
  possibleConditions: PossibleCondition[];
  recommendations: string[];
  safetyFlags: string[];
  requiresEscalation: boolean;
  disclaimer: string;
  modelUsed: string;
  latencyMs: number;
}

export interface PossibleCondition {
  name: string;
  probability: number;
  icd10Code?: string;
}

export interface SymptomEntry {
  id: string;
  description: string;
  severity: number; // 1-10
  duration?: string;
  location?: string;
  onset?: string;
  associatedSymptoms?: string[];
}

/**
 * Urgency color mapping for UI rendering.
 * Used by UrgencyBadge component.
 */
export const URGENCY_CONFIG: Record<UrgencyLevel, {
  label: string;
  color: string;
  bgColor: string;
  icon: string;
  action: string;
}> = {
  emergency: {
    label: 'Emergency',
    color: '#DC2626',
    bgColor: '#FEE2E2',
    icon: '🚨',
    action: 'Call 911 immediately',
  },
  urgent: {
    label: 'Urgent',
    color: '#EA580C',
    bgColor: '#FFF7ED',
    icon: '⚠️',
    action: 'Seek care within 2-4 hours',
  },
  semi_urgent: {
    label: 'Semi-Urgent',
    color: '#D97706',
    bgColor: '#FFFBEB',
    icon: '🔶',
    action: 'Schedule appointment within 24-48 hours',
  },
  routine: {
    label: 'Routine',
    color: '#2563EB',
    bgColor: '#EFF6FF',
    icon: '📋',
    action: 'Schedule routine appointment',
  },
  self_care: {
    label: 'Self-Care',
    color: '#16A34A',
    bgColor: '#F0FDF4',
    icon: '✅',
    action: 'Monitor at home with self-care measures',
  },
};
