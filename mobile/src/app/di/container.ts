/**
 * Dependency Injection Container — Centralized service registration.
 *
 * Uses a lightweight service locator pattern (no heavy DI framework).
 * All dependencies are registered at app startup and resolved lazily.
 *
 * Why not InversifyJS/tsyringe: The overhead of decorator-based DI
 * frameworks in React Native (especially with Hermes) is measurable.
 * A simple container with typed getters provides the same testability
 * benefits with zero runtime cost.
 */

type Factory<T> = () => T;

class DIContainer {
  private singletons: Map<string, any> = new Map();
  private factories: Map<string, Factory<any>> = new Map();

  /**
   * Register a singleton service. Created on first resolve, cached after.
   */
  registerSingleton<T>(key: string, factory: Factory<T>): void {
    this.factories.set(key, factory);
  }

  /**
   * Register a transient service. New instance on every resolve.
   */
  registerTransient<T>(key: string, factory: Factory<T>): void {
    this.factories.set(`transient:${key}`, factory);
  }

  /**
   * Resolve a registered service.
   */
  resolve<T>(key: string): T {
    // Check for transient first
    const transientFactory = this.factories.get(`transient:${key}`);
    if (transientFactory) return transientFactory();

    // Singleton: return cached or create
    if (this.singletons.has(key)) return this.singletons.get(key);

    const factory = this.factories.get(key);
    if (!factory) throw new Error(`Service '${key}' not registered`);

    const instance = factory();
    this.singletons.set(key, instance);
    return instance;
  }

  /** Reset all singletons (for testing). */
  reset(): void {
    this.singletons.clear();
  }
}

// Global container instance
export const container = new DIContainer();

// Service keys (type-safe)
export const ServiceKeys = {
  // Core
  ApiClient: 'ApiClient',
  LocalDB: 'LocalDB',
  SecureStorage: 'SecureStorage',
  SyncEngine: 'SyncEngine',
  FeatureFlags: 'FeatureFlags',
  Analytics: 'Analytics',

  // AI
  OnDeviceInference: 'OnDeviceInference',

  // Repositories
  AuthRepository: 'AuthRepository',
  TriageRepository: 'TriageRepository',
  MedicationRepository: 'MedicationRepository',
  HealthRepository: 'HealthRepository',
  WellnessRepository: 'WellnessRepository',
} as const;

/**
 * Initialize all dependencies at app startup.
 * Called once in AppProviders.tsx before any screen renders.
 */
export function initializeDI(): void {
  // Core services
  container.registerSingleton(ServiceKeys.ApiClient, () => {
    // Axios instance with auth interceptor, retry, and cert pinning
    return createApiClient();
  });

  container.registerSingleton(ServiceKeys.SyncEngine, () => {
    const { SyncEngine } = require('../sync/SyncEngine');
    const apiClient = container.resolve(ServiceKeys.ApiClient);
    const localDB = container.resolve(ServiceKeys.LocalDB);
    return new SyncEngine(apiClient, localDB);
  });

  container.registerSingleton(ServiceKeys.FeatureFlags, () => {
    const { FeatureFlagService } = require('../../core/config/FeatureFlags');
    return new FeatureFlagService();
  });

  // Repositories (transient — new instance per feature screen)
  container.registerTransient(ServiceKeys.TriageRepository, () => {
    const { TriageRepository } = require('../../features/triage/data/repositories/TriageRepository');
    return new TriageRepository(
      container.resolve(ServiceKeys.ApiClient),
      container.resolve(ServiceKeys.LocalDB),
      container.resolve(ServiceKeys.OnDeviceInference),
    );
  });
}

function createApiClient() {
  // Placeholder — in production: Axios with interceptors
  return {
    get: async (url: string, config?: any) => ({ data: {} }),
    post: async (url: string, data?: any) => ({ data: {} }),
  };
}
