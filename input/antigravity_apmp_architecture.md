# Antigravity Propulsion Management Platform (APMP)
**Architecture Reference Document — v1.0.0**
**Classification: CONFIDENTIAL**

---

## System Overview

The Antigravity Propulsion Management Platform (APMP) is a cloud-native, safety-critical distributed system that monitors, configures, and controls a fleet of antigravity propulsion units deployed across urban transit corridors. It integrates real-time telemetry ingestion, fleet command & control, passenger identity management, an AI-driven anomaly detector, and a regulatory reporting pipeline.

The platform handles:
- Live propulsion field strength commands (safety-critical, sub-10 ms latency)
- Passenger biometric boarding/alighting events
- High-voltage capacitor bank telemetry (10 000 readings/sec/unit)
- Remote firmware update distribution across 3 000+ propulsion units
- Regulatory black-box audit logs mandated by the Aviation Transport Authority (ATA)

**Deployment domain:** Hybrid — edge nodes on transit vehicles + central cloud (AWS eu-west-1)

**Applicable compliance:** IEC 62443, DO-178C, GDPR, EU AI Act (Article 6 high-risk), ISO 27001

---

## Stakeholders and Roles

| Role | Privileges |
|---|---|
| Fleet Operator | Read telemetry, send throttle/brake commands |
| Maintenance Engineer | Firmware upload, diagnostic mode, override safety limits (MFA required) |
| Passenger | Board/alight, view estimated arrival, personal data opt-out |
| Regulatory Auditor | Read-only access to ATA black-box logs |
| AI Safety Monitor | Automated — anomaly alerts, emergency stop signals |
| System Administrator | Full platform admin, key rotation, user provisioning |

---

## Components

### External / Public Zone (Trust Zone: PUBLIC)

**Passenger Mobile App (iOS / Android)**
- Technology: React Native + Expo, TLS 1.3
- Communicates with: Passenger API Gateway (HTTPS/REST)
- Data handled: Passenger identity (name, biometric hash, travel history), boarding QR codes
- Notable: App does NOT store raw biometrics — only a HMAC-SHA256 hash persisted on-device

**Fleet Command Web Console**
- Technology: React SPA, served via CloudFront CDN
- Communicates with: Operator API Gateway (HTTPS/REST, WebSocket for live telemetry)
- Users: Fleet operators, maintenance engineers (role-based views)
- Authentication: OAuth 2.0 with GitHub Copilot-backed IdP, MFA enforced for maintenance role
- Data handled: Propulsion commands, unit configuration, firmware packages

**Regulatory Portal**
- Technology: Vue 3 SPA
- Communicates with: Audit API (HTTPS, mTLS with ATA CA-signed certificate)
- Users: External ATA auditors (read-only)
- Data handled: Digitally-signed black-box records, flight telemetry archives

---

### API & Gateway Layer (Trust Zone: DMZ)

**Passenger API Gateway**
- Technology: Kong 3.x, running in EKS
- Protocols: HTTPS (TLS 1.3), rate-limited to 200 req/sec/passenger
- Plugins: JWT validation, IP allowlist, bot-detection (CAPTCHA for anomalous patterns)
- Upstream: Passenger Identity Service, Boarding Event Service
- Exposes: `/v1/boarding`, `/v1/arrival-estimate`, `/v1/profile`, `/v1/telemetry/subscribe`

**Operator API Gateway**
- Technology: Kong 3.x
- Protocols: HTTPS, WebSocket (WSS), gRPC-Web
- Plugins: OAuth2 introspection, RBAC enforcement, audit logging
- Upstream: Fleet Command Service, Telemetry Query Service, Firmware Service
- Exposes: `/v1/fleet/*`, `/v1/telemetry/*`, `/v1/firmware/*`, `/v1/config/*`

**Audit API**
- Technology: FastAPI (Python 3.12), NGINX reverse proxy
- Authentication: mTLS — only ATA-issued client certificates accepted
- Upstream: ATA Audit Log Store
- Exposes: `/v1/audit/logs` (paginated, signed), `/v1/audit/verify` (signature check)

---

### Core Services (Trust Zone: INTERNAL)

**Passenger Identity Service**
- Technology: Go 1.22 + PostgreSQL 16 (dedicated schema `passengers`)
- Responsibilities: Passenger registration, biometric hash storage, GDPR data-subject request handling (erasure, portability)
- Data handled: PII — name, email, phone, biometric hash (SHA-256 of fingerprint minutiae), travel history
- Security controls: Data at rest encrypted (AES-256, AWS KMS), row-level security in PostgreSQL
- External calls: HMAC signature verification against on-device hash; no raw biometric transmitted

**Boarding Event Service**
- Technology: Node.js 22 + Redis 7 (boarding state cache)
- Responsibilities: Validate boarding QR codes, emit `BoardingEvent` to Kafka, update occupancy counter
- Data handled: QR codes (short-lived tokens, 90 sec TTL), boarding timestamps, unit ID
- Trust boundary interaction: Receives from PUBLIC zone (Passenger App via Gateway)

**Fleet Command Service**
- Technology: Rust (Actix-web), stateless
- Responsibilities: Validate and forward propulsion commands; enforce safety interlock (cannot exceed rated field-strength); sign commands with ECDSA P-256 before forwarding
- Data handled: Throttle %, brake intensity, safety override codes (highly sensitive)
- Critical: Commands forwarded to Edge Command Relay over gRPC/mTLS; latency SLO < 5 ms

**Telemetry Ingestion Service**
- Technology: Apache Flink 1.19 + Kafka
- Responsibilities: Ingest raw telemetry streams from 3 000+ edge units, normalize, detect out-of-range values, route anomalies to AI Safety Monitor
- Data handled: Field strength (kV/m), capacitor voltage, temperature (°C), unit GPS coordinates
- Throughput: 10 000 msg/sec sustained, 50 000 msg/sec burst
- No PII — telemetry is anonymous by unit ID

**Telemetry Query Service**
- Technology: Python (FastAPI) + ClickHouse (columnar DB)
- Responsibilities: Serve historical and live telemetry to Fleet Command Web Console
- Data handled: Aggregated telemetry metrics, unit health scores

**AI Safety Monitor**
- Technology: Python (FastAPI + PyTorch), NVIDIA A10G GPU inference
- Responsibilities: Real-time anomaly detection on telemetry windows; trigger emergency stop signal to Fleet Command Service if confidence > 0.97
- Model: Transformer-based time-series classifier (DO-178C DAL-B qualified)
- Data handled: Last 60 sec telemetry window per unit; no PII
- Outputs: `AnomalySignal` protobuf published to Kafka topic `safety.alerts`
- EU AI Act: Registered as high-risk AI system; explainability log required per inference

**Firmware Service**
- Technology: Go 1.22 + AWS S3 (firmware packages) + PostgreSQL (firmware manifest DB)
- Responsibilities: Store, version, and distribute firmware OTA to edge units; delta diff compression
- Security: Firmware packages signed with RSA-4096 private key (HSM-backed, AWS CloudHSM); edge units verify signature before flashing
- Data handled: Firmware binaries (up to 50 MB), version manifests, deployment schedules

**ATA Audit Log Store**
- Technology: AWS QLDB (quantum-ledger — immutable, cryptographically verifiable)
- Responsibilities: Append-only audit trail of all safety-critical events; ATA regulatory export
- Data handled: Command issuance (who, what, when), firmware deployments, AI alert events, safety override usage
- Access: Write-only from Fleet Command Service and AI Safety Monitor; read-only from Audit API

---

### Edge Layer (Trust Zone: EDGE — partially trusted)

**Edge Command Relay**
- Technology: Embedded Linux (Yocto), C++ daemon, CAN bus interface
- Deployment: One per propulsion unit (vehicle-mounted hardware)
- Responsibilities: Receive ECDSA-signed commands from Fleet Command Service; validate signature; apply throttle/brake via CAN bus; report telemetry back via MQTT over LTE-M
- Trust level: PARTIALLY TRUSTED — physical access risk, tamper-evident hardware
- Communication: gRPC/mTLS inbound (from Fleet Command Service), MQTT outbound (to Telemetry Ingestion Service)
- Data handled: Signed command payloads, raw sensor readings, unit firmware (received via Firmware Service)

---

### Data Layer (Trust Zone: INTERNAL)

**Primary Relational DB (PostgreSQL)**
- Technology: PostgreSQL 16, Multi-AZ RDS, encrypted at rest (AES-256)
- Schemas: `passengers`, `firmware_manifest`, `fleet_config`
- Access: Direct access restricted to owning services only (security group rules)
- Backup: Daily snapshots, 35-day retention, replicated to eu-central-1

**ClickHouse Cluster**
- Technology: ClickHouse 24.x, 3-shard / 2-replica
- Purpose: Long-term telemetry storage (90-day hot, 2-year cold via S3)
- Access: Internal only, no public endpoint

**Redis Cluster**
- Technology: Redis 7.2, ElastiCache (6 nodes), TLS in-transit
- Purpose: Session cache, boarding state, rate-limit counters
- Data: Session tokens (15 min TTL), boarding QR state, operator session JWTs

**Kafka Cluster**
- Technology: Confluent Kafka 7.5, 3-broker, SASL/SCRAM + TLS
- Topics: `telemetry.raw`, `telemetry.anomalies`, `safety.alerts`, `boarding.events`, `audit.events`
- Retention: `telemetry.raw` — 24 h; `safety.alerts` — 30 days; `audit.events` — 7 years (regulatory)

**AWS S3 (Firmware & Archives)**
- Buckets: `apmp-firmware-packages` (versioned, SSE-KMS), `apmp-telemetry-cold` (lifecycle to Glacier after 90 days)
- Access: VPC endpoint only; no public ACLs

---

### Infrastructure / Platform (Trust Zone: PLATFORM)

**Kubernetes (EKS) — eu-west-1**
- Version: 1.30
- Node groups: General (m6i.2xlarge), GPU (g5.xlarge for AI Safety Monitor), Edge-relay (for Telemetry Ingestion)
- Service mesh: Istio 1.21 (mTLS between all pods, PeerAuthentication STRICT mode)
- Secrets: AWS Secrets Manager + External Secrets Operator; no secrets in ConfigMaps

**AWS CloudHSM**
- Purpose: HSM-backed private key storage for firmware signing (RSA-4096) and command signing (ECDSA P-256)
- Access: Only Firmware Service and Fleet Command Service can invoke via PKCS#11

**Identity Provider (IdP)**
- Technology: Keycloak 24 (self-hosted on EKS)
- Protocols: OAuth 2.0 PKCE, OIDC
- MFA: TOTP mandatory for maintenance engineer and admin roles
- SAML federation to corporate HR directory

**Monitoring & Observability**
- Technology: Prometheus → Thanos, Grafana, Jaeger, OpenTelemetry Collector
- Alerting: PagerDuty integration for P0/P1 alerts
- Sensitive: Traces must NOT contain PII — enforced via OTel attribute filter processor

---

## Interfaces and Data Flows

### Boarding Flow
1. Passenger App → (HTTPS/TLS 1.3) → Passenger API Gateway → Boarding Event Service
2. Boarding Event Service validates QR code (Redis lookup), emits `BoardingEvent` to Kafka topic `boarding.events`
3. Kafka `boarding.events` → Passenger Identity Service (occupancy update, boarding history)
4. Boarding Event Service → Passenger API Gateway → Passenger App (200 OK / boarding confirmed)

### Propulsion Command Flow (safety-critical)
1. Fleet Operator → Fleet Command Web Console → (WSS/TLS) → Operator API Gateway
2. Operator API Gateway validates OAuth2 token, checks RBAC → Fleet Command Service
3. Fleet Command Service enforces safety interlock, signs command (ECDSA P-256, CloudHSM), publishes to `audit.events` Kafka
4. Fleet Command Service → (gRPC/mTLS) → Edge Command Relay (< 5 ms SLO)
5. Edge Command Relay validates ECDSA signature, applies command via CAN bus
6. Edge Command Relay → (MQTT/LTE-M) → Telemetry Ingestion Service (acknowledgement + sensor update)

### Anomaly Detection Flow
1. Edge Command Relay → (MQTT) → Telemetry Ingestion Service → Kafka `telemetry.raw`
2. Telemetry Ingestion Service (Flink) → normalizes → ClickHouse (storage) + AI Safety Monitor input topic
3. AI Safety Monitor consumes 60-sec telemetry window → runs inference → if anomaly, publishes `AnomalySignal` to `safety.alerts`
4. Fleet Command Service subscribes to `safety.alerts` → triggers emergency stop → Edge Command Relay (gRPC)
5. AnomalySignal → `audit.events` → ATA Audit Log Store (QLDB)

### Firmware OTA Update Flow
1. Maintenance Engineer (MFA) → Fleet Command Web Console → Operator API Gateway → Firmware Service
2. Firmware Service signs package (RSA-4096, CloudHSM), stores in S3 `apmp-firmware-packages`
3. Firmware Service schedules deployment, writes manifest to PostgreSQL
4. Edge Command Relay polls Firmware Service (HTTPS, mutual TLS) — pulls firmware delta
5. Edge Command Relay verifies RSA-4096 signature; on failure, rejects and raises alert
6. Deployment status → `audit.events` → ATA Audit Log Store

### Regulatory Audit Flow
1. ATA Auditor → Regulatory Portal → (mTLS, ATA CA cert) → Audit API
2. Audit API → ATA Audit Log Store (QLDB) → returns paginated, signed records
3. Auditor can call `/v1/audit/verify` to cryptographically verify record integrity

---

## Security Controls Summary

| Control | Implementation |
|---|---|
| Transport encryption | TLS 1.3 everywhere; mTLS on all internal gRPC; MQTT over TLS |
| Authentication | OAuth 2.0 PKCE + OIDC (operators); mTLS (ATA auditor); JWT (passengers) |
| MFA | Mandatory for maintenance engineer + admin (TOTP via Keycloak) |
| Secrets management | AWS Secrets Manager + External Secrets Operator; no secrets in env vars |
| Key storage | AWS CloudHSM for signing keys; AWS KMS for data encryption keys |
| Code signing | Firmware: RSA-4096 (HSM); Commands: ECDSA P-256 (HSM) |
| Data encryption at rest | AES-256 + AWS KMS for PostgreSQL, S3, Redis (at-rest) |
| Immutable audit log | AWS QLDB — cryptographically verifiable, append-only |
| Network segmentation | VPC subnets: public, DMZ, internal, edge; security group least-privilege |
| Container security | Istio STRICT mTLS; no privileged pods; read-only root filesystems |
| AI safety | DO-178C DAL-B qualification; EU AI Act explainability log; confidence threshold gate |
| GDPR | Biometric hash only (no raw biometrics); right-to-erasure implemented; data minimisation |
| Physical tamper | Tamper-evident hardware on Edge Command Relay; secure boot |

---

## Known Risks and Open Items

1. **MQTT broker (Telemetry Ingestion Service)** — currently using username/password SASL; migration to mutual TLS planned for Q3 2026
2. **Edge Command Relay** — firmware update window requires CAN bus to be momentarily offline; potential DoS window (~8 sec)
3. **AI Safety Monitor** — explainability log size unbounded in current design; storage quota not enforced
4. **Passenger API Gateway** — bot-detection CAPTCHA not yet integrated; currently rate-limit only
5. **CloudFront CDN** — WAF rule set not reviewed since 2024; scheduled review Q2 2026

---

## Trust Boundary Summary

| Boundary | From | To | Risk |
|---|---|---|---|
| PUBLIC → DMZ | Passenger App, Fleet Console | API Gateways | High — internet-facing, unauthenticated requests possible |
| DMZ → INTERNAL | API Gateways | Core Services | Medium — authenticated but gateway could be compromised |
| INTERNAL → EDGE | Fleet Command Service | Edge Command Relay | High — LTE-M network, physical tamper risk |
| INTERNAL → PLATFORM | Services | Kafka, DBs, KMS | Low — VPC internal, security groups |
| EXTERNAL → PLATFORM | ATA Auditor | Audit API | Medium — external party, mTLS enforced |
