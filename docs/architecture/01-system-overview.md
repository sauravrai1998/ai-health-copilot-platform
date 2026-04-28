# System Overview — AI Health Copilot Platform

## Vision

An enterprise-grade intelligent healthcare assistant platform that combines native mobile experiences with AI-powered clinical decision support, designed for HIPAA-compliant environments serving millions of patients and providers.

---

## C4 Model — Level 1: System Context

```
┌─────────────────────────────────────────────────────────────────────┐
│                        EXTERNAL SYSTEMS                             │
│                                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐   │
│  │  EHR/EMR │  │  Lab APIs │  │ Pharmacy │  │ OpenAI / LLM     │   │
│  │ Systems  │  │ (HL7/FHIR)│  │  Systems │  │ Provider (Cloud) │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────────┬─────────┘   │
│       │              │             │                  │             │
└───────┼──────────────┼─────────────┼──────────────────┼─────────────┘
        │              │             │                  │
        ▼              ▼             ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│                   AI HEALTH COPILOT PLATFORM                        │
│                                                                     │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────────────┐    │
│  │   Patient   │  │   Provider   │  │   AI Decision Support   │    │
│  │  Mobile App │  │ Admin Portal │  │        Layer            │    │
│  │ (RN/iOS/And)│  │   (Web SPA)  │  │  (LLM + RAG + TFLite)  │    │
│  └──────┬──────┘  └──────┬───────┘  └───────────┬─────────────┘    │
│         │                │                      │                   │
│         └────────────────┼──────────────────────┘                   │
│                          ▼                                          │
│         ┌────────────────────────────────────┐                      │
│         │        API Gateway (Kong)          │                      │
│         │   Rate Limiting · Auth · Routing   │                      │
│         └────────────────┬───────────────────┘                      │
│                          │                                          │
│    ┌─────────┬───────────┼───────────┬────────────┬──────────┐     │
│    ▼         ▼           ▼           ▼            ▼          ▼     │
│ ┌──────┐ ┌──────┐  ┌─────────┐ ┌─────────┐ ┌────────┐ ┌───────┐  │
│ │ Auth │ │ User │  │ Health  │ │   AI    │ │ Notif  │ │ Anal- │  │
│ │ Svc  │ │ Svc  │  │ Records │ │ Orch.   │ │  Svc   │ │ ytics │  │
│ │      │ │      │  │   Svc   │ │   Svc   │ │        │ │  Svc  │  │
│ └──┬───┘ └──┬───┘  └───┬─────┘ └───┬─────┘ └───┬────┘ └──┬────┘  │
│    │        │          │           │            │         │        │
│    └────────┴──────────┴─────┬─────┴────────────┴─────────┘        │
│                              ▼                                      │
│         ┌────────────────────────────────────┐                      │
│         │         Event Bus (Kafka)          │                      │
│         │    Async Processing · CQRS · Saga  │                      │
│         └────────────────────────────────────┘                      │
│                              │                                      │
│    ┌─────────────────────────┼──────────────────────────┐          │
│    ▼              ▼          ▼           ▼               ▼          │
│ ┌──────┐   ┌──────────┐ ┌───────┐ ┌──────────┐  ┌────────────┐   │
│ │Postgr│   │  Redis    │ │ Chroma│ │    S3    │  │ TimescaleDB│   │
│ │  SQL  │   │  Cache    │ │VecDB  │ │  (Docs) │  │  (Metrics) │   │
│ └──────┘   └──────────┘ └───────┘ └──────────┘  └────────────┘   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## C4 Model — Level 2: Container Diagram

### Patient Mobile App Containers

```
┌─────────────────────────────────────────────────────────────┐
│                    PATIENT MOBILE APP                        │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              Presentation Layer (MVVM)              │    │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐  │    │
│  │  │ Symptom  │ │Medication│ │  Health  │ │Wellness│  │    │
│  │  │ Triage   │ │  Intel   │ │Dashboard │ │ Coach  │  │    │
│  │  └──────────┘ └──────────┘ └──────────┘ └───────┘  │    │
│  │  ┌──────────┐ ┌──────────┐                          │    │
│  │  │Lab Report│ │Emergency │                          │    │
│  │  │   Intel  │ │ Workflow │                          │    │
│  │  └──────────┘ └──────────┘                          │    │
│  └──────────────────────┬──────────────────────────────┘    │
│                         │ ViewModels                        │
│  ┌──────────────────────┴──────────────────────────────┐    │
│  │                  Domain Layer                        │    │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────────┐   │    │
│  │  │  Entities  │ │ Use Cases  │ │  Repo Contracts│   │    │
│  │  └────────────┘ └────────────┘ └────────────────┘   │    │
│  └──────────────────────┬──────────────────────────────┘    │
│                         │ Dependency Inversion              │
│  ┌──────────────────────┴──────────────────────────────┐    │
│  │                   Data Layer                         │    │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐  │    │
│  │  │  Remote  │ │  Local   │ │  Sync    │ │ Cache │  │    │
│  │  │DataSource│ │DataSource│ │  Engine  │ │Manager│  │    │
│  │  └──────────┘ └──────────┘ └──────────┘ └───────┘  │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              Core Infrastructure                     │    │
│  │  DI · Network · Security · Storage · Feature Flags   │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │           On-Device AI (TensorFlow Lite)             │    │
│  │  Symptom Pre-classifier · Vitals Anomaly Detector    │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

---

## Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Mobile | React Native + TypeScript | Cross-platform, enterprise adoption, rich ecosystem |
| State Management | Zustand + React Query | Lightweight, server-state optimized |
| Local DB | WatermelonDB (SQLite) | Offline-first, lazy loading, 10K+ record performance |
| On-Device AI | TensorFlow Lite | Privacy-preserving inference, low latency |
| Backend | FastAPI (Python) | Async-native, automatic OpenAPI, AI ecosystem alignment |
| Database | PostgreSQL 16 | ACID, JSONB, row-level security, mature |
| Time-Series | TimescaleDB | Health metrics, continuous aggregates |
| Cache | Redis 7 | Session, rate limiting, pub/sub |
| Message Bus | Apache Kafka | Event sourcing, exactly-once semantics |
| Vector DB | ChromaDB / Pgvector | RAG retrieval, embedding search |
| LLM | OpenAI GPT-4 + Llama 3 (fallback) | Primary + on-prem fallback for compliance |
| RAG Framework | LangChain | Orchestration, chain composition, tool use |
| Object Storage | S3-compatible (MinIO) | Lab docs, medical images |
| API Gateway | Kong | Rate limiting, auth, routing, observability |
| Observability | OpenTelemetry + Grafana Stack | Vendor-neutral, full-stack visibility |
| CI/CD | GitHub Actions | Native container support, matrix builds |
| IaC | Terraform + Helm | Cloud-agnostic, K8s-native |
| Container | Docker + Kubernetes | Production orchestration |

---

## Data Flow — AI Symptom Triage (Primary Use Case)

```
User                    Mobile App                    Backend                    AI Layer
 │                         │                            │                          │
 │  1. Describe symptoms   │                            │                          │
 │────────────────────────▶│                            │                          │
 │                         │                            │                          │
 │                         │  2. On-device pre-classify  │                          │
 │                         │     (TFLite symptom model)  │                          │
 │                         │     → urgency_score, tags   │                          │
 │                         │                            │                          │
 │                         │  3. IF urgency > threshold  │                          │
 │                         │     → trigger emergency flow│                          │
 │                         │                            │                          │
 │                         │  4. POST /ai/triage         │                          │
 │                         │──────────────────────────▶ │                          │
 │                         │                            │                          │
 │                         │                            │  5. Route to triage agent │
 │                         │                            │────────────────────────▶ │
 │                         │                            │                          │
 │                         │                            │  6. RAG: retrieve medical │
 │                         │                            │     knowledge from vector │
 │                         │                            │     DB (symptoms, DDx,    │
 │                         │                            │     guidelines)           │
 │                         │                            │                          │
 │                         │                            │  7. Construct prompt with │
 │                         │                            │     context + patient     │
 │                         │                            │     history + guardrails  │
 │                         │                            │                          │
 │                         │                            │  8. LLM inference         │
 │                         │                            │     (GPT-4 / Llama)       │
 │                         │                            │                          │
 │                         │                            │  9. Safety guardrails:    │
 │                         │                            │     - Hallucination check │
 │                         │                            │     - Confidence scoring  │
 │                         │                            │     - Medical disclaimer  │
 │                         │                            │     - Scope validation    │
 │                         │                            │                          │
 │                         │                            │  10. Return structured    │
 │                         │                            │◀────────────────────────  │
 │                         │                            │      response            │
 │                         │  11. Triage result +       │                          │
 │                         │◀──────────────────────────│      recommendations     │
 │                         │                            │                          │
 │                         │  12. Cache locally for      │                          │
 │                         │      offline access         │                          │
 │                         │                            │                          │
 │  13. Display triage     │                            │                          │
 │◀────────────────────────│                            │                          │
 │      assessment with    │                            │                          │
 │      confidence score   │                            │                          │
 │      + next steps       │                            │                          │
 │                         │                            │                          │
 │                         │  14. Publish event:         │                          │
 │                         │      triage.completed       │                          │
 │                         │──────────────────────────▶ │                          │
 │                         │                    (Kafka) │                          │
```

---

## Event-Driven Architecture Flows

```
┌──────────────────────────────────────────────────────────────────┐
│                        EVENT BUS (KAFKA)                         │
│                                                                  │
│  Topics:                                                         │
│  ┌────────────────────┐  ┌────────────────────────────────────┐  │
│  │ health.vitals.*    │  │ ai.triage.completed               │  │
│  │ health.labs.*      │  │ ai.medication.interaction.detected │  │
│  │ user.profile.*     │  │ alerts.risk.elevated              │  │
│  │ auth.session.*     │  │ notifications.push.*              │  │
│  │ audit.access.*     │  │ analytics.events.*                │  │
│  └────────────────────┘  └────────────────────────────────────┘  │
│                                                                  │
│  Event Flow Examples:                                            │
│                                                                  │
│  vitals.recorded ──▶ analytics-svc (aggregate)                   │
│                  ──▶ ai-orch-svc (anomaly detect)                │
│                  ──▶ health-records-svc (persist)                │
│                                                                  │
│  ai.triage.completed ──▶ notification-svc (alert provider)       │
│                       ──▶ analytics-svc (track outcome)          │
│                       ──▶ health-records-svc (store assessment)  │
│                                                                  │
│  ai.medication.interaction ──▶ notification-svc (urgent alert)   │
│                              ──▶ audit-svc (log safety event)    │
└──────────────────────────────────────────────────────────────────┘
```

---

## Deployment Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     KUBERNETES CLUSTER                           │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                    Ingress (NGINX)                        │   │
│  │              TLS Termination · WAF · Rate Limit           │   │
│  └──────────────────────────┬───────────────────────────────┘   │
│                             │                                   │
│  ┌──────────────────────────┴───────────────────────────────┐   │
│  │                  API Gateway (Kong)                       │   │
│  │         Auth Middleware · Request Routing · Metrics       │   │
│  └──────────────────────────┬───────────────────────────────┘   │
│                             │                                   │
│  ┌─────────┬────────────────┼────────────────┬──────────┐      │
│  │         │                │                │          │      │
│  ▼         ▼                ▼                ▼          ▼      │
│ ┌───┐   ┌───┐           ┌───┐            ┌───┐     ┌───┐     │
│ │A:3│   │U:2│           │H:3│            │AI:4│    │N:2│     │
│ │rep│   │rep│           │rep│            │rep │    │rep│     │
│ └───┘   └───┘           └───┘            └───┘     └───┘     │
│ Auth     User         Health Rec       AI Orch     Notif      │
│                                                               │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                   Service Mesh (Istio)                    │ │
│  │        mTLS · Circuit Breaker · Retry · Tracing          │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                  Stateful Services                        │ │
│  │  PostgreSQL(HA) · Redis Cluster · Kafka · ChromaDB       │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                 Observability Stack                       │ │
│  │  OpenTelemetry Collector → Tempo · Loki · Prometheus     │ │
│  │  Grafana Dashboards · PagerDuty Alerts                   │ │
│  └──────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Architect Review Notes

### Why This Architecture

1. **Microservices over monolith**: Healthcare domains have clear bounded contexts (auth, records, AI, notifications). Independent scaling of AI inference (GPU-heavy) vs CRUD services is critical for cost optimization.

2. **Event-driven over request-response**: Health events (vitals recorded, triage completed) naturally fan out to multiple consumers. Kafka provides durability, replay capability, and decoupling essential for audit trails.

3. **Hybrid AI strategy**: On-device TFLite for latency-sensitive triage pre-classification (< 50ms) + cloud LLM for complex reasoning. This balances privacy (PII stays on device for initial screening) with capability.

4. **React Native over Flutter**: Chosen for TypeScript ecosystem alignment (shared types with backend), larger talent pool in enterprise healthcare, and mature native module ecosystem for biometrics/security.

5. **PostgreSQL as primary store**: Row-level security for multi-tenant HIPAA compliance, JSONB for flexible health data schemas, and pgvector extension eliminates need for separate vector DB in simpler deployments.

### Key Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| LLM hallucination in medical context | Patient safety | Multi-layer guardrails, confidence scoring, human-in-the-loop for low confidence |
| Offline data conflicts | Data integrity | CRDT-based merge for vitals, last-write-wins for profile, manual resolution for clinical notes |
| HIPAA breach | Legal/financial | End-to-end encryption, audit logging, BAA with cloud providers, annual pen testing |
| Kafka consumer lag | Delayed notifications | Consumer group monitoring, dead letter queues, priority topics for urgent alerts |
| Mobile app size | User adoption | Dynamic feature delivery, code splitting, on-demand TFLite model download |
