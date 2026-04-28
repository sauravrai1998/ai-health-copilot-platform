# Mobile Architecture — Deep Dive

## Architecture Pattern: Clean Architecture + MVVM

```
┌──────────────────────────────────────────────────────────────┐
│                                                              │
│                    PRESENTATION LAYER                        │
│                                                              │
│   ┌────────────┐    ┌────────────┐    ┌────────────┐        │
│   │   Screens  │───▶│ ViewModels │───▶│   State    │        │
│   │ (React     │    │ (Custom    │    │ (Zustand   │        │
│   │ Components)│◀───│  Hooks)    │◀───│  Stores)   │        │
│   └────────────┘    └─────┬──────┘    └────────────┘        │
│                           │                                  │
│   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─  │
│          DEPENDENCY RULE: │ only points inward               │
│   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─  │
│                           ▼                                  │
│                    DOMAIN LAYER                              │
│                  (Pure TypeScript)                            │
│   ┌────────────┐    ┌────────────┐    ┌────────────┐        │
│   │  Entities  │    │ Use Cases  │    │ Repository │        │
│   │            │    │            │    │ Interfaces │        │
│   └────────────┘    └─────┬──────┘    └─────┬──────┘        │
│                           │                 │                │
│   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─  │
│          DEPENDENCY RULE: │ implementations │ satisfy        │
│   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─ ─ ┼ ─ ─ ─ ─ ─ ─  │
│                           ▼                 ▼                │
│                      DATA LAYER                              │
│   ┌────────────┐    ┌────────────┐    ┌────────────┐        │
│   │ Repository │    │   Remote   │    │   Local    │        │
│   │   Impls    │    │DataSources │    │DataSources │        │
│   └────────────┘    └────────────┘    └────────────┘        │
│                                                              │
│   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─  │
│                                                              │
│                 CORE / INFRASTRUCTURE                        │
│   ┌──────┐  ┌───────┐  ┌──────┐  ┌───────┐  ┌──────────┐  │
│   │  DI  │  │Network│  │ Sync │  │Storage│  │ Security │  │
│   └──────┘  └───────┘  └──────┘  └───────┘  └──────────┘  │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

## MVVM Implementation Pattern

```typescript
// The ViewModel is a custom hook that owns state and business logic.
// The View (Screen) is a pure rendering function.
// The Domain layer is framework-agnostic pure TypeScript.

// View → ViewModel → UseCase → Repository (interface) → DataSource
//                                    ↑
//                            Repository (impl) in Data layer
```

### State Flow

```
┌────────┐    Action     ┌───────────┐    Execute    ┌─────────┐
│  View  │──────────────▶│ ViewModel │──────────────▶│ UseCase │
│(Screen)│               │  (Hook)   │               │         │
└────────┘               └─────┬─────┘               └────┬────┘
     ▲                         │                          │
     │                         │                          ▼
     │    Reactive State       │                   ┌────────────┐
     │◀────────────────────────┘                   │ Repository │
     │    (Zustand Store)                          │ (Interface)│
     │                                             └─────┬──────┘
     │                                                   │
     │                                                   ▼
     │                                            ┌────────────┐
     │                                            │ Repository │
     │                                            │   (Impl)   │
     │                                            └──┬──────┬──┘
     │                                               │      │
     │                                          ┌────┘      └────┐
     │                                          ▼                ▼
     │                                   ┌──────────┐    ┌──────────┐
     │                                   │  Remote  │    │  Local   │
     │                                   │   API    │    │   DB     │
     │                                   └──────────┘    └──────────┘
```

---

## Offline-First Sync Engine

### Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                     SYNC ENGINE                              │
│                                                              │
│  ┌─────────────────┐                                         │
│  │  Operation Queue │ ◀── Writes go here when offline        │
│  │  (Persistent)    │                                         │
│  │                  │     ┌──────────────────────────┐       │
│  │  op_id: uuid     │     │   Network Monitor        │       │
│  │  entity: string  │     │                          │       │
│  │  action: CUD     │     │   Online ──▶ Flush Queue │       │
│  │  payload: json   │     │   Offline ──▶ Queue Ops  │       │
│  │  timestamp: ts   │     └──────────────────────────┘       │
│  │  retries: int    │                                         │
│  │  status: enum    │                                         │
│  └────────┬────────┘                                         │
│           │                                                   │
│           ▼                                                   │
│  ┌─────────────────┐    ┌──────────────────────────┐         │
│  │  Sync Scheduler │───▶│  Conflict Resolver       │         │
│  │                 │    │                          │         │
│  │  - Batch ops    │    │  Strategy per entity:    │         │
│  │  - Priority sort│    │  - Vitals: LWW           │         │
│  │  - Retry w/     │    │  - Profile: LWW          │         │
│  │    backoff      │    │  - Clinical: Vector Clock│         │
│  │  - Idempotency  │    │  - Meds: Manual Merge    │         │
│  └─────────────────┘    └──────────────────────────┘         │
│                                                              │
│  ┌──────────────────────────────────────────────────┐        │
│  │  Sync Status Events                               │        │
│  │                                                    │        │
│  │  PENDING → SYNCING → SYNCED                       │        │
│  │                   → CONFLICT → RESOLVED           │        │
│  │                   → FAILED → RETRY                │        │
│  └──────────────────────────────────────────────────┘        │
└──────────────────────────────────────────────────────────────┘
```

### Conflict Resolution Strategy

| Entity Type | Strategy | Rationale |
|-------------|----------|-----------|
| Vitals/Metrics | Last-Write-Wins (LWW) | Sensor data is append-only; latest reading is authoritative |
| User Profile | Last-Write-Wins | Low contention; user is single writer |
| Clinical Notes | Vector Clock + 3-way merge | Multi-provider editing requires semantic merge |
| Medication List | Manual Resolution + Alert | Safety-critical; conflicts must surface to user/provider |
| AI Assessments | Server Authoritative | AI outputs should not be locally modified |
| Appointments | Server Authoritative + Local Cache | Booking requires server coordination |

### Sync Prioritization

```
Priority Queue:
  P0 (Immediate):  Emergency data, critical vitals, medication changes
  P1 (High):       Triage results, appointment changes
  P2 (Normal):     Profile updates, preferences, routine vitals
  P3 (Low):        Analytics events, read receipts, non-critical cache
```

---

## Performance Optimization Strategy

### Startup Time Budget (Target: < 2 seconds cold start)

```
┌──────────────────────────────────────────────────────┐
│                STARTUP TIMELINE                       │
│                                                      │
│  0ms────────200ms──────500ms──────1000ms──────2000ms │
│  │           │          │           │           │     │
│  ├───────────┤          │           │           │     │
│  │ JS Bundle │          │           │           │     │
│  │   Load    │          │           │           │     │
│  │ (Hermes)  │          │           │           │     │
│  │           ├──────────┤           │           │     │
│  │           │   DI     │           │           │     │
│  │           │Container │           │           │     │
│  │           │  Init    │           │           │     │
│  │           │          ├───────────┤           │     │
│  │           │          │  Critical │           │     │
│  │           │          │   Data    │           │     │
│  │           │          │   Load    │           │     │
│  │           │          │           ├───────────┤     │
│  │           │          │           │   Render  │     │
│  │           │          │           │   First   │     │
│  │           │          │           │   Screen  │     │
│  │           │          │           │           │     │
│  └──────────────────────────────────────────────┘     │
│                                                      │
│  Techniques:                                         │
│  • Hermes pre-compiled bytecode                      │
│  • Lazy DI container (register, resolve on-demand)   │
│  • Skeleton screens before data loads                │
│  • Critical data pre-cached in secure storage        │
│  • Deferred feature module initialization            │
│  • Background TFLite model loading                   │
└──────────────────────────────────────────────────────┘
```

### Memory Optimization

```
Strategy                          Implementation
────────────────────────────────  ──────────────────────────────────
Lazy feature loading              Dynamic imports per feature module
Image optimization                Progressive JPEG, WebP, cached
List virtualization               FlashList with estimated item size
Background task cleanup           Cancel subscriptions on unmount
TFLite model lifecycle            Load on-demand, unload when idle
Cache eviction                    LRU with configurable max size
Large dataset pagination          Cursor-based infinite scroll
Memory pressure monitoring        AppState + native memory warnings
```

### Caching Strategy (Multi-Layer)

```
┌──────────────────────────────────────────────────────┐
│                 CACHING LAYERS                        │
│                                                      │
│  Layer 1: In-Memory (Zustand)                        │
│  ├── TTL: 5 minutes                                  │
│  ├── Scope: Current session                          │
│  ├── Use: Active screen data, user preferences       │
│  └── Eviction: LRU, 50MB max                         │
│                                                      │
│  Layer 2: React Query Cache                          │
│  ├── TTL: Configurable per query                     │
│  ├── Scope: App lifecycle                            │
│  ├── Use: API responses, stale-while-revalidate      │
│  └── Strategy: Background refetch on focus            │
│                                                      │
│  Layer 3: WatermelonDB (SQLite)                      │
│  ├── TTL: Until explicit invalidation                │
│  ├── Scope: Persistent across launches               │
│  ├── Use: Health records, offline data, sync queue    │
│  └── Index: Optimized for common queries             │
│                                                      │
│  Layer 4: Encrypted Keychain                         │
│  ├── TTL: Until logout / token expiry                │
│  ├── Scope: Persistent, hardware-backed              │
│  ├── Use: Auth tokens, encryption keys, PHI keys     │
│  └── Security: AES-256, biometric gate               │
│                                                      │
└──────────────────────────────────────────────────────┘
```

---

## Feature Flag & Remote Config System

```
┌──────────────────────────────────────────────────────┐
│              FEATURE FLAG ARCHITECTURE                │
│                                                      │
│  ┌────────────────┐     ┌────────────────┐           │
│  │  Remote Config │────▶│  Flag Cache    │           │
│  │  (Firebase /   │     │  (AsyncStorage │           │
│  │   LaunchDarkly)│     │   encrypted)   │           │
│  └────────────────┘     └───────┬────────┘           │
│                                 │                     │
│                                 ▼                     │
│  ┌──────────────────────────────────────────┐        │
│  │          FeatureFlagProvider             │        │
│  │                                          │        │
│  │  isEnabled(flag: string): boolean        │        │
│  │  getVariant(flag: string): Variant       │        │
│  │  getConfig<T>(key: string): T            │        │
│  └──────────────────────────────────────────┘        │
│                                                      │
│  Usage:                                              │
│  ┌──────────────────────────────────────────┐        │
│  │  if (flags.isEnabled('ai_wellness_v2')) { │        │
│  │    return <WellnessCoachV2 />;            │        │
│  │  }                                        │        │
│  │  return <WellnessCoachV1 />;              │        │
│  └──────────────────────────────────────────┘        │
│                                                      │
│  Flag Categories:                                    │
│  • release: Gate new features behind flags            │
│  • experiment: A/B test UI variants                   │
│  • ops: Circuit breakers, degraded mode               │
│  • compliance: Region-specific feature gating         │
└──────────────────────────────────────────────────────┘
```

---

## Modular Super-App Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    MODULE FEDERATION                          │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │                    App Shell                             │ │
│  │   Navigation · Auth · Core Services · Module Registry   │ │
│  └─────────────────────┬───────────────────────────────────┘ │
│                        │                                      │
│         ┌──────────────┼──────────────────────┐              │
│         │              │                      │              │
│         ▼              ▼                      ▼              │
│  ┌─────────────┐ ┌─────────────┐     ┌─────────────┐       │
│  │ Module:     │ │ Module:     │     │ Module:     │       │
│  │ Symptom     │ │ Medication  │ ... │ Emergency   │       │
│  │ Triage      │ │ Intelligence│     │ Workflow    │       │
│  │             │ │             │     │             │       │
│  │ Own:        │ │ Own:        │     │ Own:        │       │
│  │ - Screens   │ │ - Screens   │     │ - Screens   │       │
│  │ - ViewModel │ │ - ViewModel │     │ - ViewModel │       │
│  │ - UseCases  │ │ - UseCases  │     │ - UseCases  │       │
│  │ - Repository│ │ - Repository│     │ - Repository│       │
│  │ - DI Module │ │ - DI Module │     │ - DI Module │       │
│  └─────────────┘ └─────────────┘     └─────────────┘       │
│                                                              │
│  Module Contract (Interface):                                │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  interface FeatureModule {                              │  │
│  │    id: string;                                          │  │
│  │    name: string;                                        │  │
│  │    version: string;                                     │  │
│  │    routes: Route[];                                     │  │
│  │    diModule: ContainerModule;                           │  │
│  │    initialize(): Promise<void>;                         │  │
│  │    teardown(): Promise<void>;                           │  │
│  │    healthCheck(): HealthStatus;                         │  │
│  │  }                                                      │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  Module Registry:                                            │
│  - Dynamic import() for code splitting                       │
│  - Version compatibility checking                            │
│  - Feature flag gating per module                            │
│  - Lazy initialization on first navigation                   │
│  - Isolated error boundaries per module                      │
└──────────────────────────────────────────────────────────────┘
```

---

## Navigation Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                  NAVIGATION STRUCTURE                         │
│              (React Navigation v6 + Deep Linking)            │
│                                                              │
│  Root Navigator (Stack)                                      │
│  ├── Auth Flow (Stack)                                       │
│  │   ├── Login                                               │
│  │   ├── Biometric Prompt                                    │
│  │   ├── MFA Verification                                    │
│  │   └── Onboarding                                          │
│  │                                                           │
│  └── Main App (Bottom Tab)                                   │
│      ├── Home Tab (Stack)                                    │
│      │   ├── Health Dashboard                                │
│      │   ├── Metric Detail                                   │
│      │   └── Health Trends                                   │
│      │                                                       │
│      ├── AI Assistant Tab (Stack)                            │
│      │   ├── Symptom Triage                                  │
│      │   ├── Triage Results                                  │
│      │   ├── Wellness Coach                                  │
│      │   └── Chat History                                    │
│      │                                                       │
│      ├── Medications Tab (Stack)                             │
│      │   ├── Medication List                                 │
│      │   ├── Interaction Checker                             │
│      │   └── Medication Detail                               │
│      │                                                       │
│      ├── Labs Tab (Stack)                                    │
│      │   ├── Lab Reports List                                │
│      │   ├── Report Analysis                                 │
│      │   └── Document Upload                                 │
│      │                                                       │
│      └── Profile Tab (Stack)                                 │
│          ├── Settings                                        │
│          ├── Privacy                                         │
│          └── Emergency Contacts                              │
│                                                              │
│  Modal Overlays:                                             │
│  ├── Emergency Workflow (Full-screen modal)                  │
│  ├── Medication Alert (Bottom sheet)                         │
│  └── Sync Status (Toast / Banner)                            │
│                                                              │
│  Deep Link Schema:                                           │
│  healthcopilot://triage/{sessionId}                          │
│  healthcopilot://medication/{medicationId}                   │
│  healthcopilot://labs/{reportId}                             │
│  healthcopilot://emergency                                   │
└──────────────────────────────────────────────────────────────┘
```

---

## Architect Review Notes

### Why Clean Architecture for Mobile

**Decision**: Strict layer separation with dependency inversion, not just folder organization.

**Rationale**:
- Domain layer has **zero framework dependencies** — use cases and entities are pure TypeScript, testable without React Native runtime
- Enables swapping data sources (REST → GraphQL, SQLite → Realm) without touching business logic
- Feature modules are independently deployable in a super-app model
- Repository interfaces in domain allow test doubles without mocking frameworks

**Tradeoff acknowledged**: More boilerplate than simpler architectures (MVC, direct hook-to-API). Justified at enterprise scale where multiple teams own different features and the codebase exceeds 100K LOC.

### Why WatermelonDB over AsyncStorage/MMKV

- **Lazy loading**: WatermelonDB uses SQLite with lazy record materialization — critical for patients with 10K+ health records
- **Observable queries**: Reactive data flow matches MVVM pattern
- **Sync primitives**: Built-in sync protocol compatible with our custom sync engine
- **Performance**: Proven at 100K+ records on mid-range Android devices

### Why Zustand over Redux/MobX

- **Bundle size**: ~2KB vs Redux toolkit ~40KB — matters for mobile
- **Simplicity**: No action creators, reducers, middleware boilerplate
- **Performance**: Automatic selector-based re-renders without `memo` wrappers
- **TypeScript**: First-class inference without extra typing
- **Tradeoff**: Less structured than Redux for very large teams — mitigated by our use-case-per-feature pattern that keeps stores small and focused
