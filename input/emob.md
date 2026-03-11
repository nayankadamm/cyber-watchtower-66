# Group Control  
**Reference Architecture – Release 1.0.0**

---

## Contents

1. #abbreviations
2. #introduction
3. #context-and-scope
   - #functional-blocks
   - #roles-and-privileges
4. #technical-solution
   - #architecture-overview
   - #detailed-view
   - #process-view
   - #cyber-security-view
   - #configuration-management
   - #deployment-strategy
5. #listing-of-related-documents
6. #addendum
7. #revisions

---

## Abbreviations

| Abbreviation | Description |
|--------------|-------------|
| ACD | Automatic Coupling Device |
| AP | Access Point |
| API | Application Programming Interface |
| CMS | Charger Monitoring System |
| CSMS | Charging Station Management System |
| CPO | Charging Point Operator |
| DBMS | Database Management System |
| DC | Direct Current |
| DHCP | Dynamic Host Configuration Protocol |
| DIN | German Institute for Standardization Registered Association |
| EV | Electric Vehicle |
| EVSE | Electric Vehicle Supply Equipment |
| GC | Group Control |
| GVL | Global Variable List |
| GB | Giga Byte |
| HMI | Human-Machine Interface |
| HTML | Hypertext Markup Language |
| HTTP(S) | Hypertext Transfer Protocol (Secured) |
| HW | Hardware |
| I/O | Input/Output |
| IEC | International Electrotechnical Commission |
| IMD | Insulation Monitoring Device |
| IP | Ingress Protection |
| JSON | JavaScript Object Notation |
| LED | Light Emitting Diode |
| MMS | Manufacturing Message Specification |
| MQTT | Message Queue Telemetry Transport |
| NTP | Network Time Protocol |
| OCPP | Open Charge Point Protocol |
| OPC | Open Platform Communications |
| PC | Personal Computer |
| PECC | Power Electronic Communication Controller |
| PE | Power Electronics |
| PEP | Power Electronics Protocol |
| PLC | Programmable Logic Controller |
| POU | Program Organization Unit |
| RAM | Random Access Memory |
| RBAC | Role-Based Access Control |
| RFID | Radio-Frequency Identification |
| RTOS | Real-Time Operating System |
| RTU | Remote Terminal Unit |
| SECC | Supply Equipment Communication Controller |
| Smart Charging | Hitachi denomination for OCPP Charging Station Management System |
| SoC | State of Charge |
| SW | Software |
| TCP | Transmission Control Protocol |
| TLS | Transport Layer Security |
| UA | Unified Architecture |
| UI | User Interface |
| UX | User Experience |
| VPN | Virtual Private Network |

---

## Introduction

Group Control consists of a set of components which allow the control and supervision of the GeM Fleet electric charging system. These components are deployed locally in the GeM Fleet hardware. The main components include PECC, CSMS, and HMI (front-end and back-end).

This document describes the reference architecture for Group Control, prepared in response to the Group Control requirements specifications [1]-[4]. It starts with an introductory description of the business and technical context, then presents the technical solution.

---

## Context and Scope

Business and system architectures of the GeM Fleet Digital solution are presented in [5] and [6]. Group Control is a crucial part of the system, acting as the local control and monitoring tool for the complete HW deployment and as the edge gateway for remote monitoring systems.

### Functional Blocks

The functional block diagram of Group Control includes core and adjacent components:

#### PECC

The PECC manages the charging infrastructure and bridges SECC and DC-DC converters. It is a PLC controller (IEC 61131). Core features include:

| Feature | Description |
|---------|-------------|
| High level control of DC-DC converters | Start, stop, set target voltage/current, control parallel assignment |
| Management of IO units | For IMD, energy meter, rectifier, converters cabinet, LV control |
| Management of LV equipment | Supervision and control, including thermal management |
| Management of dispensers | Supervision/control of contactors, temperatures, LEDs, alarms |
| Management of Panto down dispenser | Supervision, RFID identification, alarms |
| Control charging point | Control EVSE sessions: start, stop, reset, max power, alarms, cable check |
| Data aggregation and broadcast | Collect data, provide via MQTT, WebSocket server for live data |
| Control cooling unit | High level control: start, stop, monitor, limit current if needed |
| Thermal management | Control heating/ventilation of solution container |
| Integration | With CSMS via MQTT broker, API integration with Smart Charging |

#### CSMS

CSMS is the local OCPP controller (OCPP 2.0.1), controlling charging sessions in sequential/simultaneous mode. Features:

| Feature | Description |
|---------|-------------|
| Charging station and vehicle control | EVs and CSs configuration, authorization, power profiles negotiation |
| Simultaneous and sequential charging | Control charge points for sequential/simultaneous charging |
| Peak limitation | Limit total power delivered by all CSs |
| Manual control | Start/stop charges manually |
| Compatibility | CCS and Panto down charging |

#### SECC

SECC is the dispenser controller, responsible for communication between charging point and EV. Compatible with CCS and ACD (ISO 15118, DIN 70121, SAE J1772, SAE J3105). Features:

| Feature | Description |
|---------|-------------|
| Communicate with EV | Agree on protocol, manage charging sequence |
| Communicate with PECC | Share vehicle/session requirements, target values, start/stop, cable check |
| Communicate with CSMS | Vehicle authentication, power profile negotiation, energy metering, scheduling |
| Communicate with Smart Charging | Authentication, power profile, pre-conditioning, energy metering, scheduling |

#### On-premises HMI

Web-based application for monitoring, control, and configuration. Features:

| Feature | Description |
|---------|-------------|
| Site and asset monitoring | Monitor local infrastructure: status, alarms, measures |
| Site and asset control | Start/stop charging, reset faults, acknowledge alarms, reboot stations, add/remove EVs, change depot power limit |
| Site configuration | Upload, backup, update site configuration settings |

#### Local HMI

Touch screen in rectifier cabinet, web-based application for monitoring/control.

| Feature | Description |
|---------|-------------|
| Site and asset monitoring | Monitor local infrastructure: status, alarms, measures |
| Site and asset control | Start/stop charging, reset faults, reboot stations |

#### Next Generation Dispenser HMI

Touch screen in dispenser, web-based application for dispenser monitoring/control.

| Feature | Description |
|---------|-------------|
| Dispenser monitoring | Monitor status, availability, current session |
| Dispenser control | Start/stop charging sessions |

#### Support Services

Infrastructure for correct operation of HMIs, includes microservices, web servers, databases, MQTT broker.

| Feature | Description |
|---------|-------------|
| User management | Authentication and authorization |
| Web server | Serving HMI applications |
| Historization | Collection/storage of process data for analysis |
| Audit logging | Collection/storage of logs for management and audit |

#### Next Generation Dispenser Payment

Optional payment terminal for public charging market.

| Feature | Description |
|---------|-------------|
| Accept payment | Multiple payment methods |
| Monetization over networks | Integration with different payment management systems |

#### Additional Services

Optional components/services.

| Feature | Description |
|---------|-------------|
| NAS | Backup of databases and settings |
| Time Server | Local GPS time reference via NTP protocol |

### Roles and Privileges

Described in the GeM Fleet Digital roles and privileges document [7].

---

## Technical Solution

### Architecture Overview

Group Control uses a modular, microservices-based architecture, structured into layers:

- **Presentation Layer:** Web applications (Angular) for HMIs, log monitoring, and hardware interfaces.
- **Service/Application Layer:** Containerized services (Docker), including PLC Controller (Codesys), Identity Management (Keycloak), Data & Connectivity (Mosquitto MQTT, Telegraf), Support Services (REST APIs), Logging (ELK stack), CSMS/OCPP microservices (Python/.NET).
- **Platform Layer:** Third-party components (CODESYS, Docker, InfluxDB, PostgreSQL, Elasticsearch, NGINX, .NET Core, Python, Keycloak).
- **Operating System Layer:** Real-time Linux (Linux RTOS), Ubuntu for panel PCs.
- **Infrastructure Layer:** PLC edge controller (real-time Linux, Docker), industrial PCs, touch screens.

### Detailed View

#### MQTT Broker

Mosquitto MQTT Broker (Docker) manages messaging/queue needs, main communication channel for front-end applications.

#### Data Aggregation and Transformation

Telegraf collects/processes/aggregates metrics/events from MQTT broker, stores in historical database (InfluxDB).

#### Data Presentation

Grafana provides analytics/visualization, connected to historical database.

#### Historical Database

InfluxDB for time-series data, quick searches by time/date.

#### Web Server

Dockerized .NET server (NGINX) serves Angular front-end to HMI clients.

#### Microservices

Loosely coupled, distributed services for scalability and independent deployment.

#### Configuration Database

Lightweight database (PostgreSQL) for HMI setup, MQTT credentials, Keycloak RBAC.

#### System Logger

Centralized logging (Beats, Logstash, Elasticsearch, Kibana) for audit logs, monitoring, troubleshooting.

#### Identity Management

Keycloak for user federation, authentication, authorization, token-based API authentication.

#### Housekeeping

Microservice for database backups, restoration, purging, using NAS storage.

#### PECC

Programmed in CODESYS (IEC 61131), monolithic architecture with organized POUs (Program Organization Units):

- Connectivity (Modbus, WebSocket, TCP/IP, MQTT)
- Shared Memory (Global Variables Lists)
- State Machines (Main, Cooling Unit, SECC, PE, DC Coupler)
- Standard POUs (Dispenser Management, Station Data, Thermal Management, MQTT Client, Payload Processing)
- Support POUs (HMI, Data Logger)
- API POUs (REST API for PECC-CSMS/Smart Charging)
- Presentation Layer (Webvisu for service/debugging)
- Execution/prioritization via multi-core task scheduling

#### CSMS

Four microservices (OCPP, OCPP Database, CSMS, CSMS Database) for scalability and parallel development. OCPP/CSMS APIs in .NET Core, microservices in Python.

#### NG Dispenser

High-power charging dispenser (up to 500A per plug), with cooling unit and liquid-cooled cables.

#### Additional Services

- Time Server: Local/remote hardware with GPS, microservice for time sync.
- NAS: Optional network storage for backups.

#### Cloud

Interfaces with external systems (Payment Gateway, CMS) via secure protocols.

---

## Process View

### User and System Flow

Describes charging session sequence (EV, SECC, PECC, CSMS), including authorization, power profile negotiation, charging, and termination.

### Additional Use Cases

- Monitoring: Live data to RTU, SCADA, CSMS, CMS, HMIs.
- Logging: Audit and historical logs.
- User Interface: Multiple HMIs for interaction.
- Charging Station Management: OCPP exchanges, power profile optimization.

### Data Acquisition and Dissemination

- **Live Data:** Published by PECC, CSMS, SECC, aggregated by Telegraf.
- **Historical Data:** Aggregated and stored in InfluxDB, visualized via HMI.
- **System Log:** Audit logs collected from all components, visualized in Kibana.

### Operational Settings

Configurable via On-prem HMI, disseminated via REST API (CSMS) or MQTT (PECC).

---

## Cyber Security View

Security measures for Group Control components and communications:

- Dedicated firewall for boundary protection
- VPN tunneling for remote access
- Global RBAC for access control
- Docker containers for service isolation
- Secure protocols (OCPP, MQTT, HTTPS, WSS, TLS)
- Patch and backup management

#### Securing Data at Rest

- Zoning for data storage protection
- Encrypted sensitive data (pbkdf2-sha256)
- Backup/purge capability

#### Securing Data at Transit

- Secure protocols (OCPP, MQTT, HTTPS, WSS, TLS)
- API protection (dedicated ports, JWT tokens, RBAC)
- Centralized event logging

#### Boundary Protection

- L3/L7 firewall, VPN tunneling, physical protection, network segmentation

#### Authentication and Authorization

- Keycloak for strong authentication/authorization

#### Other Security Aspects

- Time synchronization (NTP)
- Centralized logging
- Secure web server and Docker practices

#### Limitations

- MODBUS: Unsecure protocol, accepted due to technical dependencies
- Payment Terminal: Direct connection to Payment Gateway via GSM

---

## Listing of Related Documents

| Ref # | Document Kind, Title | Document No |
|-------|----------------------|-------------|
| [1] | Group Control Functional Requirements Specifications | 1JNP001947-0021 |
| [2] | Group Control Technical Requirements Specifications | 1JNP001947-0020 |
| [3] | Group Control Non-Functional Requirements Specifications | 1JNP001947-0022 |
| [4] | Group Control Sourcing and Logistics Requirements Specifications | 1JNP001947-0024 |
| [5] | GeM Fleet Digital Business Architecture | 1JNP001943-0005 |
| [6] | GeM Fleet Digital System Architecture | 1JNP001943-0007 |
| [7] | GeM Fleet Digital Roles and Privileges | 1JNP001943-0009 |
| [8] | GeM Fleet Digital Bill of Material | 1JNP001943-0017 |
| [9] | Group Control Configuration Management | 1JNP001947-0052 |
| [10] | Group Control Deployment Architecture | 1JNP001947-0059 |
| [11] | Group Control Deployment Models | 1JNP001947-0060 |
| [12] | GeM Fleet Digital Cyber Security Architecture | 1JNP001943-0010 |

---

## Addendum

NA

---

## Revisions

| Rev. | Page/Chapter | Description | Date Dept./Init. |
|------|--------------|-------------|------------------|
| 01 | All | Initial document | 2023-03-30 – PGGI-GPQS/JL/SD/AG |

---

