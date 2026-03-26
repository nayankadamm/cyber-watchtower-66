# Smart Building IoT Gateway — System Architecture

## System Overview

A multi-site smart-building management platform deployed at industrial campuses.
An on-premises **Edge Gateway** consolidates sensor data from OT field devices (HVAC,
lighting, fire panels, EV chargers) and forwards telemetry to a cloud back-end while
exposing a web dashboard and mobile app to operators.

The system bridges two worlds:
- **OT side** — Modbus RTU/TCP sensors, BACnet HVAC controllers, PROFINET PLCs, CAN-Bus
  fire panels, Zigbee lighting mesh, BLE asset trackers
- **IT side** — AWS IoT Core (MQTT), REST/WebSocket management API, OCPP 1.6 EV
  charging protocol, 4G/LTE WAN fallback, on-site Ethernet LAN

---

## Components

### Edge Gateway (Primary)
The ruggedised Linux (ARM64) gateway running on-premises at each building.
- Exposes a local REST management API over Ethernet (port 8443, mTLS)
- Runs a Modbus TCP master polling 120+ field sensors every 30 s
- Runs BACnet/IP client talking to HVAC AHU controllers
- Runs PROFINET I/O controller connected to main distribution PLC
- Bridges Zigbee coordinator (CC2652R chip, USB dongle) for lighting mesh
- Bridges Bluetooth LE scanner for BLE asset-tag telemetry
- Connects to 4G/LTE modem (M.2 module) for WAN fallback
- Forwards compressed telemetry to AWS IoT Core via MQTT over TLS 8883
- Exposes OCPP 1.6J WebSocket server (port 9000) for on-site EV chargers
- Has RS-232 serial port used by legacy fire-alarm panel (ASCII protocol)
- Has two USB-A ports (one used by Zigbee dongle, one exposed for maintenance)

### Modbus Field Bus Bridge
Dedicated sub-module inside Edge Gateway that polls Modbus RTU devices over RS-485
and Modbus TCP devices on the building LAN.
- RS-485 half-duplex bus, 32 devices, no authentication
- Modbus TCP over port 502, no authentication, no encryption
- Sensors: temperature, humidity, power meters, chillers, air-handling units

### BACnet Controller Interface
Interacts with BACnet/IP (UDP 47808) HVAC AHU controllers on the building LAN.
- BACnet/IP client, reads Present-Value and writes Setpoint objects
- No TLS, no authentication (standard BACnet/IP field behaviour)
- Communicates with 8 AHU controllers managing HVAC zones

### PROFINET PLC Interface
PROFINET I/O controller connected to the Siemens S7-1500 distribution PLC over
dedicated industrial Ethernet VLAN.
- PROFINET real-time cyclic exchange (frame class RT_CLASS_1, cycle 10 ms)
- Controls and monitors main electrical switchgear, pumps, conveyor interlocks
- No encryption in PROFINET RT layer

### Zigbee Lighting Mesh Coordinator
USB-attached Zigbee coordinator that manages a mesh of 400+ Zigbee 3.0 lighting
and occupancy sensor nodes throughout the building floor plates.
- ZigBee 3.0 (IEEE 802.15.4, 2.4 GHz)
- Network-layer encryption (AES-128), link key distributed during commissioning
- Occupancy, lux, and DALI dimming commands

### BLE Asset Tracker Scanner
Bluetooth Low Energy scanner collecting advertisement packets from 200+ BLE 5.0
asset tags (tools, equipment, trolleys).
- Passive scanning only — no pairing, no bond
- RSSI-based location estimation, tag ID and telemetry in advertisement payload
- Tags communicate on 3 BLE advertising channels, no application-layer auth

### 4G/LTE WAN Module
Sierra Wireless RV55 M.2 modem providing WAN connectivity fallback when fibre link
goes down.
- Band 3/7/20 LTE-A, SIM-locked to corporate APN
- IPsec IKEv2 tunnel to corporate DMZ concentrator
- Gateway uses this path for all cloud egress during primary WAN outage

### Cloud Management Backend
AWS-hosted microservices managing multi-site telemetry, alarming, reporting, and
remote configuration.
- AWS IoT Core: MQTT broker, receives telemetry on topic `bldg/{site_id}/telemetry`
- AWS API Gateway + Lambda: REST API exposed to dashboard and mobile app (HTTPS 443)
- AWS DynamoDB: time-series sensor records
- AWS S3: daily telemetry snapshots and audit log archives
- AWS Cognito: user authentication (OAuth 2.0 PKCE)
- No direct inbound network path to on-premises Edge Gateway

### Web Dashboard (SPA)
React single-page application delivered via CloudFront CDN.
- Communicates with Cloud REST API over HTTPS
- Receives live sensor updates via WebSocket (AWS API Gateway WebSocket API)
- OAuth 2.0 PKCE login via Cognito hosted UI
- Role-based views: Operator, Supervisor, Admin

### Mobile App (iOS/Android)
React Native mobile application for maintenance technicians.
- Same REST API and WebSocket paths as Web Dashboard
- BLE direct-connect mode: technician phone can connect directly to a field device
  for commissioning via BLE GATT (local network, no cloud involvement)
- Push notifications via APNs/FCM

### OCPP EV Charging Gateway
Sub-process on Edge Gateway acting as OCPP 1.6J Central System.
- Listens on WebSocket port 9000 (no TLS configured — field charger limitation)
- Manages up to 24 on-site EV chargers (OCPP 1.6J, whitelist-based auth)
- Charger RFID card tokens stored locally in SQLite; syncs to Cloud Backend hourly
- Accepts remote Start/Stop, Smart Charging (SetChargingProfile) from Cloud Backend

### Local Admin Terminal
Hardened laptop used by on-site maintenance engineers.
- Plugs into Edge Gateway USB-A maintenance port for serial console access
- Connects to local REST management API (Ethernet, mTLS client certificate)
- Runs proprietary commissioning tool (Windows, no code signing enforcement)

---

## Data Storage and Persistence Layer

### Edge Gateway — Local SQLite Database
- **Technology**: SQLite 3.45 (file: `/var/lib/apmp/edge.db`)
- **Location**: On-premises Edge Gateway (eMMC flash storage)
- **Data stored**:
  - OCPP 1.6J RFID card whitelist (card UID, expiry, allowed charge limit)
  - Buffered telemetry rows when cloud MQTT link is unavailable (ring-buffer, max 72 h)
  - Edge configuration snapshot (Modbus poll schedule, BACnet device registry, Zigbee channel config)
  - Local audit trail of commands applied (last 30 days)
- **Security**: File is world-readable on the filesystem (no encryption at rest); no WAL-mode integrity protection; no row-level access control
- **Backup**: No automated backup — data loss on hardware failure; OCPP whitelist re-synced from Cloud Backend on reconnect
- **Known gap**: Database file not integrity-protected; attacker with shell access can modify RFID whitelist or purge telemetry buffer without detection

### Edge Gateway — In-Memory Time-Series Buffer (Ring Buffer)
- **Technology**: Shared-memory ring buffer (C struct, mmap'd file `/dev/shm/tsbuf`)
- **Capacity**: 10 000 normalised sensor samples (≈ 5 min at 30 s poll interval)
- **Purpose**: Decouple field protocol polling from MQTT publish; absorb MQTT transient disconnections
- **Security**: No access control beyond Linux DAC (owned by `edged` service user); no encryption; contents lost on process restart

### Cloud Backend — AWS DynamoDB (Telemetry & Alarms)
- **Technology**: AWS DynamoDB (on-demand capacity), eu-west-1, point-in-time recovery enabled
- **Tables**:
  - `SensorReadings` — partition key: `site_id#device_id`, sort key: `timestamp`; TTL: 90 days hot
  - `AlarmEvents` — partition key: `site_id`, sort key: `alarm_id`; no TTL (retained indefinitely)
  - `OcppSessions` — partition key: `site_id#charger_id`, sort key: `session_start`; TTL: 2 years
- **Encryption**: AWS-managed KMS key (SSE-DynamoDB); not customer-managed
- **Access**: IAM role per Lambda function; no wildcard resource policies
- **Backup**: PITR enabled (35-day recovery window); no cross-region replication

### Cloud Backend — AWS DynamoDB (Device Registry & Configuration)
- **Technology**: AWS DynamoDB (provisioned, 100 RCU / 50 WCU)
- **Tables**:
  - `DeviceRegistry` — Edge Gateway metadata, firmware version, last-seen timestamp, site GeoJSON
  - `RemoteCommandQueue` — pending remote config commands awaiting acknowledgement from Edge Gateway
- **Encryption**: Customer-managed KMS key (CMK, annual rotation)
- **Access**: Cloud Management Lambda + MQTT rule action only

### Cloud Backend — AWS S3 (Cold Telemetry Archive & Audit Logs)
- **Technology**: AWS S3, eu-west-1; versioning enabled
- **Buckets**:
  - `smb-telemetry-cold` — DynamoDB telemetry exported via AWS Data Firehose after 90-day TTL; Parquet format; lifecycle to S3 Glacier after 1 year; SSE-KMS (CMK)
  - `smb-audit-logs` — MQTT delivery receipts, config change audit trail, OCPP session exports; S3 Object Lock (WORM, 7-year compliance mode); SSE-KMS
  - `smb-firmware-ota` — Edge Gateway OTA packages (signed); versioned; public ACL blocked; VPC endpoint only
- **Access**: `smb-audit-logs` — append-only IAM policy for Cloud Backend Lambda; no `s3:DeleteObject` granted to any principal
- **Known gap**: `smb-telemetry-cold` bucket ACL not reviewed since initial deployment; no bucket policy preventing cross-account reads

### Cloud Backend — AWS RDS PostgreSQL (User & Site Management)
- **Technology**: PostgreSQL 15.6, RDS Multi-AZ, db.m6g.large, eu-west-1; automated minor version upgrades enabled
- **Schemas**:
  - `users` — operator/admin accounts (hashed passwords via bcrypt, MFA TOTP seeds), role assignments
  - `sites` — building site records, floor plans (GeoJSON), asset inventory
  - `notifications` — alert subscription rules, PagerDuty/email routing config
- **Encryption**: Storage encrypted (AES-256, AWS KMS CMK); TLS in transit enforced via `rds.force_ssl=1`
- **Access**: Application credentials stored in AWS Secrets Manager; IAM database authentication enabled but not enforced for all service accounts
- **Backup**: Automated daily snapshots, 35-day retention; manual snapshot before schema migrations; no cross-region replica
- **Known gap**: Two legacy service accounts still use static password auth instead of IAM authentication

### Cloud Backend — AWS ElastiCache Redis (Session & Rate-Limit State)
- **Technology**: Redis 7.2.4, ElastiCache cluster mode disabled (single primary + 2 replicas), TLS in-transit, encryption at rest (AWS-managed key)
- **Data stored**:
  - Web dashboard session tokens (JWT, 8 h TTL)
  - API rate-limit counters per `(user_id, endpoint)` (sliding window, 60 s TTL)
  - OCPP whitelist sync status flags
- **Security**: Redis AUTH password required; no TLS client certificates; password stored in Secrets Manager
- **Known gap**: Redis AUTH password has not been rotated in 18 months; cluster not enrolled in automatic secret rotation

### Edge Gateway — Zigbee Network Key Store (Filesystem)
- **Technology**: Plain JSON file at `/etc/zigbee/network_keys.json`
- **Data stored**: Zigbee 3.0 network key (AES-128), trust centre link keys for commissioned devices
- **Security**: File permissions `0600`, owned by `zigbeed`; no encryption at rest — key material stored in plaintext; no HSM
- **Known gap**: If an attacker obtains a shell on Edge Gateway, all Zigbee traffic can be decrypted retroactively

---

## Network Topology & Trust Boundaries

### Internet / Cloud Tier
- Cloud Management Backend
- CloudFront CDN (Web Dashboard delivery)
- AWS Cognito (IdP)

### Corporate WAN
- IPsec tunnel between 4G module and corporate DMZ
- Site-to-site MPLS between buildings and HQ

### Building LAN (IT VLAN 10)
- Edge Gateway (primary Ethernet NIC)
- Local Admin Terminal
- OCPP WebSocket (port 9000) — accessible on this VLAN

### Building OT Network (OT VLAN 20 — air-gapped from VLAN 10 via L3 firewall rule)
- Modbus TCP devices (port 502)
- BACnet/IP devices (UDP 47808)
- PROFINET VLAN (dedicated switch)

### Wireless OT
- Zigbee mesh (2.4 GHz, AES-128 network key)
- BLE advertisement scan (passive, 2.4 GHz)

### Physical / Console
- USB maintenance port on Edge Gateway
- RS-232 port connected to fire-alarm panel

---

## Data Flows

### Sensor Telemetry (happy path)
1. Modbus RTU/TCP sensors → Edge Gateway Modbus Bridge → normalised JSON in memory
2. BACnet AHUs → Edge Gateway BACnet client → normalised JSON
3. PROFINET PLC → Edge Gateway PROFINET controller → I/O state in memory
4. Zigbee occupancy nodes → Zigbee coordinator USB dongle → Edge Gateway → JSON
5. BLE asset tags → BLE scanner → Edge Gateway → JSON
6. Edge Gateway aggregates → compresses → publishes to AWS IoT Core (MQTT/TLS 8883)
7. AWS IoT Core → DynamoDB (telemetry table)
8. Web Dashboard polls REST API → Lambda → DynamoDB read

### EV Charging Session
1. Driver presents RFID at charger
2. Charger → OCPP WebSocket (port 9000, no TLS) → Edge Gateway OCPP sub-process
3. Edge Gateway authorises against local SQLite whitelist
4. Edge Gateway sends OCPP RemoteStart to charger
5. Session metering records forwarded to Cloud Backend REST API hourly

### Remote Configuration Change
1. Supervisor logs in via Web Dashboard (OAuth2 PKCE)
2. REST API call to Cloud Backend → Job queued in DynamoDB
3. Cloud Backend → MQTT publish on command topic `bldg/{site_id}/cmd`
4. Edge Gateway receives command → applies config → ACKs via telemetry topic

### Emergency Maintenance
1. Technician patches USB cable from Local Admin Terminal to Edge Gateway maintenance port
2. Serial console login (root shell, password auth only)
3. Commissioning tool connects to local REST API (mTLS, port 8443)
4. For field device commissioning: phone BLE GATT connects to device directly

---

## Security Controls

- mTLS client certificates for Edge Gateway ↔ Cloud MQTT and local REST API
- AWS Cognito + OAuth2 PKCE for web/mobile user authentication
- RBAC in Cloud Backend (Operator / Supervisor / Admin)
- S3 audit log immutability (Object Lock, WORM)
- IPsec IKEv2 on 4G WAN fallback tunnel
- OT VLAN isolation (Modbus, BACnet, PROFINET segregated from IT LAN)
- Zigbee AES-128 network layer encryption
- OCPP charger RFID whitelist (local SQLite)

## Known Gaps / Accepted Risks

- Modbus TCP and BACnet/IP carry no authentication (standard fieldbus behaviour)
- OCPP WebSocket runs without TLS due to charger firmware limitation
- RS-232 fire-panel serial link uses no authentication
- BLE asset tags are passively scanned — no pairing/bond, tag data not encrypted
- USB maintenance port has no physical lock; relies on physical access controls
- Local SQLite OCPP whitelist not integrity-protected at rest
- PROFINET RT layer has no encryption
