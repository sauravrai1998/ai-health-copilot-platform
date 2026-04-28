# Security & Compliance Architecture

## HIPAA Compliance Matrix

| HIPAA Requirement | Implementation | Component |
|---|---|---|
| Access Controls (§164.312(a)) | RBAC + RLS + JWT + MFA | Auth Service, PostgreSQL |
| Audit Controls (§164.312(b)) | Immutable append-only audit log | Audit Service |
| Integrity Controls (§164.312(c)) | SHA-256 checksums, digital signatures | Health Records Service |
| Transmission Security (§164.312(e)) | TLS 1.3, mTLS between services | Ingress, Service Mesh |
| Encryption at Rest (§164.312(a)(2)(iv)) | AES-256-GCM, AWS KMS | All data stores |
| Minimum Necessary (§164.502(b)) | Row-Level Security, field-level encryption | PostgreSQL, Application |
| BAA (§164.502(e)) | BAA with AWS/GCP, OpenAI | Legal/Procurement |
| Breach Notification (§164.408) | Anomaly detection → automated incident workflow | Analytics + PagerDuty |

---

## Threat Model (STRIDE Analysis)

```
┌──────────────────┬─────────────────────────────────────────────────────┐
│ Threat           │ Mitigations                                         │
├──────────────────┼─────────────────────────────────────────────────────┤
│ Spoofing         │ • OAuth 2.0 + PKCE (no implicit grant)             │
│                  │ • MFA enrollment for all provider accounts          │
│                  │ • Certificate pinning on mobile                     │
│                  │ • Device attestation (SafetyNet / DeviceCheck)      │
│                  │                                                     │
│ Tampering        │ • Request signing (HMAC-SHA256)                     │
│                  │ • Immutable audit logs                              │
│                  │ • Database integrity constraints                    │
│                  │ • Code signing for mobile releases                  │
│                  │                                                     │
│ Repudiation      │ • Comprehensive audit logging                       │
│                  │ • Non-repudiation via signed JWTs                   │
│                  │ • Correlation IDs across all services               │
│                  │                                                     │
│ Info Disclosure  │ • Field-level encryption for PII                    │
│                  │ • PII masking in logs (automated)                   │
│                  │ • Response filtering by role                        │
│                  │ • Jailbreak/root detection → restrict access        │
│                  │                                                     │
│ Denial of Svc    │ • Rate limiting (Kong API Gateway)                  │
│                  │ • Circuit breakers (Istio)                          │
│                  │ • DDoS protection (Cloudflare)                      │
│                  │ • Queue-based async processing                      │
│                  │                                                     │
│ Elevation of     │ • Principle of least privilege                      │
│ Privilege        │ • Row-Level Security (PostgreSQL)                   │
│                  │ • Service-to-service auth (mTLS)                    │
│                  │ • Break-the-glass with justification logging        │
└──────────────────┴─────────────────────────────────────────────────────┘
```

---

## Authentication & Authorization Flow

```
┌────────┐     ┌─────────┐     ┌──────────┐     ┌─────────┐
│ Mobile │     │   API   │     │   Auth   │     │  Redis  │
│  App   │     │ Gateway │     │ Service  │     │  Cache  │
└───┬────┘     └────┬────┘     └────┬─────┘     └────┬────┘
    │               │               │                 │
    │ 1. Login      │               │                 │
    │  (email+pwd)  │               │                 │
    │──────────────▶│               │                 │
    │               │ 2. Forward    │                 │
    │               │──────────────▶│                 │
    │               │               │                 │
    │               │               │ 3. Verify pwd   │
    │               │               │    (bcrypt)     │
    │               │               │                 │
    │               │               │ 4. MFA check    │
    │               │  5. MFA req   │                 │
    │◀──────────────│◀──────────────│                 │
    │               │               │                 │
    │ 6. TOTP code  │               │                 │
    │──────────────▶│──────────────▶│                 │
    │               │               │                 │
    │               │               │ 7. Generate     │
    │               │               │    JWT (RS256)  │
    │               │               │    + refresh    │
    │               │               │                 │
    │               │               │ 8. Store session│
    │               │               │────────────────▶│
    │               │               │                 │
    │  9. Tokens    │               │                 │
    │◀──────────────│◀──────────────│                 │
    │               │               │                 │
    │ 10. API call  │               │                 │
    │  + Bearer JWT │               │                 │
    │──────────────▶│               │                 │
    │               │ 11. Validate  │                 │
    │               │    JWT sig    │                 │
    │               │    (cached    │                 │
    │               │     pub key)  │                 │
    │               │               │                 │
    │               │ 12. Check     │                 │
    │               │    session    │                 │
    │               │────────────────────────────────▶│
    │               │               │                 │
    │               │ 13. Set RLS   │                 │
    │               │    context    │                 │
    │               │──────────────▶│ (app headers)   │
```

### JWT Token Structure
```json
{
  "sub": "uuid-patient-id",
  "role": "patient",
  "scope": ["read:own_records", "write:own_vitals", "use:ai_features"],
  "device_id": "device-fingerprint",
  "iat": 1703001600,
  "exp": 1703002500,
  "iss": "health-copilot-auth",
  "jti": "unique-token-id"
}
```

### RBAC Permission Matrix

| Resource | Patient | Provider | Admin | Superadmin |
|---|:---:|:---:|:---:|:---:|
| Own health records | RW | — | — | — |
| Assigned patient records | — | R | R | RW |
| AI triage (own) | RW | — | — | — |
| Patient risk dashboard | — | R | R | RW |
| Audit logs | — | — | R | RW |
| System config | — | — | — | RW |
| User management | — | — | RW | RW |
| AI prompt templates | — | — | R | RW |

---

## Secrets Management

```
┌─────────────────────────────────────────────────────────────┐
│                  SECRETS ARCHITECTURE                         │
│                                                             │
│  ┌───────────┐     ┌────────────────────┐                  │
│  │ AWS KMS   │     │ HashiCorp Vault    │                  │
│  │           │     │                    │                  │
│  │ • Master  │     │ • DB credentials   │                  │
│  │   encrypt │     │ • API keys         │                  │
│  │   keys    │     │ • Service tokens   │                  │
│  │ • Auto    │     │ • Dynamic secrets  │                  │
│  │   rotation│     │ • Lease management │                  │
│  └─────┬─────┘     └────────┬───────────┘                  │
│        │                    │                               │
│        │    ┌───────────────┴──────────────┐                │
│        │    │   K8s External Secrets       │                │
│        │    │   Operator                   │                │
│        └───▶│                              │                │
│             │   Syncs Vault → K8s Secrets  │                │
│             │   Auto-rotation support      │                │
│             └──────────────────────────────┘                │
│                                                             │
│  Mobile App Secrets:                                        │
│  • API keys → compiled into binary (obfuscated)            │
│  • Auth tokens → iOS Keychain / Android Keystore           │
│  • Encryption keys → derived from user passphrase + device │
│  • No secrets in JS bundle (native modules only)           │
└─────────────────────────────────────────────────────────────┘
```

---

## Data Protection Architecture

### Encryption Layers
```
Data in Transit:
  Client ←→ CDN/LB:     TLS 1.3 (ECDHE, AES-256-GCM)
  LB ←→ API Gateway:    TLS 1.3 (internal cert)
  Service ←→ Service:   mTLS (Istio, auto-rotated certs)
  Service ←→ Database:  TLS + password auth

Data at Rest:
  PostgreSQL:            Transparent Data Encryption (TDE) via EBS
  Redis:                 Encrypted volumes + AUTH
  Kafka:                 TLS + SASL/SCRAM + encrypted volumes
  S3:                    SSE-S3 (AES-256) + bucket policies
  Mobile (SQLite):       SQLCipher (AES-256-CBC)
  Mobile (Keychain):     Hardware-backed (Secure Enclave / StrongBox)

Field-Level Encryption (Application Layer):
  PII Fields:            AES-256-GCM with per-tenant KEK
  Key Hierarchy:         KMS Master Key → Data Encryption Key (DEK)
  Key Rotation:          Quarterly, re-encrypt on access (lazy migration)
```

---

## Architect Review Notes — Security

### Why Defense in Depth

Healthcare data breaches cost an average of $10.93M per incident (2023 IBM report). Our five-layer security model ensures that any single layer compromise doesn't expose PHI:

1. **Network layer compromise** (e.g., MITM) → TLS + certificate pinning prevents interception
2. **API gateway bypass** → Service mesh mTLS prevents lateral movement
3. **Application bug** (e.g., IDOR) → PostgreSQL RLS prevents cross-tenant data access
4. **Database compromise** → Field-level encryption keeps PII unreadable
5. **Key compromise** → Key rotation + monitoring limits blast radius

### Compliance Cost-Benefit

| Measure | Implementation Cost | Risk Reduction | Decision |
|---|---|---|---|
| RLS | Medium (schema design) | High (eliminates data leakage class) | ✅ Must have |
| Field encryption | High (code complexity) | Medium (defense in depth) | ✅ Must have |
| Audit logging | Low (event-driven) | High (compliance requirement) | ✅ Must have |
| Break-the-glass | Medium (UI + logging) | Low (rare use case) | ✅ Must have |
| Homomorphic encryption | Very High | Medium | ❌ Deferred |
