/**
 * Feature Flag Service — Runtime feature gating with remote config.
 *
 * Supports:
 * - Local defaults (hardcoded)
 * - Remote overrides (Firebase Remote Config)
 * - User-segment targeting (beta users, providers, etc.)
 * - A/B testing variants
 * - Gradual rollout percentages
 */

export interface FeatureFlag {
  key: string;
  enabled: boolean;
  variant?: string;       // For A/B tests: 'control' | 'variant_a' | 'variant_b'
  rolloutPercentage?: number;
  metadata?: Record<string, any>;
}

// All feature flags with defaults
const DEFAULT_FLAGS: Record<string, FeatureFlag> = {
  // AI Features
  'ai.triage.enabled': {
    key: 'ai.triage.enabled',
    enabled: true,
  },
  'ai.triage.streaming': {
    key: 'ai.triage.streaming',
    enabled: false,  // Disabled until streaming is stable
  },
  'ai.medication.enabled': {
    key: 'ai.medication.enabled',
    enabled: true,
  },
  'ai.wellness.enabled': {
    key: 'ai.wellness.enabled',
    enabled: true,
  },
  'ai.labs.interpretation': {
    key: 'ai.labs.interpretation',
    enabled: false,  // Beta — provider-only
    rolloutPercentage: 10,
  },

  // Mobile Features
  'mobile.biometric.login': {
    key: 'mobile.biometric.login',
    enabled: true,
  },
  'mobile.offline.mode': {
    key: 'mobile.offline.mode',
    enabled: true,
  },
  'mobile.dark.mode': {
    key: 'mobile.dark.mode',
    enabled: true,
  },

  // Performance
  'perf.prefetch.dashboard': {
    key: 'perf.prefetch.dashboard',
    enabled: true,
  },
  'perf.lazy.images': {
    key: 'perf.lazy.images',
    enabled: true,
  },

  // Experiments
  'experiment.triage.ui.v2': {
    key: 'experiment.triage.ui.v2',
    enabled: false,
    variant: 'control',
    rolloutPercentage: 0,
  },
};

export class FeatureFlagService {
  private flags: Map<string, FeatureFlag>;
  private userId: string = '';
  private userSegments: Set<string> = new Set();

  constructor() {
    this.flags = new Map(
      Object.entries(DEFAULT_FLAGS)
    );
  }

  /**
   * Initialize with user context for targeting.
   */
  initialize(userId: string, segments: string[]): void {
    this.userId = userId;
    this.userSegments = new Set(segments);
  }

  /**
   * Fetch remote flag overrides.
   * Called on app startup and periodically (every 12 hours).
   */
  async fetchRemoteConfig(): Promise<void> {
    try {
      // In production: Firebase Remote Config or LaunchDarkly
      // const remoteFlags = await firebaseRemoteConfig.fetchAndActivate();
      // this.mergeRemoteFlags(remoteFlags);
    } catch {
      // Silent fail — use local defaults
    }
  }

  /**
   * Check if a feature is enabled for the current user.
   */
  isEnabled(flagKey: string): boolean {
    const flag = this.flags.get(flagKey);
    if (!flag) return false;

    // Check base enabled state
    if (!flag.enabled) return false;

    // Check rollout percentage (deterministic by user ID)
    if (flag.rolloutPercentage !== undefined && flag.rolloutPercentage < 100) {
      const hash = this.hashUserId(this.userId + flagKey);
      const bucket = hash % 100;
      return bucket < flag.rolloutPercentage;
    }

    return true;
  }

  /**
   * Get the A/B test variant for the current user.
   */
  getVariant(flagKey: string): string {
    const flag = this.flags.get(flagKey);
    return flag?.variant || 'control';
  }

  /**
   * Override a flag locally (for development/testing).
   */
  override(flagKey: string, enabled: boolean, variant?: string): void {
    const existing = this.flags.get(flagKey);
    if (existing) {
      this.flags.set(flagKey, { ...existing, enabled, variant });
    }
  }

  private hashUserId(input: string): number {
    let hash = 0;
    for (let i = 0; i < input.length; i++) {
      const char = input.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash |= 0;
    }
    return Math.abs(hash);
  }
}
