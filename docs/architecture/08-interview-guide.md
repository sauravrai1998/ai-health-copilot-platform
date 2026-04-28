# Interview Guide — AI Health Copilot Platform

## How to Present This Project in a Senior Mobile Architect Interview

### Opening Statement (2 minutes)

> "I designed and built an enterprise-grade AI Health Copilot — a platform that combines
> cross-platform mobile development with AI-powered clinical decision support. The system
> serves patients with AI symptom triage, medication intelligence, and wellness coaching,
> while giving providers risk dashboards and care recommendations.
>
> What makes this architecturally interesting is the three-way tension between
> **privacy** (healthcare data can't leave the device unnecessarily),
> **capability** (LLMs need cloud compute for complex reasoning), and
> **availability** (patients need health data even when offline).
>
> I'll walk you through how I solved each of these at the architecture level."

---

## Key Talking Points by Interview Topic

### 1. Mobile Architecture (10-15 min discussion)

**Lead with**: "I used Clean Architecture with MVVM because healthcare has complex domain logic
that must be testable independently of the UI framework."

**Points to make**:
- **Feature modularization**: Each feature (triage, medications, dashboard) is a vertical slice
  with its own domain/data/presentation layers. This enables parallel team development — the
  triage team never blocks the medication team.
- **Why MVVM over MVI**: MVVM with `useReducer` gives us predictable state transitions (like MVI)
  without the boilerplate. Medical UIs need clear state machines — `idle → chatting → assessing → complete`.
- **Dependency Inversion**: Domain layer defines interfaces (`ITriageRepository`), data layer implements
  them. This means we can swap from WatermelonDB to Realm without touching any business logic or UI code.
- **Performance**: Memoized FlatList rendering, lazy image loading, Hermes AOT compilation for
  ~300ms cold start. Emergency workflow screen is pre-loaded in background for instant access.

**Anticipate questions**:
- *"Why React Native over Flutter?"* → TypeScript ecosystem alignment with backend, larger
  enterprise healthcare talent pool, mature native modules for biometrics/security.
- *"How do you handle navigation?"* → React Navigation with typed route params. Deep linking
  for push notification → specific triage session.
- *"Bundle size?"* → 15MB target. TFLite models downloaded on-demand. Dynamic feature modules
  for specialist features.

---

### 2. AI/LLM Integration (10-15 min discussion)

**Lead with**: "The most interesting architectural decision was the hybrid inference strategy —
TFLite on-device for triage pre-screening, cloud LLM for complex reasoning, with a
self-hosted Llama fallback for compliance-sensitive deployments."

**Points to make**:
- **Three-tier inference**: On-device TFLite (< 50ms, zero cost, PII stays local) → OpenAI GPT-4
  (1-3s, $0.03/query, highest accuracy) → Llama 3 self-hosted (500ms, $0.005, HIPAA-safe).
- **Why agent over chain**: Medical triage is non-linear. The agent dynamically decides whether
  to ask follow-up questions, retrieve medical knowledge, check drug interactions, or escalate.
  A chain would force a rigid sequence.
- **RAG pipeline**: Medical knowledge from Mayo Clinic, CDC, NIH embedded in pgvector. Cross-encoder
  reranking improves retrieval precision by ~15% for medical queries.
- **Safety guardrails**: Five-layer pipeline — emergency keywords → scope validation →
  hallucination detection → diagnostic language filtering → confidence calibration.
  The medication agent additionally has a deterministic rules engine as a safety net
  that catches the top 100 dangerous interactions even if the LLM misses them.

**Anticipate questions**:
- *"How do you handle hallucination?"* → Multi-signal confidence scoring (RAG quality + response
  coherence + citation coverage + hedging ratio). Below 0.5 confidence → auto-escalate to provider.
- *"Cost at scale?"* → On-device handles ~60% of queries at zero cost. GPT-4 only for complex
  cases. At 10M users with ~2 triage sessions/month, estimated $150K/month for LLM costs.
- *"How do you evaluate AI quality?"* → Gold-standard test dataset with known-correct triage
  assessments. Automated eval pipeline with gates: safety compliance ≥ 99%, hallucination ≤ 2%.

---

### 3. Offline-First Architecture (5-10 min discussion)

**Lead with**: "Healthcare apps must work in hospitals with dead zones and rural clinics with
spotty connectivity. Our sync engine uses entity-specific conflict resolution."

**Points to make**:
- **WatermelonDB**: SQLite-backed with lazy-loaded observable collections. Handles 100K+ vitals
  records without UI jank.
- **Delta sync**: Server tracks `server_version` per patient. Mobile sends last known version,
  receives only changes since then. Bandwidth-efficient for cellular connections.
- **Conflict resolution strategy**: Not one-size-fits-all.
  - Vitals → CRDT (LWW-Element-Set). Idempotent measurements, timestamp resolves conflicts.
  - Medications → Server-wins. Provider authority overrides patient-side changes.
  - Clinical notes → Manual merge. Safety-critical text can't be auto-merged.
- **Optimistic UI**: User sees their action immediately. Sync happens in background.
  Pending write count shown as badge ("2 pending changes").

---

### 4. Backend & System Design (10 min discussion)

**Lead with**: "Six microservices with event-driven integration via Kafka. Each service owns
its database — database-per-service pattern."

**Points to make**:
- **Service boundaries follow bounded contexts**: Auth, User, HealthRecords, AI Orchestration,
  Notifications, Analytics. Each has independent deployment, scaling, and data ownership.
- **Event-driven fan-out**: A single `vitals.recorded` event triggers analytics aggregation,
  AI anomaly detection, and health record persistence — zero coupling between consumers.
- **CQRS for health records**: Read model (materialized views for dashboard) separate from
  write model (event-sourced vitals). Read-heavy dashboards don't compete with write-heavy
  vitals ingestion.
- **Scaling to 10M users**: AI service autoscales on GPU with queue-based load leveling.
  PostgreSQL sharded by patient_id hash. Kafka partitioned by patient_id for ordering.

---

### 5. Security & HIPAA Compliance (5-10 min discussion)

**Lead with**: "Five-layer defense in depth — if any single layer is compromised, PHI
remains protected."

**Points to make**:
- **Row-Level Security**: PostgreSQL RLS ensures even a SQL injection can't access another
  patient's data. This is the second line of defense after application-level RBAC.
- **Field-level encryption**: SSN, DOB, address encrypted with AES-256-GCM at the application
  layer. Keys in AWS KMS with separate IAM policies. Even DBAs can't read PII.
- **JWT strategy**: RS256 (public key distributed to all services), 15-minute access tokens,
  7-day refresh tokens with rotation. JTI enables revocation via Redis blacklist.
- **Audit trail**: Immutable, append-only log. Every PHI access recorded with who, what,
  when, from where. Automated HIPAA access reports monthly.

---

### 6. Observability & Reliability (5 min discussion)

**Points to make**:
- **Three pillars**: Logs (Loki, structured JSON), Traces (Tempo, OpenTelemetry auto-instrumentation),
  Metrics (Prometheus, custom business metrics like triage confidence distribution).
- **SLOs**: API p99 < 500ms, AI triage p95 < 3s, error rate < 0.1%, availability 99.95%.
- **Circuit breaker**: Per LLM provider. After 5 consecutive failures, circuit opens for 30s.
  Prevents cascade when OpenAI has an outage — falls back to Llama seamlessly.
- **Mobile-specific**: Crashlytics for crash monitoring, custom performance traces for cold
  start and screen transitions, offline sync success rate tracking.

---

## Common Interview Questions & Answers

### Q: "What would you do differently if you started over?"

> "Three things:
> 1. **gRPC instead of REST** between backend services. The protobuf schema would serve as
>    the contract test — no need for separate Pact tests.
> 2. **Event sourcing from day one** for health records instead of adding CQRS later.
>    The append-only nature of medical data is a natural fit.
> 3. **Kotlin Multiplatform** for shared domain logic between mobile and a future web patient
>    portal, with platform-specific UI layers."

### Q: "How would you scale this to 10M users?"

> "The bottleneck shifts at each scale milestone:
> - **100K**: Single Postgres handles it. Optimize queries, add connection pooling (PgBouncer).
> - **1M**: Shard Postgres by patient_id. Redis cluster for session cache. Kafka from 3→6 brokers.
> - **10M**: AI service is the bottleneck — GPU autoscaling with request queuing. Edge caching
>   for health dashboards. CDN for static assets. Consider moving to managed Kafka (MSK/Confluent).
> - **Cost optimization**: On-device inference eliminates ~60% of cloud LLM calls.
>   TimescaleDB continuous aggregates reduce dashboard query load by 90%."

### Q: "Walk me through a failure scenario."

> "Scenario: OpenAI API goes down for 30 minutes during peak hours.
>
> 1. Circuit breaker opens after 5 failed calls (~15 seconds).
> 2. LLM router automatically routes to self-hosted Llama 3 (pre-warmed, always running).
> 3. Confidence scores may drop slightly (Llama accuracy ~90% vs GPT-4 ~95%), so
>    more triages get flagged for provider review.
> 4. PagerDuty alert fires for P2 (not P1 — service is degraded, not down).
> 5. When OpenAI recovers, circuit breaker enters half-open state, sends 1 test call.
> 6. On success, circuit closes — traffic returns to GPT-4.
>
> Patient impact: slightly lower confidence scores for ~30 minutes. No data loss,
> no downtime, no user-visible errors."

### Q: "How do you ensure AI safety in healthcare?"

> "Defense in depth, same as security:
> 1. **Pre-LLM**: Emergency keyword detection triggers immediate escalation before any AI runs.
> 2. **Prompt engineering**: System prompts explicitly prohibit diagnosis, dosage recommendations,
>    and medication changes. Constraints are part of the prompt, not just guidelines.
> 3. **Post-LLM**: Five-layer guardrail pipeline filters diagnostic language, validates scope,
>    detects hallucinations, and calibrates confidence.
> 4. **Dual verification for medications**: LLM results cross-referenced with deterministic
>    rules engine containing FDA's top 100 dangerous interactions.
> 5. **Human-in-the-loop**: Confidence < 0.5 auto-escalates to provider. Provider dashboard
>    shows AI reasoning for review.
> 6. **Eval pipeline**: Automated testing against gold-standard dataset. Deployment gated on
>    safety compliance ≥ 99% and hallucination rate ≤ 2%."

### Q: "What's the most challenging technical decision you made?"

> "The conflict resolution strategy for offline sync. The temptation is to pick one strategy
> (like server-wins) and apply it everywhere. But in healthcare:
>
> - If a patient records blood pressure offline, we can't discard it (server-wins would).
>   CRDT with LWW preserves both readings.
> - If a provider changes a medication while the patient is offline, the patient's version
>   can't win — that's a safety issue. Server-wins is required.
> - If two providers edit clinical notes simultaneously, auto-merge could produce dangerous
>   text. Manual merge with diff view is the only safe option.
>
> The complexity is in making this invisible to the user while maintaining data safety."

---

## Portfolio Presentation Checklist

- [ ] System architecture diagram (C4 Level 1 + Level 2)
- [ ] Data flow diagram (triage use case end-to-end)
- [ ] Database schema (highlight TimescaleDB + pgvector decisions)
- [ ] Mobile clean architecture (domain/data/presentation layers)
- [ ] AI pipeline (LLM router + RAG + guardrails)
- [ ] Offline sync engine (conflict resolution strategies)
- [ ] Security layers (defense in depth diagram)
- [ ] ADRs (show decision-making process)
- [ ] Live code walkthrough of triage agent + ViewModel
- [ ] Scaling discussion (100K → 10M path)

## Time Allocation for 45-min Architecture Interview

| Topic | Time | Key Artifact |
|---|---|---|
| System overview + tech stack | 5 min | C4 diagram |
| Mobile architecture deep-dive | 10 min | Clean arch + MVVM code |
| AI/LLM architecture | 10 min | Triage agent + guardrails |
| Offline-first + sync | 5 min | Sync engine + conflict strategies |
| Backend + scaling | 5 min | Microservices + event flow |
| Security + compliance | 5 min | Defense in depth diagram |
| Failure scenarios + tradeoffs | 5 min | ADRs + scaling table |
