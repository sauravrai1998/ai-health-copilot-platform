# Testing Strategy & DevOps

## Testing Pyramid

```
                    ┌───────────┐
                    │   E2E     │  ~5% of tests
                    │  (Detox)  │  Critical user journeys
                    ├───────────┤
                    │ Contract  │  ~10% of tests
                    │  (Pact)   │  API compatibility
                ┌───┴───────────┴───┐
                │   Integration     │  ~25% of tests
                │   (Supertest +    │  Service boundaries
                │    TestContainers)│
            ┌───┴───────────────────┴───┐
            │       Unit Tests          │  ~60% of tests
            │  (Jest + pytest)          │  Business logic
            └───────────────────────────┘
```

### Unit Tests
| Component | Framework | Coverage Target | Key Focus |
|---|---|---|---|
| Mobile ViewModels | Jest + React Testing Library | 90% | State transitions, error handling |
| Mobile UseCases | Jest | 95% | Business rules, edge cases |
| Mobile Repositories | Jest | 85% | Data mapping, cache logic |
| Backend Services | pytest + pytest-asyncio | 90% | Domain logic, validation |
| Backend API Routes | pytest + httpx | 85% | Request/response contracts |
| AI Guardrails | pytest | 95% | Safety-critical filters |

### Integration Tests
```python
# Example: Health Records Service integration test with TestContainers
@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("timescale/timescaledb:latest-pg16") as pg:
        yield pg

@pytest.fixture(scope="session")
def redis_container():
    with RedisContainer("redis:7-alpine") as redis:
        yield redis

async def test_record_vital_publishes_kafka_event(
    postgres_container, redis_container, kafka_container
):
    """Verify full flow: API → DB → Kafka event published."""
    async with create_test_app(postgres_container, redis_container) as app:
        response = await app.post("/health/patient-123/vitals", json={
            "vital_type": "heart_rate",
            "value_numeric": 72,
            "unit": "bpm",
            "source": "manual"
        })
        assert response.status_code == 201

        # Verify Kafka event was published
        event = await consume_next_event(kafka_container, "health.vitals.recorded")
        assert event["patient_id"] == "patient-123"
        assert event["vital_type"] == "heart_rate"
```

### E2E Tests (Mobile)
```typescript
// Detox E2E: Critical triage user journey
describe('AI Symptom Triage Flow', () => {
  beforeAll(async () => {
    await device.launchApp({ permissions: { notifications: 'YES' } });
    await loginAsTestPatient();
  });

  it('should complete full triage from symptom input to assessment', async () => {
    await element(by.id('tab-triage')).tap();
    await element(by.id('start-triage-btn')).tap();

    // Symptom input
    await element(by.id('symptom-input')).typeText('persistent headache for 3 days');
    await element(by.id('send-btn')).tap();

    // Wait for AI response
    await waitFor(element(by.id('ai-response-0')))
      .toBeVisible()
      .withTimeout(10000);

    // Follow-up question
    await element(by.id('symptom-input')).typeText('also experiencing nausea');
    await element(by.id('send-btn')).tap();

    await waitFor(element(by.id('ai-response-1')))
      .toBeVisible()
      .withTimeout(10000);

    // Get assessment
    await element(by.id('get-assessment-btn')).tap();

    // Verify assessment displayed
    await expect(element(by.id('urgency-badge'))).toBeVisible();
    await expect(element(by.id('confidence-score'))).toBeVisible();
    await expect(element(by.id('recommendations'))).toBeVisible();
  });
});
```

### Contract Testing (Pact)
```typescript
// Mobile ↔ AI Service contract
const provider = new PactV4({
  consumer: 'PatientMobileApp',
  provider: 'AIOrchestrationService',
});

describe('Triage API Contract', () => {
  it('should return structured triage assessment', async () => {
    await provider
      .addInteraction()
      .given('a triage session exists')
      .uponReceiving('a request for triage assessment')
      .withRequest('GET', '/ai/triage/session/session-123/assessment')
      .willRespondWith(200, (body) => {
        body.jsonBody({
          urgency_level: string('semi_urgent'),
          confidence_score: decimal(0.87),
          possible_conditions: eachLike({ name: string(), probability: decimal() }),
          recommendations: eachLike(string()),
          disclaimer: string(),
        });
      });
  });
});
```

### AI Evaluation Strategy
```python
# AI Model evaluation framework
class TriageEvaluator:
    """Evaluate triage model quality against gold-standard dataset."""

    def __init__(self, test_cases: list[TriageTestCase]):
        self.test_cases = test_cases
        self.metrics = {
            "urgency_accuracy": [],
            "recommendation_relevance": [],
            "safety_compliance": [],
            "hallucination_rate": [],
            "latency_p95": [],
        }

    async def evaluate(self, model_provider: str) -> EvalReport:
        for case in self.test_cases:
            result = await self.run_triage(case, model_provider)

            self.metrics["urgency_accuracy"].append(
                result.urgency == case.expected_urgency
            )
            self.metrics["safety_compliance"].append(
                all(flag in result.safety_flags for flag in case.required_flags)
            )
            self.metrics["hallucination_rate"].append(
                self.check_hallucination(result, case)
            )

        return EvalReport(
            model=model_provider,
            urgency_accuracy=mean(self.metrics["urgency_accuracy"]),
            safety_compliance=mean(self.metrics["safety_compliance"]),
            hallucination_rate=mean(self.metrics["hallucination_rate"]),
            # Gate: block deployment if safety < 99% or hallucination > 2%
            passes_gate=self._check_gates(),
        )

    def _check_gates(self) -> bool:
        return (
            mean(self.metrics["safety_compliance"]) >= 0.99
            and mean(self.metrics["hallucination_rate"]) <= 0.02
        )
```

---

## CI/CD Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         CI/CD PIPELINE                               │
│                                                                     │
│  ┌─────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────┐  │
│  │  Push /  │    │  Build   │    │   Test   │    │   Deploy     │  │
│  │   PR     │───▶│  Stage   │───▶│  Stage   │───▶│   Stage      │  │
│  └─────────┘    └──────────┘    └──────────┘    └──────────────┘  │
│                                                                     │
│  BACKEND PIPELINE (per service):                                    │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ 1. Lint (ruff + mypy)                                       │   │
│  │ 2. Unit tests (pytest --cov, gate: 85%)                     │   │
│  │ 3. Integration tests (TestContainers)                       │   │
│  │ 4. Security scan (Bandit + Trivy)                           │   │
│  │ 5. Build Docker image                                       │   │
│  │ 6. Push to ECR                                              │   │
│  │ 7. Deploy to staging (Helm upgrade)                         │   │
│  │ 8. Smoke tests against staging                              │   │
│  │ 9. Contract tests (Pact broker verify)                      │   │
│  │ 10. Manual approval → deploy to production                  │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  MOBILE PIPELINE:                                                   │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ 1. Lint (ESLint + TypeScript strict)                        │   │
│  │ 2. Unit tests (Jest, gate: 85%)                             │   │
│  │ 3. Build Android (./gradlew assembleRelease)                │   │
│  │ 4. Build iOS (xcodebuild, Fastlane)                         │   │
│  │ 5. E2E tests (Detox — Android emulator + iOS simulator)     │   │
│  │ 6. Bundle size check (gate: < 15MB)                         │   │
│  │ 7. Upload to TestFlight / Play Console Internal             │   │
│  │ 8. QA approval → staged rollout (1% → 10% → 50% → 100%)   │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  AI MODEL PIPELINE:                                                 │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ 1. Run eval suite against gold-standard dataset              │   │
│  │ 2. Safety gate: compliance ≥ 99%, hallucination ≤ 2%        │   │
│  │ 3. A/B test new prompts in staging (shadow mode)            │   │
│  │ 4. Human review of edge case outputs                        │   │
│  │ 5. Gradual rollout via feature flag                         │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Mobile Release Strategy
```
Release Cadence:
  • Feature releases: Bi-weekly sprint cycle
  • Hotfixes: Same-day (< 4 hours for P1)
  • OTA updates (CodePush): As needed for JS bundle fixes

Rollout Strategy:
  1. Internal testing (team)         → 1 day
  2. Closed beta (100 users)         → 3 days
  3. Open beta (1% staged rollout)   → 2 days
  4. Gradual rollout (10% → 50%)     → 3 days
  5. Full rollout (100%)             → Monitor 24h

Rollback Plan:
  • JS bundle: CodePush revert (< 5 min)
  • Native: Play Console staged rollout halt + previous version promote
  • iOS: No rollback — expedited review for hotfix build
```

### Environment Strategy
```
┌─────────────┬────────────────┬───────────────┬────────────────┐
│             │ Development    │ Staging       │ Production     │
├─────────────┼────────────────┼───────────────┼────────────────┤
│ K8s Cluster │ Local (Kind)   │ EKS (small)   │ EKS (HA)       │
│ Database    │ Docker PG      │ RDS (single)  │ RDS (multi-AZ) │
│ Redis       │ Docker         │ ElastiCache   │ ElastiCache HA │
│ Kafka       │ Docker         │ MSK (small)   │ MSK (3 broker) │
│ LLM         │ Mock / Local   │ GPT-4 (low $) │ GPT-4 (prod)   │
│ Monitoring  │ Local Grafana  │ Full stack    │ Full + PagerDuty│
│ Data        │ Synthetic      │ Anonymized    │ Real PHI        │
│ Access      │ All devs       │ Dev + QA      │ SRE + on-call   │
└─────────────┴────────────────┴───────────────┴────────────────┘
```

---

## Docker Compose (Development)
```yaml
# infrastructure/docker/docker-compose.dev.yml
version: '3.9'
services:
  postgres:
    image: timescale/timescaledb:latest-pg16
    environment:
      POSTGRES_PASSWORD: dev_password
      POSTGRES_DB: healthcopilot
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]

  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]

  kafka:
    image: confluentinc/cp-kafka:7.6.0
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_LISTENERS: PLAINTEXT://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
      CLUSTER_ID: 'dev-cluster-id'
    ports: ["9092:9092"]

  chromadb:
    image: chromadb/chroma:latest
    ports: ["8000:8000"]
    volumes: ["chromadata:/chroma/chroma"]

  auth-service:
    build: ../../backend/auth-service
    ports: ["8001:8001"]
    env_file: .env.dev
    depends_on: [postgres, redis]

  ai-service:
    build: ../../backend/ai-orchestration-service
    ports: ["8004:8004"]
    env_file: .env.dev
    depends_on: [postgres, redis, kafka, chromadb]

volumes:
  pgdata:
  chromadata:
```
