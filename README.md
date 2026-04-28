# AI Health Copilot Platform

**Enterprise-grade intelligent healthcare assistant platform**

[![CI Backend](https://github.com/your-org/ai-health-copilot/actions/workflows/ci-backend.yml/badge.svg)](https://github.com/your-org/ai-health-copilot/actions)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

---

## Overview

AI Health Copilot is a production-grade healthcare platform that combines cross-platform mobile experiences with AI-powered clinical decision support. Designed for HIPAA-compliant environments serving millions of patients and providers.

### Key Capabilities

| Feature | Description | AI Model |
|---------|-------------|----------|
| 🏥 **Symptom Triage** | Multi-turn conversational AI for urgency assessment | GPT-4 + TFLite (on-device) |
| 💊 **Medication Intelligence** | Drug interaction checking with dual verification | GPT-4 + Rules Engine |
| 📊 **Health Dashboard** | Real-time vitals, trends, and anomaly detection | TimescaleDB aggregates |
| 🧘 **Wellness Coach** | Personalized AI wellness recommendations | GPT-4 + RAG |
| 🔬 **Lab Interpretation** | AI-powered lab result explanation | GPT-4 + RAG |
| 🚨 **Emergency Workflow** | Instant emergency detection and escalation | TFLite (< 50ms) |

---

## Architecture

```
Patient App (React Native)  ──▶  API Gateway (Kong)  ──▶  Microservices (FastAPI)
         │                                                        │
    TFLite (on-device)                                      Kafka Event Bus
    WatermelonDB (offline)                                        │
    Sync Engine                                    ┌──────────────┼──────────────┐
                                                   ▼              ▼              ▼
                                              PostgreSQL      ChromaDB/       Redis
                                              + TimescaleDB   pgvector        Cache
```

**→ [Full Architecture Documentation](docs/architecture/01-system-overview.md)**

### System Components

| Component | Technology | Documentation |
|-----------|------------|---------------|
| Patient Mobile App | React Native + TypeScript | [Folder Structure](docs/architecture/05-folder-structure.md) |
| Backend Services | FastAPI + PostgreSQL | [Low-Level Design](docs/architecture/02-low-level-design.md) |
| AI Layer | LangChain + OpenAI + TFLite | [AI Pipeline](backend/ai-orchestration-service/) |
| Event Bus | Apache Kafka | [Event Flows](docs/architecture/01-system-overview.md#event-driven-architecture-flows) |
| Infrastructure | Docker + K8s + Terraform | [DevOps](docs/architecture/07-testing-devops.md) |

---

## Project Structure

```
ai-health-copilot-platform/
├── docs/architecture/          # Architecture documentation (9 documents)
│   ├── 01-system-overview.md   # C4 diagrams, tech stack, data flows
│   ├── 02-low-level-design.md  # Service decomposition, AI pipeline
│   ├── 03-database-schema.md   # Full SQL schemas (6 databases)
│   ├── 04-adrs.md              # 7 Architecture Decision Records
│   ├── 05-folder-structure.md  # Complete project layout
│   ├── 06-security-compliance.md # HIPAA, STRIDE, encryption
│   ├── 07-testing-devops.md    # Testing pyramid, CI/CD, Docker
│   └── 08-interview-guide.md   # Interview talking points
│
├── mobile/src/                 # React Native Patient App
│   ├── app/                    # Entry, navigation, DI container
│   ├── core/                   # Sync engine, feature flags, security
│   ├── features/               # Feature modules (triage, meds, etc.)
│   └── shared/                 # Design system, common components
│
├── backend/                    # FastAPI Microservices
│   ├── shared/                 # JWT, RBAC, Kafka, observability
│   ├── auth-service/
│   ├── health-records-service/ # Vitals, medications, labs
│   ├── ai-orchestration-service/ # Triage agent, RAG, guardrails
│   ├── notification-service/
│   └── analytics-service/
│
├── infrastructure/             # Docker, K8s, Terraform
└── .github/workflows/          # CI/CD pipelines
```

---

## Key Architecture Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Mobile Framework | React Native | TypeScript alignment, enterprise talent pool |
| Local Database | WatermelonDB | Lazy-loaded observables, 100K+ record performance |
| Primary LLM | OpenAI GPT-4 | Highest accuracy for medical reasoning |
| On-Device AI | TensorFlow Lite | < 50ms latency, PII stays on device |
| Fallback LLM | Llama 3 (self-hosted) | HIPAA compliance for sensitive deployments |
| Event Bus | Apache Kafka | Exactly-once semantics, event replay for audit |
| Vector DB | pgvector | Collocated with service DB, zero operational overhead |
| Conflict Resolution | Entity-specific | CRDT for vitals, server-wins for meds, manual for notes |

**→ [All ADRs with full rationale](docs/architecture/04-adrs.md)**

---

## AI Safety Architecture

```
Input ──▶ [Emergency Keywords] ──▶ [RAG Retrieval] ──▶ [LLM Call] ──▶ [Safety Pipeline] ──▶ Output
              │                                                            │
         Immediate                                               5-layer guardrails:
         escalation                                              1. Scope validation
         if emergency                                            2. Hallucination check
                                                                 3. Diagnostic language filter
                                                                 4. Confidence calibration
                                                                 5. Disclaimer injection
```

- **Medication safety**: LLM findings cross-verified against deterministic rules engine (top 100 FDA interactions)
- **Confidence scoring**: Multi-signal (RAG quality + coherence + citations + hedging ratio)
- **Eval pipeline**: Automated testing, deployment gated on safety ≥ 99%, hallucination ≤ 2%

---

## Security & Compliance

Five-layer defense in depth for HIPAA compliance:

1. **Network**: TLS 1.3, mTLS, WAF, DDoS protection
2. **API Gateway**: JWT RS256, rate limiting, CORS
3. **Application**: RBAC, input validation, PII detection
4. **Database**: Row-Level Security, field-level AES-256 encryption
5. **Audit**: Immutable logs, anomaly detection, monthly HIPAA reports

**→ [Full Security Architecture](docs/architecture/06-security-compliance.md)**

---

## Getting Started

### Prerequisites

- Node.js 20+, Python 3.12+, Docker, Docker Compose

### Development Setup

```bash
# 1. Start infrastructure (Postgres, Redis, Kafka, ChromaDB)
cd infrastructure/docker
docker compose -f docker-compose.dev.yml up -d

# 2. Setup Python Virtual Environment
cd ../../
python3 -m venv .venv
source .venv/bin/activate

# 3. Start AI Orchestration Service
cd backend/ai-orchestration-service
pip3 install -e .
uvicorn ai_service.main:app --reload --port 8004

# 4. Start Health Records Service
cd ../health-records-service
pip3 install -e .
uvicorn health_service.main:app --reload --port 8005

# 5. Start mobile app
cd ../../mobile
npm install
npx react-native start
```

---

## Documentation Index

| Document | Description |
|----------|-------------|
| [System Overview](docs/architecture/01-system-overview.md) | C4 diagrams, tech stack, data flows |
| [Low-Level Design](docs/architecture/02-low-level-design.md) | Service APIs, AI pipeline, sync engine |
| [Database Schema](docs/architecture/03-database-schema.md) | Full SQL for all 6 service databases |
| [ADRs](docs/architecture/04-adrs.md) | 7 Architecture Decision Records |
| [Folder Structure](docs/architecture/05-folder-structure.md) | Complete project layout |
| [Security & Compliance](docs/architecture/06-security-compliance.md) | HIPAA, STRIDE, encryption layers |
| [Testing & DevOps](docs/architecture/07-testing-devops.md) | Test pyramid, CI/CD, Docker, environments |
| [Interview Guide](docs/architecture/08-interview-guide.md) | Talking points, Q&A, presentation tips |

---

## License

MIT License — See [LICENSE](LICENSE) for details.

*This is a portfolio/reference architecture project demonstrating Staff/Principal-level engineering.*
