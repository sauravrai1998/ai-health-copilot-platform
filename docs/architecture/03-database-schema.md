# Database Schema — AI Health Copilot Platform

## Schema Strategy

- **Multi-database**: Each microservice owns its schema (database-per-service)
- **PostgreSQL 16**: Primary OLTP store with Row-Level Security
- **TimescaleDB**: Health metrics time-series (extension on same PG cluster)
- **pgvector**: Embedding storage for RAG (extension on AI service DB)
- **Redis 7**: Session cache, rate limiting, pub/sub

---

## Auth Service Database (`auth_db`)

```sql
-- Enum types
CREATE TYPE user_role AS ENUM ('patient', 'provider', 'admin', 'superadmin');
CREATE TYPE mfa_method AS ENUM ('totp', 'sms', 'email');
CREATE TYPE session_status AS ENUM ('active', 'expired', 'revoked');

-- Core users table (minimal — profile data lives in user_service)
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) UNIQUE NOT NULL,
    phone           VARCHAR(20) UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,  -- bcrypt
    role            user_role NOT NULL DEFAULT 'patient',
    is_active       BOOLEAN DEFAULT true,
    is_verified     BOOLEAN DEFAULT false,
    mfa_enabled     BOOLEAN DEFAULT false,
    mfa_method      mfa_method,
    mfa_secret_enc  BYTEA,  -- AES-256-GCM encrypted TOTP secret
    failed_attempts INT DEFAULT 0,
    locked_until    TIMESTAMPTZ,
    password_changed_at TIMESTAMPTZ DEFAULT now(),
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_phone ON users(phone) WHERE phone IS NOT NULL;

-- Refresh tokens (rotate on use)
CREATE TABLE refresh_tokens (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash      VARCHAR(255) NOT NULL,  -- SHA-256 of actual token
    device_id       VARCHAR(255),
    ip_address      INET,
    user_agent      TEXT,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id);
CREATE INDEX idx_refresh_tokens_expires ON refresh_tokens(expires_at)
    WHERE revoked_at IS NULL;

-- Active sessions (Redis-backed, PG for audit)
CREATE TABLE sessions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    device_id       VARCHAR(255) NOT NULL,
    ip_address      INET,
    user_agent      TEXT,
    status          session_status DEFAULT 'active',
    last_active_at  TIMESTAMPTZ DEFAULT now(),
    created_at      TIMESTAMPTZ DEFAULT now(),
    expired_at      TIMESTAMPTZ
);

-- Row-Level Security
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
CREATE POLICY users_self_access ON users
    USING (id = current_setting('app.current_user_id')::UUID);
CREATE POLICY users_admin_access ON users
    USING (current_setting('app.current_user_role') IN ('admin', 'superadmin'));
```

---

## User Profile Service Database (`user_db`)

```sql
CREATE TYPE gender_type AS ENUM ('male', 'female', 'non_binary', 'prefer_not_to_say');
CREATE TYPE blood_type AS ENUM ('A+','A-','B+','B-','AB+','AB-','O+','O-');

-- Patient profiles
CREATE TABLE patient_profiles (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID UNIQUE NOT NULL,  -- FK to auth_db.users (cross-service ref)
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    date_of_birth_enc BYTEA NOT NULL,  -- Field-level AES-256 encryption
    ssn_enc         BYTEA,             -- Field-level AES-256 encryption
    gender          gender_type,
    blood_type      blood_type,
    height_cm       DECIMAL(5,1),
    weight_kg       DECIMAL(5,1),
    allergies       JSONB DEFAULT '[]',
    chronic_conditions JSONB DEFAULT '[]',
    emergency_contact JSONB,
    address_enc     BYTEA,             -- Encrypted address
    insurance_info_enc BYTEA,          -- Encrypted insurance
    timezone        VARCHAR(50) DEFAULT 'UTC',
    locale          VARCHAR(10) DEFAULT 'en-US',
    avatar_url      TEXT,
    onboarding_completed BOOLEAN DEFAULT false,
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now(),
    version         INT DEFAULT 1       -- Optimistic locking
);

CREATE INDEX idx_patient_profiles_user ON patient_profiles(user_id);

-- Provider profiles
CREATE TABLE provider_profiles (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID UNIQUE NOT NULL,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    specialty       VARCHAR(100),
    license_number  VARCHAR(100),
    npi_number      VARCHAR(20),
    facility_id     UUID,
    department      VARCHAR(100),
    is_accepting_patients BOOLEAN DEFAULT true,
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

-- Care team assignments
CREATE TABLE care_team_assignments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,  -- References patient_profiles.user_id
    provider_id     UUID NOT NULL,  -- References provider_profiles.user_id
    role            VARCHAR(50) NOT NULL,  -- 'primary', 'specialist', 'nurse'
    assigned_at     TIMESTAMPTZ DEFAULT now(),
    removed_at      TIMESTAMPTZ,
    assigned_by     UUID NOT NULL,
    UNIQUE(patient_id, provider_id, role) WHERE removed_at IS NULL
);

-- User preferences (feature flags, notification settings)
CREATE TABLE user_preferences (
    user_id         UUID PRIMARY KEY,
    notification_channels JSONB DEFAULT '{"push": true, "email": true, "sms": false}',
    feature_flags   JSONB DEFAULT '{}',
    theme           VARCHAR(20) DEFAULT 'system',
    data_sharing_consent BOOLEAN DEFAULT false,
    ai_consent      BOOLEAN DEFAULT false,
    updated_at      TIMESTAMPTZ DEFAULT now()
);
```

---

## Health Records Service Database (`health_db`)

```sql
-- ============================================================
-- VITALS — TimescaleDB Hypertable for time-series performance
-- ============================================================
CREATE TABLE vitals (
    id              UUID DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,
    recorded_at     TIMESTAMPTZ NOT NULL,
    vital_type      VARCHAR(50) NOT NULL,  -- 'heart_rate', 'blood_pressure', 'spo2', etc.
    value_numeric   DECIMAL(10,2),
    value_systolic  DECIMAL(5,1),  -- For blood pressure
    value_diastolic DECIMAL(5,1),
    unit            VARCHAR(20) NOT NULL,
    source          VARCHAR(50) NOT NULL,  -- 'manual', 'apple_watch', 'fitbit', 'withings'
    device_id       VARCHAR(100),
    is_anomaly      BOOLEAN DEFAULT false,
    notes           TEXT,
    sync_id         UUID NOT NULL,  -- Idempotency key for offline sync
    created_at      TIMESTAMPTZ DEFAULT now(),
    PRIMARY KEY (patient_id, recorded_at, id)
);

-- Convert to TimescaleDB hypertable
SELECT create_hypertable('vitals', 'recorded_at',
    partitioning_column => 'patient_id',
    number_partitions => 4
);

-- Continuous aggregate for dashboard (1-hour buckets)
CREATE MATERIALIZED VIEW vitals_hourly
WITH (timescaledb.continuous) AS
SELECT
    patient_id,
    vital_type,
    time_bucket('1 hour', recorded_at) AS bucket,
    AVG(value_numeric) AS avg_value,
    MIN(value_numeric) AS min_value,
    MAX(value_numeric) AS max_value,
    COUNT(*) AS reading_count
FROM vitals
GROUP BY patient_id, vital_type, bucket;

-- Refresh policy: auto-refresh every 30 minutes
SELECT add_continuous_aggregate_policy('vitals_hourly',
    start_offset => INTERVAL '2 hours',
    end_offset => INTERVAL '30 minutes',
    schedule_interval => INTERVAL '30 minutes'
);

-- Retention policy: raw data 2 years, aggregates forever
SELECT add_retention_policy('vitals', INTERVAL '2 years');

-- ============================================================
-- MEDICATIONS
-- ============================================================
CREATE TYPE medication_status AS ENUM ('active', 'discontinued', 'completed', 'on_hold');

CREATE TABLE medications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,
    name            VARCHAR(255) NOT NULL,
    generic_name    VARCHAR(255),
    rxnorm_code     VARCHAR(20),   -- RxNorm standardized code
    ndc_code        VARCHAR(20),   -- National Drug Code
    dosage          VARCHAR(100) NOT NULL,
    frequency       VARCHAR(100) NOT NULL,
    route           VARCHAR(50),   -- 'oral', 'topical', 'injection'
    prescribed_by   UUID,
    prescribed_date DATE NOT NULL,
    start_date      DATE NOT NULL,
    end_date        DATE,
    status          medication_status DEFAULT 'active',
    refills_remaining INT,
    pharmacy_notes  TEXT,
    side_effects    JSONB DEFAULT '[]',
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_medications_patient ON medications(patient_id);
CREATE INDEX idx_medications_active ON medications(patient_id, status)
    WHERE status = 'active';
CREATE INDEX idx_medications_rxnorm ON medications(rxnorm_code);

-- ============================================================
-- LAB RESULTS
-- ============================================================
CREATE TYPE lab_status AS ENUM ('pending', 'processing', 'completed', 'cancelled');

CREATE TABLE lab_results (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,
    order_id        VARCHAR(100),
    lab_name        VARCHAR(255) NOT NULL,
    test_type       VARCHAR(100) NOT NULL,
    loinc_code      VARCHAR(20),  -- LOINC standardized code
    status          lab_status DEFAULT 'pending',
    ordered_by      UUID,
    ordered_at      TIMESTAMPTZ,
    collected_at    TIMESTAMPTZ,
    resulted_at     TIMESTAMPTZ,
    results         JSONB,         -- Structured results
    reference_ranges JSONB,
    interpretation  TEXT,
    is_critical     BOOLEAN DEFAULT false,
    document_url    TEXT,           -- S3 path to original PDF
    ai_summary      TEXT,           -- AI-generated interpretation
    ai_confidence   DECIMAL(3,2),
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_labs_patient ON lab_results(patient_id);
CREATE INDEX idx_labs_critical ON lab_results(patient_id, is_critical)
    WHERE is_critical = true;

-- ============================================================
-- MEDICAL HISTORY (Append-Only Event Log)
-- ============================================================
CREATE TABLE medical_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,
    event_type      VARCHAR(50) NOT NULL,  -- 'diagnosis', 'procedure', 'immunization', 'allergy'
    event_date      DATE NOT NULL,
    icd10_code      VARCHAR(10),
    cpt_code        VARCHAR(10),
    description     TEXT NOT NULL,
    provider_id     UUID,
    facility        VARCHAR(255),
    notes           TEXT,
    attachments     JSONB DEFAULT '[]',  -- S3 references
    created_at      TIMESTAMPTZ DEFAULT now()
    -- No updated_at: append-only by design
);

CREATE INDEX idx_medical_events_patient ON medical_events(patient_id, event_date DESC);
CREATE INDEX idx_medical_events_icd10 ON medical_events(icd10_code);

-- ============================================================
-- SYNC TRACKING (Offline-First Support)
-- ============================================================
CREATE TABLE sync_changelog (
    id              BIGSERIAL PRIMARY KEY,
    entity_type     VARCHAR(50) NOT NULL,  -- 'vital', 'medication', 'lab_result'
    entity_id       UUID NOT NULL,
    patient_id      UUID NOT NULL,
    operation       VARCHAR(10) NOT NULL,  -- 'INSERT', 'UPDATE', 'DELETE'
    changed_fields  JSONB,
    server_version  BIGINT NOT NULL,       -- Monotonically increasing per patient
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_sync_changelog_patient ON sync_changelog(patient_id, server_version);
```

---

## AI Orchestration Service Database (`ai_db`)

```sql
-- ============================================================
-- TRIAGE SESSIONS
-- ============================================================
CREATE TYPE triage_urgency AS ENUM ('emergency', 'urgent', 'semi_urgent', 'routine', 'self_care');
CREATE TYPE session_state AS ENUM ('active', 'completed', 'escalated', 'expired');

CREATE TABLE triage_sessions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id      UUID NOT NULL,
    state           session_state DEFAULT 'active',
    initial_complaint TEXT NOT NULL,
    urgency_level   triage_urgency,
    confidence_score DECIMAL(3,2),
    on_device_urgency_score DECIMAL(3,2),  -- TFLite pre-classification
    assessment      JSONB,         -- Structured triage output
    recommendations JSONB,
    differential_diagnoses JSONB,
    safety_flags    JSONB DEFAULT '[]',
    escalated_to    UUID,          -- Provider ID if escalated
    model_used      VARCHAR(50),   -- 'gpt-4', 'llama-3', 'tflite'
    total_tokens    INT,
    latency_ms      INT,
    created_at      TIMESTAMPTZ DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ DEFAULT now() + INTERVAL '24 hours'
);

CREATE INDEX idx_triage_patient ON triage_sessions(patient_id, created_at DESC);
CREATE INDEX idx_triage_active ON triage_sessions(state) WHERE state = 'active';

-- Conversation messages within a triage session
CREATE TABLE triage_messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id      UUID NOT NULL REFERENCES triage_sessions(id) ON DELETE CASCADE,
    role            VARCHAR(20) NOT NULL,  -- 'user', 'assistant', 'system'
    content         TEXT NOT NULL,
    metadata        JSONB,         -- RAG citations, confidence, tool calls
    tokens_used     INT,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_triage_messages_session ON triage_messages(session_id, created_at);

-- ============================================================
-- RAG KNOWLEDGE BASE (pgvector)
-- ============================================================
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE medical_knowledge (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source          VARCHAR(100) NOT NULL,   -- 'mayo_clinic', 'cdc', 'nih', 'fda'
    category        VARCHAR(50) NOT NULL,    -- 'symptoms', 'conditions', 'medications', 'guidelines'
    title           TEXT NOT NULL,
    content         TEXT NOT NULL,
    content_hash    VARCHAR(64) NOT NULL,    -- SHA-256 for dedup
    embedding       vector(1536) NOT NULL,   -- OpenAI ada-002 embeddings
    metadata        JSONB,
    last_verified   DATE,
    is_active       BOOLEAN DEFAULT true,
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

-- IVFFlat index for approximate nearest neighbor search
CREATE INDEX idx_knowledge_embedding ON medical_knowledge
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

CREATE INDEX idx_knowledge_category ON medical_knowledge(category, is_active);

-- ============================================================
-- AI SAFETY & AUDIT
-- ============================================================
CREATE TABLE ai_safety_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id      UUID REFERENCES triage_sessions(id),
    event_type      VARCHAR(50) NOT NULL,    -- 'hallucination_detected', 'low_confidence', 'scope_violation', 'emergency_trigger'
    severity        VARCHAR(20) NOT NULL,    -- 'info', 'warning', 'critical'
    details         JSONB NOT NULL,
    model_output    TEXT,
    corrective_action VARCHAR(100),          -- 'filtered', 'escalated', 'disclaimer_added'
    reviewed_by     UUID,
    reviewed_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_safety_events_session ON ai_safety_events(session_id);
CREATE INDEX idx_safety_events_severity ON ai_safety_events(severity, created_at DESC);

-- Prompt templates (versioned)
CREATE TABLE prompt_templates (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL,
    version         INT NOT NULL,
    template        TEXT NOT NULL,
    variables       JSONB NOT NULL,  -- Expected template variables
    is_active       BOOLEAN DEFAULT false,
    a_b_group       VARCHAR(10),     -- 'control', 'variant_a', 'variant_b'
    performance_metrics JSONB,       -- Tracked accuracy/satisfaction
    created_by      UUID NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now(),
    UNIQUE(name, version)
);
```

---

## Notification Service Database (`notification_db`)

```sql
CREATE TYPE notification_channel AS ENUM ('push', 'email', 'sms', 'in_app');
CREATE TYPE notification_priority AS ENUM ('low', 'normal', 'high', 'critical');
CREATE TYPE notification_status AS ENUM ('pending', 'sent', 'delivered', 'failed', 'read');

CREATE TABLE notifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL,
    channel         notification_channel NOT NULL,
    priority        notification_priority DEFAULT 'normal',
    status          notification_status DEFAULT 'pending',
    title           VARCHAR(255) NOT NULL,
    body            TEXT NOT NULL,
    data            JSONB,           -- Deep link, action buttons
    category        VARCHAR(50),     -- 'triage', 'medication', 'lab', 'alert'
    sent_at         TIMESTAMPTZ,
    delivered_at    TIMESTAMPTZ,
    read_at         TIMESTAMPTZ,
    failed_reason   TEXT,
    retry_count     INT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_notifications_user ON notifications(user_id, created_at DESC);
CREATE INDEX idx_notifications_pending ON notifications(status, priority)
    WHERE status = 'pending';

-- Device tokens for push notifications
CREATE TABLE device_tokens (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL,
    platform        VARCHAR(10) NOT NULL,  -- 'ios', 'android'
    token           TEXT NOT NULL,
    is_active       BOOLEAN DEFAULT true,
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now(),
    UNIQUE(user_id, token)
);
```

---

## Audit Service Database (`audit_db`)

```sql
-- Immutable, append-only audit log
CREATE TABLE audit_logs (
    id              BIGSERIAL PRIMARY KEY,  -- Sequential for ordering
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id        UUID NOT NULL,
    actor_role      VARCHAR(20) NOT NULL,
    action          VARCHAR(50) NOT NULL,   -- 'read', 'create', 'update', 'delete', 'export'
    resource_type   VARCHAR(50) NOT NULL,   -- 'patient_record', 'lab_result', 'medication'
    resource_id     UUID NOT NULL,
    patient_id      UUID,                   -- Whose data was accessed
    ip_address      INET,
    user_agent      TEXT,
    request_id      UUID,                   -- Correlation ID
    changes         JSONB,                  -- Before/after for mutations
    justification   TEXT,                   -- "Break the glass" reason
    risk_score      DECIMAL(3,2)            -- Anomaly detection score
);

-- Partitioned by month for performance
CREATE INDEX idx_audit_actor ON audit_logs(actor_id, timestamp DESC);
CREATE INDEX idx_audit_patient ON audit_logs(patient_id, timestamp DESC);
CREATE INDEX idx_audit_resource ON audit_logs(resource_type, resource_id);
CREATE INDEX idx_audit_risk ON audit_logs(risk_score DESC)
    WHERE risk_score > 0.7;

-- HIPAA access report materialized view
CREATE MATERIALIZED VIEW hipaa_access_report AS
SELECT
    patient_id,
    actor_id,
    actor_role,
    action,
    resource_type,
    COUNT(*) AS access_count,
    MIN(timestamp) AS first_access,
    MAX(timestamp) AS last_access,
    date_trunc('month', timestamp) AS report_month
FROM audit_logs
WHERE patient_id IS NOT NULL
GROUP BY patient_id, actor_id, actor_role, action, resource_type,
         date_trunc('month', timestamp);
```

---

## Architect Review Notes — Database Design

### Key Decisions

1. **Database-per-service**: Each microservice owns its data store. Cross-service references use UUIDs (not foreign keys) to maintain service independence. Eventual consistency via Kafka events.

2. **TimescaleDB for vitals**: Healthcare vitals are classic time-series data. Hypertables provide 10-100x query performance over vanilla PostgreSQL for range queries. Continuous aggregates pre-compute dashboard data.

3. **pgvector over standalone ChromaDB**: For the initial scale (< 1M embeddings), pgvector collocated with the AI service database eliminates operational overhead of a separate vector store. Migration path to dedicated Pinecone/Weaviate exists when needed.

4. **Field-level encryption (PII)**: DOB, SSN, and address are encrypted at the application layer with AES-256-GCM before storage. Even DBA access doesn't expose PII — keys are in AWS KMS with separate IAM policies.

5. **Append-only audit log**: HIPAA requires immutable access logs. No UPDATE/DELETE permissions on audit tables. Monthly partitioning keeps query performance manageable.

6. **Sync changelog pattern**: The `sync_changelog` table with monotonic `server_version` per patient enables efficient delta sync — mobile clients send their last known version and receive only changes since then.
