# Low-Level Design — AI Health Copilot Platform

## 1. Domain Model

```
┌─────────────────────────────────────────────────────────────────┐
│                      CORE DOMAIN ENTITIES                       │
│                                                                 │
│  Patient ──────────┬──── HealthRecord ──── Vital                │
│    │                │         │                                  │
│    │                │         ├──── LabResult                    │
│    │                │         │                                  │
│    │                │         └──── Medication ──── Interaction  │
│    │                │                                            │
│    ├──── Appointment│──── Provider                               │
│    │                │                                            │
│    ├──── TriageSession ──── TriageAssessment                    │
│    │                          │                                  │
│    │                          ├──── ConfidenceScore              │
│    │                          └──── Recommendation               │
│    │                                                             │
│    ├──── WellnessGoal ──── WellnessCheckIn                     │
│    │                                                             │
│    └──── EmergencyContact                                       │
│                                                                 │
│  Provider ──── CareTeam ──── Alert ──── Escalation             │
│                                                                 │
│  AuditLog ──── AccessRecord                                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Service Decomposition — Bounded Contexts

### Auth Service (Port 8001)

| Responsibility | Pattern |
|---|---|
| User registration/login | OAuth 2.0 + PKCE |
| Token management | JWT (access 15m, refresh 7d) |
| MFA enrollment | TOTP / SMS fallback |
| Session management | Redis-backed sliding window |
| Password policy | bcrypt, zxcvbn scoring |

**Key Endpoints:**
```
POST   /auth/register
POST   /auth/login
POST   /auth/refresh
POST   /auth/mfa/enroll
POST   /auth/mfa/verify
DELETE /auth/logout
GET    /auth/sessions
```

---

### User Profile Service (Port 8002)

| Responsibility | Pattern |
|---|---|
| Patient/Provider profiles | CQRS read/write models |
| Demographics | Versioned updates |
| Preferences | JSON schema validated |
| Care team assignment | Many-to-many relation |

**Key Endpoints:**
```
GET    /users/{id}/profile
PUT    /users/{id}/profile
GET    /users/{id}/care-team
POST   /users/{id}/preferences
GET    /users/{id}/emergency-contacts
```

---

### Health Records Service (Port 8003)

| Responsibility | Pattern |
|---|---|
| Vitals CRUD | TimescaleDB hypertable |
| Lab results | Document storage + metadata |
| Medications | Active/historical tracking |
| Medical history | Append-only event log |
| FHIR interop | R4 resource mapping |

**Key Endpoints:**
```
POST   /health/{patient_id}/vitals
GET    /health/{patient_id}/vitals?range=30d
POST   /health/{patient_id}/labs
GET    /health/{patient_id}/labs/{id}
GET    /health/{patient_id}/medications
POST   /health/{patient_id}/medications
GET    /health/{patient_id}/timeline
```

---

### AI Orchestration Service (Port 8004)

| Responsibility | Pattern |
|---|---|
| Symptom triage | Agent workflow |
| Medication intelligence | RAG + rules engine |
| Wellness coaching | Conversational chain |
| Lab interpretation | Document QA chain |
| Safety guardrails | Pre/post-processing pipeline |

**Key Endpoints:**
```
POST   /ai/triage/session
POST   /ai/triage/session/{id}/message
GET    /ai/triage/session/{id}/assessment
POST   /ai/medication/check-interactions
POST   /ai/wellness/coaching-message
POST   /ai/labs/interpret
GET    /ai/confidence/{request_id}
```

---

### Notification Service (Port 8005)

| Responsibility | Pattern |
|---|---|
| Push notifications | FCM/APNS adapter |
| In-app notifications | WebSocket + polling |
| Email alerts | Template engine + SMTP |
| SMS alerts | Twilio adapter |
| Notification preferences | User-level channel config |

---

### Analytics Service (Port 8006)

| Responsibility | Pattern |
|---|---|
| Event ingestion | Kafka consumer |
| Metric aggregation | TimescaleDB continuous agg |
| Risk scoring | Batch + real-time hybrid |
| Provider dashboards | Materialized views |
| Compliance reporting | Scheduled jobs |

---

## 3. AI Pipeline — Detailed Component Design

```
┌───────────────────────────────────────────────────────────────────┐
│                    AI ORCHESTRATION SERVICE                        │
│                                                                   │
│  ┌─────────────┐    ┌──────────────┐    ┌───────────────────┐    │
│  │   Request    │    │    Prompt     │    │    LLM Router     │    │
│  │  Validator   │───▶│   Composer    │───▶│                   │    │
│  │             │    │              │    │  GPT-4 (primary)  │    │
│  │ • Schema    │    │ • System     │    │  Llama (fallback) │    │
│  │ • Rate limit│    │ • Context    │    │  TFLite (on-dev)  │    │
│  │ • Auth check│    │ • History    │    │                   │    │
│  │ • PII scan  │    │ • RAG inject │    │ Selection logic:  │    │
│  └─────────────┘    │ • Guardrails │    │ • Latency budget  │    │
│                     └──────────────┘    │ • Privacy level   │    │
│                                         │ • Complexity      │    │
│                                         └────────┬──────────┘    │
│                                                  │               │
│                     ┌──────────────┐    ┌────────▼──────────┐    │
│                     │   RAG Engine │    │  Response         │    │
│                     │              │    │  Processor        │    │
│                     │ • Embedding  │    │                   │    │
│                     │ • Retrieval  │    │ • Hallucination   │    │
│                     │ • Reranking  │    │   detector        │    │
│                     │ • Citation   │    │ • Confidence      │    │
│                     │   tracking   │    │   scorer          │    │
│                     └──────────────┘    │ • Medical         │    │
│                                         │   disclaimer      │    │
│                                         │ • Structured      │    │
│                                         │   output parser   │    │
│                                         └───────────────────┘    │
└───────────────────────────────────────────────────────────────────┘
```

### Prompt Engineering Architecture

```python
# Prompt template hierarchy
SYSTEM_PROMPTS = {
    "triage": {
        "role": "Medical triage assistant",
        "constraints": [
            "Never diagnose — only suggest possible conditions",
            "Always recommend professional consultation",
            "Flag emergency symptoms immediately",
            "Cite medical guidelines when possible"
        ],
        "output_schema": "TriageAssessment JSON"
    },
    "medication": {
        "role": "Medication safety advisor",
        "constraints": [
            "Cross-reference FDA interaction databases",
            "Flag contraindications by severity",
            "Never recommend dosage changes"
        ]
    },
    "wellness": {
        "role": "Wellness coach",
        "constraints": [
            "Evidence-based recommendations only",
            "Respect patient goals and limitations",
            "Escalate concerning patterns to care team"
        ]
    }
}
```

### Confidence Scoring Model

```
Score Range  │ Action              │ UI Treatment
─────────────┼─────────────────────┼──────────────────────────
0.9 — 1.0    │ Display directly    │ Green confidence badge
0.7 — 0.89   │ Display + caveat    │ Yellow badge + disclaimer
0.5 — 0.69   │ Flag for review     │ Orange + "verify with MD"
< 0.5        │ Reject / escalate   │ Red + auto-escalate to provider
```

---

## 4. Offline-First Sync Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                   SYNC ENGINE DESIGN                          │
│                                                              │
│  ┌────────────┐     ┌─────────────┐     ┌───────────────┐   │
│  │   Local    │     │    Sync     │     │    Remote     │   │
│  │   Store    │◄───▶│   Manager   │◄───▶│    Server     │   │
│  │(WatermelonDB)│   │             │     │  (FastAPI)    │   │
│  └────────────┘     │ • Queue     │     └───────────────┘   │
│                     │ • Conflict  │                          │
│       ┌─────┐       │   resolver  │       ┌──────────┐      │
│       │Pending│      │ • Retry    │       │ Change   │      │
│       │Writes │      │ • Backoff  │       │ Feed API │      │
│       │Queue  │      │ • Batching │       │ (SSE)    │      │
│       └─────┘       └─────────────┘       └──────────┘      │
│                                                              │
│  Conflict Resolution Strategy:                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ Entity Type    │ Strategy           │ Reasoning        │  │
│  │────────────────┼────────────────────┼──────────────────│  │
│  │ Vitals         │ CRDT (LWW-Element)│ Idempotent writes│  │
│  │ Profile        │ Last-Write-Wins   │ Single owner     │  │
│  │ Clinical Notes │ Manual Merge      │ Safety-critical  │  │
│  │ Medications    │ Server-Wins       │ Provider authority│  │
│  │ Chat History   │ Append-Only       │ No conflicts     │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## 5. Security Architecture — Defense in Depth

```
Layer 1: Network
├── TLS 1.3 everywhere (mTLS between services)
├── WAF rules (OWASP Top 10)
├── DDoS protection (Cloudflare / AWS Shield)
└── Network policies (K8s NetworkPolicy, zero-trust)

Layer 2: API Gateway
├── JWT validation (RS256, key rotation every 90d)
├── Rate limiting (100 req/min patient, 500 req/min provider)
├── Request size limits (10MB max)
└── CORS strict origin policy

Layer 3: Application
├── Input validation (Pydantic models, strict schemas)
├── SQL injection prevention (parameterized queries only)
├── XSS protection (Content-Security-Policy headers)
├── RBAC enforcement (patient, provider, admin, superadmin)
└── PII detection and masking in logs

Layer 4: Data
├── Encryption at rest (AES-256-GCM, AWS KMS)
├── Encryption in transit (TLS 1.3)
├── Row-level security (PostgreSQL RLS)
├── Field-level encryption (SSN, DOB — application-layer)
└── Key rotation (quarterly, automated)

Layer 5: Audit
├── Every data access logged (who, what, when, from where)
├── Immutable audit log (append-only, separate DB)
├── HIPAA access reports (automated monthly)
└── Anomaly detection on access patterns
```

---

## 6. Observability Stack Design

```
┌──────────────────────────────────────────────────────────────────┐
│                    OBSERVABILITY ARCHITECTURE                     │
│                                                                  │
│  Mobile App                Backend Services                      │
│  ┌──────────┐             ┌──────────────┐                      │
│  │Crashlytics│             │ OTel SDK     │                      │
│  │Perf Mon   │             │ (auto-instr) │                      │
│  │Custom Evt │             └──────┬───────┘                      │
│  └─────┬────┘                     │                              │
│        │                          ▼                              │
│        │              ┌────────────────────┐                    │
│        └─────────────▶│  OTel Collector    │                    │
│                       │  (central gateway) │                    │
│                       └─────┬────┬────┬────┘                    │
│                             │    │    │                          │
│                    ┌────────┘    │    └────────┐                │
│                    ▼             ▼             ▼                │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│              │  Tempo   │ │Prometheus│ │   Loki   │            │
│              │ (traces) │ │(metrics) │ │  (logs)  │            │
│              └────┬─────┘ └────┬─────┘ └────┬─────┘            │
│                   │            │             │                  │
│                   └────────────┼─────────────┘                  │
│                                ▼                                │
│                       ┌──────────────┐                          │
│                       │   Grafana    │                          │
│                       │  Dashboards  │                          │
│                       └──────┬───────┘                          │
│                              │                                  │
│                    ┌─────────┴─────────┐                       │
│                    ▼                   ▼                        │
│              ┌──────────┐       ┌──────────┐                   │
│              │PagerDuty │       │  Slack   │                   │
│              │ (P1/P2)  │       │ (P3/P4)  │                   │
│              └──────────┘       └──────────┘                   │
└──────────────────────────────────────────────────────────────────┘

Key SLIs / SLOs:
┌───────────────────────────────┬───────────┬────────────────────┐
│ SLI                           │ SLO       │ Alert Threshold    │
│───────────────────────────────┼───────────┼────────────────────│
│ API latency (p99)             │ < 500ms   │ > 800ms for 5min   │
│ AI triage latency (p95)       │ < 3s      │ > 5s for 2min      │
│ Error rate                    │ < 0.1%    │ > 0.5% for 5min    │
│ Availability                  │ 99.95%    │ < 99.9% rolling 1h │
│ Mobile crash-free sessions    │ 99.8%     │ < 99.5% per build  │
│ Sync success rate             │ 99.9%     │ < 99.5% for 10min  │
└───────────────────────────────┴───────────┴────────────────────┘
```

---

## Architect Review Notes — Low-Level Design

### Design Decisions

1. **CQRS for Health Records**: Read-heavy workload (dashboards poll frequently) vs write-heavy vitals ingestion. Separate read models (materialized views) from write models (event-sourced) allows independent scaling.

2. **Agent Workflow over Simple Chain**: Medical triage requires multi-step reasoning — gather symptoms, check history, cross-reference guidelines, assess urgency. An agent can dynamically decide which tools to invoke rather than following a rigid chain.

3. **CRDT for Vitals Sync**: Vitals are timestamped, idempotent measurements. A Last-Writer-Wins Element Set naturally resolves conflicts without data loss — if two readings exist for the same timestamp, the latest sync wins.

4. **Field-Level Encryption**: HIPAA requires minimum necessary access. Even if the database is compromised, PII fields (SSN, DOB) remain encrypted with application-level keys stored in a separate KMS.

### Scaling Considerations

| Component | Current | 10M Users | Strategy |
|---|---|---|---|
| Auth Service | 2 pods | 20 pods + Redis cluster | Horizontal, stateless |
| Health Records | 3 pods + PG | Sharded PG (by patient_id hash) | Consistent hashing |
| AI Orchestration | 4 pods | GPU autoscaler + queue | Async with priority queues |
| Kafka | 3 brokers | 12 brokers, partitioned topics | Partition by patient_id |
| Vector DB | Single ChromaDB | Pgvector on sharded PG | Collocate with records |
