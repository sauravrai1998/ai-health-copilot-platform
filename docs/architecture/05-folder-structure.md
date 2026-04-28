# Project Folder Structure — AI Health Copilot Platform

```
ai-health-copilot-platform/
│
├── docs/
│   └── architecture/
│       ├── 01-system-overview.md
│       ├── 02-low-level-design.md
│       ├── 03-database-schema.md
│       ├── 04-adrs.md
│       ├── 05-folder-structure.md
│       ├── 06-security-compliance.md
│       ├── 07-testing-strategy.md
│       ├── 08-devops-delivery.md
│       └── 09-interview-guide.md
│
├── mobile/                                 # React Native Patient App
│   ├── package.json
│   ├── tsconfig.json
│   ├── babel.config.js
│   ├── metro.config.js
│   ├── app.json
│   │
│   ├── src/
│   │   ├── app/                            # App entry, navigation, providers
│   │   │   ├── App.tsx
│   │   │   ├── AppProviders.tsx
│   │   │   ├── navigation/
│   │   │   │   ├── RootNavigator.tsx
│   │   │   │   ├── AuthNavigator.tsx
│   │   │   │   ├── MainTabNavigator.tsx
│   │   │   │   └── types.ts
│   │   │   └── di/
│   │   │       ├── container.ts            # DI container setup
│   │   │       └── modules/
│   │   │           ├── networkModule.ts
│   │   │           ├── storageModule.ts
│   │   │           ├── aiModule.ts
│   │   │           └── repositoryModule.ts
│   │   │
│   │   ├── core/                           # Shared infrastructure
│   │   │   ├── network/
│   │   │   │   ├── apiClient.ts            # Axios instance + interceptors
│   │   │   │   ├── authInterceptor.ts
│   │   │   │   ├── retryInterceptor.ts
│   │   │   │   └── types.ts
│   │   │   ├── storage/
│   │   │   │   ├── secureStorage.ts        # Keychain/Keystore wrapper
│   │   │   │   ├── database.ts             # WatermelonDB setup
│   │   │   │   └── mmkvStorage.ts          # Fast KV cache (MMKV)
│   │   │   ├── sync/
│   │   │   │   ├── SyncEngine.ts           # Core sync orchestrator
│   │   │   │   ├── SyncQueue.ts            # Pending operations queue
│   │   │   │   ├── ConflictResolver.ts     # Entity-specific resolution
│   │   │   │   ├── SyncStatus.ts           # Observable sync state
│   │   │   │   └── strategies/
│   │   │   │       ├── CRDTStrategy.ts
│   │   │   │       ├── ServerWinsStrategy.ts
│   │   │   │       └── ManualMergeStrategy.ts
│   │   │   ├── ai/
│   │   │   │   ├── OnDeviceInference.ts    # TFLite wrapper
│   │   │   │   ├── ModelManager.ts         # OTA model download/cache
│   │   │   │   └── models/                 # TFLite model assets
│   │   │   ├── security/
│   │   │   │   ├── BiometricAuth.ts
│   │   │   │   ├── EncryptionService.ts
│   │   │   │   ├── CertificatePinning.ts
│   │   │   │   └── JailbreakDetection.ts
│   │   │   ├── analytics/
│   │   │   │   ├── AnalyticsService.ts
│   │   │   │   ├── CrashReporter.ts
│   │   │   │   └── PerformanceMonitor.ts
│   │   │   ├── config/
│   │   │   │   ├── RemoteConfig.ts         # Firebase Remote Config
│   │   │   │   ├── FeatureFlags.ts         # Feature flag service
│   │   │   │   └── Environment.ts          # Env-specific config
│   │   │   └── utils/
│   │   │       ├── dateUtils.ts
│   │   │       ├── formatters.ts
│   │   │       └── validators.ts
│   │   │
│   │   ├── features/                       # Feature modules (vertical slices)
│   │   │   │
│   │   │   ├── auth/                       # Authentication feature
│   │   │   │   ├── domain/
│   │   │   │   │   ├── entities/
│   │   │   │   │   │   └── User.ts
│   │   │   │   │   ├── repositories/
│   │   │   │   │   │   └── IAuthRepository.ts
│   │   │   │   │   └── usecases/
│   │   │   │   │       ├── LoginUseCase.ts
│   │   │   │   │       ├── RegisterUseCase.ts
│   │   │   │   │       └── BiometricLoginUseCase.ts
│   │   │   │   ├── data/
│   │   │   │   │   ├── repositories/
│   │   │   │   │   │   └── AuthRepository.ts
│   │   │   │   │   ├── datasources/
│   │   │   │   │   │   ├── AuthRemoteDataSource.ts
│   │   │   │   │   │   └── AuthLocalDataSource.ts
│   │   │   │   │   └── models/
│   │   │   │   │       ├── LoginRequest.ts
│   │   │   │   │       └── AuthTokens.ts
│   │   │   │   └── presentation/
│   │   │   │       ├── screens/
│   │   │   │       │   ├── LoginScreen.tsx
│   │   │   │       │   ├── RegisterScreen.tsx
│   │   │   │       │   └── MFAScreen.tsx
│   │   │   │       ├── viewmodels/
│   │   │   │       │   └── useAuthViewModel.ts
│   │   │   │       └── components/
│   │   │   │           ├── LoginForm.tsx
│   │   │   │           └── BiometricPrompt.tsx
│   │   │   │
│   │   │   ├── triage/                     # AI Symptom Triage
│   │   │   │   ├── domain/
│   │   │   │   │   ├── entities/
│   │   │   │   │   │   ├── TriageSession.ts
│   │   │   │   │   │   ├── TriageAssessment.ts
│   │   │   │   │   │   └── SymptomEntry.ts
│   │   │   │   │   ├── repositories/
│   │   │   │   │   │   └── ITriageRepository.ts
│   │   │   │   │   └── usecases/
│   │   │   │   │       ├── StartTriageUseCase.ts
│   │   │   │   │       ├── SendSymptomUseCase.ts
│   │   │   │   │       ├── GetAssessmentUseCase.ts
│   │   │   │   │       └── PreClassifyUrgencyUseCase.ts
│   │   │   │   ├── data/
│   │   │   │   │   ├── repositories/
│   │   │   │   │   │   └── TriageRepository.ts
│   │   │   │   │   ├── datasources/
│   │   │   │   │   │   ├── TriageRemoteDataSource.ts
│   │   │   │   │   │   └── TriageLocalDataSource.ts
│   │   │   │   │   └── models/
│   │   │   │   │       ├── TriageSessionModel.ts
│   │   │   │   │       └── TriageMessageDTO.ts
│   │   │   │   └── presentation/
│   │   │   │       ├── screens/
│   │   │   │       │   ├── TriageChatScreen.tsx
│   │   │   │       │   └── TriageResultScreen.tsx
│   │   │   │       ├── viewmodels/
│   │   │   │       │   └── useTriageViewModel.ts
│   │   │   │       └── components/
│   │   │   │           ├── SymptomInput.tsx
│   │   │   │           ├── TriageChat.tsx
│   │   │   │           ├── UrgencyBadge.tsx
│   │   │   │           └── ConfidenceIndicator.tsx
│   │   │   │
│   │   │   ├── medications/                # Medication Intelligence
│   │   │   │   ├── domain/
│   │   │   │   │   ├── entities/
│   │   │   │   │   │   ├── Medication.ts
│   │   │   │   │   │   └── Interaction.ts
│   │   │   │   │   ├── repositories/
│   │   │   │   │   │   └── IMedicationRepository.ts
│   │   │   │   │   └── usecases/
│   │   │   │   │       ├── GetMedicationsUseCase.ts
│   │   │   │   │       ├── CheckInteractionsUseCase.ts
│   │   │   │   │       └── SetReminderUseCase.ts
│   │   │   │   ├── data/
│   │   │   │   │   └── ...
│   │   │   │   └── presentation/
│   │   │   │       └── ...
│   │   │   │
│   │   │   ├── dashboard/                  # Health Metrics Dashboard
│   │   │   │   ├── domain/
│   │   │   │   │   ├── entities/
│   │   │   │   │   │   ├── Vital.ts
│   │   │   │   │   │   ├── HealthMetric.ts
│   │   │   │   │   │   └── TrendAnalysis.ts
│   │   │   │   │   └── usecases/
│   │   │   │   │       ├── GetVitalsUseCase.ts
│   │   │   │   │       ├── RecordVitalUseCase.ts
│   │   │   │   │       └── GetTrendsUseCase.ts
│   │   │   │   ├── data/
│   │   │   │   │   └── ...
│   │   │   │   └── presentation/
│   │   │   │       ├── screens/
│   │   │   │       │   └── DashboardScreen.tsx
│   │   │   │       ├── viewmodels/
│   │   │   │       │   └── useDashboardViewModel.ts
│   │   │   │       └── components/
│   │   │   │           ├── VitalCard.tsx
│   │   │   │           ├── TrendChart.tsx
│   │   │   │           └── MetricGrid.tsx
│   │   │   │
│   │   │   ├── wellness/                   # AI Wellness Coach
│   │   │   │   └── ... (same layered structure)
│   │   │   │
│   │   │   ├── labs/                       # Lab Report Intelligence
│   │   │   │   └── ... (same layered structure)
│   │   │   │
│   │   │   └── emergency/                  # Emergency Workflow
│   │   │       └── ... (same layered structure)
│   │   │
│   │   ├── shared/                         # Shared UI components
│   │   │   ├── components/
│   │   │   │   ├── Button.tsx
│   │   │   │   ├── Card.tsx
│   │   │   │   ├── LoadingOverlay.tsx
│   │   │   │   ├── ErrorBoundary.tsx
│   │   │   │   └── OfflineBanner.tsx
│   │   │   └── theme/
│   │   │       ├── colors.ts
│   │   │       ├── typography.ts
│   │   │       ├── spacing.ts
│   │   │       └── ThemeProvider.tsx
│   │   │
│   │   └── __tests__/
│   │       ├── unit/
│   │       ├── integration/
│   │       └── e2e/
│   │
│   ├── android/
│   ├── ios/
│   └── .env.example
│
├── backend/                                # FastAPI Microservices
│   ├── shared/                             # Shared libraries
│   │   ├── pyproject.toml
│   │   └── src/
│   │       └── shared/
│   │           ├── auth/
│   │           │   ├── jwt_handler.py
│   │           │   ├── rbac.py
│   │           │   └── middleware.py
│   │           ├── database/
│   │           │   ├── base.py
│   │           │   ├── session.py
│   │           │   └── migrations.py
│   │           ├── events/
│   │           │   ├── kafka_producer.py
│   │           │   ├── kafka_consumer.py
│   │           │   └── event_schemas.py
│   │           ├── observability/
│   │           │   ├── tracing.py
│   │           │   ├── metrics.py
│   │           │   └── logging_config.py
│   │           ├── security/
│   │           │   ├── encryption.py
│   │           │   ├── field_encryption.py
│   │           │   └── audit.py
│   │           └── models/
│   │               └── base_schemas.py
│   │
│   ├── auth-service/
│   │   ├── pyproject.toml
│   │   ├── Dockerfile
│   │   ├── alembic/                        # DB migrations
│   │   ├── src/
│   │   │   └── auth_service/
│   │   │       ├── main.py
│   │   │       ├── config.py
│   │   │       ├── api/
│   │   │       │   ├── routes.py
│   │   │       │   └── dependencies.py
│   │   │       ├── domain/
│   │   │       │   ├── entities.py
│   │   │       │   └── services.py
│   │   │       ├── data/
│   │   │       │   ├── models.py
│   │   │       │   └── repositories.py
│   │   │       └── events/
│   │   │           └── publishers.py
│   │   └── tests/
│   │
│   ├── user-service/
│   │   └── ... (same structure)
│   │
│   ├── health-records-service/
│   │   └── ... (same structure)
│   │
│   ├── ai-orchestration-service/
│   │   ├── pyproject.toml
│   │   ├── Dockerfile
│   │   ├── src/
│   │   │   └── ai_service/
│   │   │       ├── main.py
│   │   │       ├── config.py
│   │   │       ├── api/
│   │   │       │   └── routes.py
│   │   │       ├── domain/
│   │   │       │   ├── entities.py
│   │   │       │   └── services.py
│   │   │       ├── agents/
│   │   │       │   ├── triage_agent.py
│   │   │       │   ├── medication_agent.py
│   │   │       │   ├── wellness_agent.py
│   │   │       │   └── lab_agent.py
│   │   │       ├── chains/
│   │   │       │   ├── triage_chain.py
│   │   │       │   └── rag_chain.py
│   │   │       ├── prompts/
│   │   │       │   ├── triage_prompts.py
│   │   │       │   ├── medication_prompts.py
│   │   │       │   └── safety_prompts.py
│   │   │       ├── rag/
│   │   │       │   ├── retriever.py
│   │   │       │   ├── embeddings.py
│   │   │       │   ├── reranker.py
│   │   │       │   └── knowledge_ingest.py
│   │   │       ├── guardrails/
│   │   │       │   ├── hallucination_detector.py
│   │   │       │   ├── confidence_scorer.py
│   │   │       │   ├── safety_filter.py
│   │   │       │   └── scope_validator.py
│   │   │       └── llm/
│   │   │           ├── router.py
│   │   │           ├── openai_provider.py
│   │   │           ├── llama_provider.py
│   │   │           └── fallback_handler.py
│   │   └── tests/
│   │
│   ├── notification-service/
│   │   └── ... (same structure)
│   │
│   └── analytics-service/
│       └── ... (same structure)
│
├── portal/                                 # Provider Admin Portal (Next.js)
│   ├── package.json
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── hooks/
│   │   └── services/
│   └── ...
│
├── infrastructure/                         # IaC & DevOps
│   ├── docker/
│   │   ├── docker-compose.yml
│   │   └── docker-compose.dev.yml
│   ├── kubernetes/
│   │   ├── base/
│   │   ├── overlays/
│   │   │   ├── dev/
│   │   │   ├── staging/
│   │   │   └── production/
│   │   └── helm/
│   ├── terraform/
│   │   ├── modules/
│   │   ├── environments/
│   │   └── main.tf
│   └── scripts/
│       ├── seed-knowledge-base.py
│       └── generate-openapi-clients.sh
│
├── .github/
│   └── workflows/
│       ├── ci-backend.yml
│       ├── ci-mobile.yml
│       ├── cd-staging.yml
│       └── cd-production.yml
│
├── README.md
└── Makefile
```

## Architecture Principles Reflected in Structure

1. **Feature-first mobile**: Each feature (`triage/`, `medications/`, `dashboard/`) is a vertical slice with its own domain/data/presentation layers. Features can be developed and tested independently.

2. **Shared core**: Cross-cutting concerns (network, storage, sync, security) live in `core/` and are injected via DI. No feature directly instantiates infrastructure.

3. **Backend service isolation**: Each service has its own `Dockerfile`, `pyproject.toml`, and test suite. `shared/` is a pip-installable library, not a monolith dependency.

4. **Infrastructure as code**: `terraform/` for cloud resources, `kubernetes/` with Kustomize overlays for environment-specific config, and `helm/` for complex deployments.

5. **CI/CD separation**: Backend and mobile have separate CI pipelines because they have different build/test/deploy cycles.
