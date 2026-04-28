# Architecture Decision Records (ADRs)

## ADR-001: React Native over Flutter for Patient Mobile App

**Status**: Accepted  
**Date**: 2024-12-15  
**Decision Makers**: Mobile Architecture Team

### Context
We need a cross-platform mobile framework for the patient-facing app that serves iOS and Android from a single codebase while meeting enterprise healthcare requirements.

### Decision
React Native with TypeScript.

### Rationale
1. **TypeScript ecosystem alignment**: Backend (FastAPI) generates OpenAPI specs → TypeScript clients. Shared type definitions between mobile and web portal eliminate API contract drift.
2. **Enterprise talent pool**: React Native developers are 3x more available than Flutter developers in the healthcare industry (based on LinkedIn data for HIPAA-experienced mobile engineers).
3. **Native module maturity**: Critical modules (biometrics, secure storage, background sync) have battle-tested React Native libraries. Flutter equivalents exist but with less production mileage in healthcare.
4. **Hermes engine**: React Native's Hermes provides AOT compilation, reducing startup time to ~300ms — critical for emergency workflow access.

### Alternatives Considered
| Option | Pros | Cons |
|--------|------|------|
| Flutter | Single render engine, Dart null safety | Smaller talent pool, less native interop maturity |
| Native (Swift + Kotlin) | Best performance | 2x development cost, 2x maintenance burden |
| KMM + SwiftUI/Compose | Shared business logic | Immature tooling, steep learning curve |

### Consequences
- Must maintain React Native bridge for any custom native modules
- Bundle size management requires active monitoring (~15MB target)
- Hermes bytecode precompilation adds build step

---

## ADR-002: Offline-First with WatermelonDB

**Status**: Accepted  
**Date**: 2024-12-18

### Context
Patients may use the app in areas with poor connectivity (rural clinics, hospitals with dead zones). Critical health data must be accessible and recordable offline.

### Decision
WatermelonDB as the local persistence layer with custom sync engine.

### Rationale
1. **Lazy loading**: WatermelonDB uses SQLite under the hood but provides lazy-loaded, observable collections — only records displayed on screen are loaded into memory.
2. **Sync primitives**: Built-in `synchronize()` with push/pull semantics. We extend this with custom conflict resolution per entity type.
3. **Performance at scale**: Handles 100K+ records without UI jank (vitals history for multi-year patients). Tested at 500K records with <16ms frame times.
4. **Observable queries**: React integration via `withObservables` provides real-time UI updates when local data changes — essential for sync feedback.

### Alternatives Considered
| Option | Pros | Cons |
|--------|------|------|
| Realm | Sync built-in | MongoDB lock-in, complex conflict resolution |
| SQLite (raw) | Full control | No observability, manual cache invalidation |
| MMKV | Ultra-fast reads | Key-value only, no relational queries |

### Consequences
- Schema migrations must be carefully managed across app versions
- Sync engine requires custom implementation for conflict resolution
- WatermelonDB has React Native-specific APIs (not portable to web)

---

## ADR-003: Hybrid AI Inference (On-Device + Cloud)

**Status**: Accepted  
**Date**: 2024-12-20

### Context
AI features require varying levels of model capability. Simple triage pre-screening can run on-device, but complex differential diagnosis requires cloud LLMs.

### Decision
Tiered inference: TFLite on-device → OpenAI GPT-4 cloud → Llama 3 self-hosted fallback.

### Rationale
```
┌────────────────────┬──────────────┬──────────────┬───────────────┐
│ Feature            │ On-Device    │ Cloud GPT-4  │ Self-Hosted   │
│                    │ (TFLite)     │              │ (Llama 3)     │
├────────────────────┼──────────────┼──────────────┼───────────────┤
│ Urgency screening  │ ✅ Primary   │ Fallback     │               │
│ Symptom triage     │ Pre-filter   │ ✅ Primary   │ Fallback      │
│ Med interactions   │              │ ✅ Primary   │ Fallback      │
│ Lab interpretation │              │ ✅ Primary   │               │
│ Wellness coaching  │              │ ✅ Primary   │ Fallback      │
├────────────────────┼──────────────┼──────────────┼───────────────┤
│ Latency            │ <50ms        │ 1-3s         │ 500ms-2s      │
│ Privacy            │ PII on device│ PII to cloud │ PII on-prem   │
│ Cost per query     │ ~$0          │ ~$0.03-0.10  │ ~$0.005       │
│ Accuracy           │ ~85%         │ ~95%         │ ~90%          │
└────────────────────┴──────────────┴──────────────┴───────────────┘
```

1. **Privacy gradient**: On-device inference for initial screening means PII never leaves the device for ~60% of interactions. Cloud inference only triggered when clinical complexity warrants it.
2. **Cost optimization**: On-device handles high-volume, low-complexity queries (urgency scoring) at zero marginal cost. Cloud reserved for complex reasoning.
3. **Availability**: Three tiers ensure the AI features degrade gracefully — if OpenAI is down, Llama handles requests; if network is down, TFLite provides basic functionality.

### Consequences
- Must maintain two model types (TFLite + LLM prompts) for overlapping features
- On-device models require OTA update mechanism
- Confidence calibration must account for model-specific biases

---

## ADR-004: Event-Driven Architecture with Kafka

**Status**: Accepted  
**Date**: 2024-12-22

### Context
Healthcare workflows involve multi-service coordination: recording vitals triggers anomaly detection, triage completion notifies providers, medication changes trigger interaction checks.

### Decision
Apache Kafka as the event backbone with domain events as the integration pattern.

### Rationale
1. **Durability**: Kafka persists events to disk with configurable retention (30 days for health events). This enables replay for debugging, audit reconstruction, and new consumer onboarding.
2. **Exactly-once semantics**: Kafka 3.x supports exactly-once via idempotent producers + transactional consumers — critical for health data where duplicate vitals or double-notifications are harmful.
3. **Fan-out**: A single `vitals.recorded` event is consumed by analytics (aggregation), AI (anomaly detection), and health-records (persistence) independently. Adding new consumers requires zero changes to producers.
4. **Ordering guarantees**: Partitioning by `patient_id` ensures all events for a patient are processed in order within each consumer.

### Alternatives Considered
| Option | Pros | Cons |
|--------|------|------|
| RabbitMQ | Simpler ops, flexible routing | No native replay, weaker ordering |
| Redis Streams | Low latency, existing infra | Limited durability, no consumer groups at scale |
| AWS SNS/SQS | Managed, serverless | Vendor lock-in, 256KB message limit |
| NATS | Ultra-low latency | Less mature persistence (JetStream) |

### Consequences
- Kafka operational complexity (ZooKeeper/KRaft, partition management)
- Requires schema registry for event versioning (Avro or Protobuf)
- Consumer lag monitoring is critical for alert timeliness

---

## ADR-005: FastAPI for Backend Microservices

**Status**: Accepted  
**Date**: 2024-12-22

### Context
Backend services need async I/O for handling concurrent health data streams, automatic API documentation for mobile team consumption, and strong typing for healthcare data models.

### Decision
FastAPI (Python) for all microservices.

### Rationale
1. **Async-native**: Built on Starlette/uvicorn, handles thousands of concurrent connections efficiently — critical for WebSocket-based real-time vitals and notification streams.
2. **Pydantic integration**: Request/response validation with Pydantic models provides automatic type checking, serialization, and OpenAPI schema generation. Mobile team consumes auto-generated TypeScript clients.
3. **AI ecosystem**: Python is the native language for LangChain, OpenAI SDK, TensorFlow, scikit-learn. No FFI or subprocess overhead for AI orchestration.
4. **Developer velocity**: Type hints + auto-docs + hot reload = fast iteration. Healthcare domain models are complex; Pydantic catches schema violations at the API boundary.

### Consequences
- Python's GIL limits CPU-bound throughput (mitigated by multi-process deployment)
- Memory footprint higher than Go/Rust alternatives (~150MB per service pod)
- Must use async database drivers (asyncpg) throughout to avoid blocking

---

## ADR-006: PostgreSQL Row-Level Security for Multi-Tenant HIPAA Compliance

**Status**: Accepted  
**Date**: 2024-12-23

### Context
HIPAA's Minimum Necessary Rule requires that users only access the minimum PHI needed for their role. In a multi-tenant system, a provider should never accidentally query another provider's patients.

### Decision
PostgreSQL Row-Level Security (RLS) as the primary data isolation mechanism, supplemented by application-level RBAC.

### Rationale
1. **Defense in depth**: Even if application code has a bug bypassing access checks, RLS at the database layer prevents unauthorized data access. This is a second line of defense.
2. **Query transparency**: RLS policies are enforced automatically on every query — developers don't need to remember to add `WHERE patient_id = ?` filters. Eliminates an entire class of data leakage bugs.
3. **Audit-friendly**: RLS policies are declarative SQL, easily auditable by compliance teams. Changes to access patterns are version-controlled database migrations.

### Consequences
- Performance overhead on complex queries (~5-10% measured in benchmarks)
- `SET` configuration variables must be managed per-request in connection middleware
- Superuser access bypasses RLS — requires separate admin tooling with break-the-glass logging

---

## ADR-007: CRDT-Based Conflict Resolution for Offline Vitals Sync

**Status**: Accepted  
**Date**: 2024-12-28

### Context
When patients record vitals offline, conflicts can arise when the same data is modified on multiple devices or when a provider updates records server-side before the patient syncs.

### Decision
Entity-specific conflict resolution using CRDT principles for vitals, server-wins for medications, and manual merge for clinical notes.

### Rationale
1. **Vitals are naturally CRDT-compatible**: Each vital reading is a timestamped, immutable measurement. A LWW-Element-Set naturally handles conflicts — if two readings exist for the same timestamp, the one with the latest sync timestamp wins. In practice, duplicates are rare because `sync_id` provides idempotency.
2. **Medications require provider authority**: Medication changes are clinically significant. Server-wins (provider's version) ensures patient-side offline changes don't override clinical decisions.
3. **Clinical notes require human judgment**: Free-text notes with concurrent edits cannot be auto-merged safely. The app presents both versions for manual resolution.

### Consequences
- Sync engine complexity increases with entity-specific strategies
- Must clearly communicate sync status to users ("2 pending changes", "conflict requires review")
- Edge case: clock skew between devices can affect LWW ordering — mitigated by server-assigned timestamps on sync
