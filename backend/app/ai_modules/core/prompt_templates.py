"""
prompt_templates.py — Parameterised prompt templates for each LangGraph node.

Design principles:
  - Templates are pure data (strings + placeholder names).
  - `PromptTemplate.render(**kwargs)` fills in placeholders safely.
  - Every template ends with an explicit JSON-schema instruction so the LLM
    knows exactly the output structure expected.
  - Templates include RAG context injection slots (`{rag_context}`) that the
    retrieve_rag_context node fills in; they degrade gracefully to empty string.
  - All templates are cybersecurity-domain specific and reference STRIDE,
    MITRE ATT&CK, CWE, and NIST frameworks.
"""

from __future__ import annotations

import string
from typing import Any, Dict

# ─────────────────────────────────────────────────────────────────────────────
# Template engine
# ─────────────────────────────────────────────────────────────────────────────


class PromptTemplate:
    """
    Lightweight prompt template with named placeholders.

    Usage::

        t = PromptTemplate("Hello, {name}!")
        t.render(name="world")  # -> "Hello, world!"

    Missing keys raise KeyError.  Use `render_safe` to silently skip missing.
    """

    def __init__(self, template: str) -> None:
        self._template = template

    def render(self, **kwargs: Any) -> str:
        return self._template.format_map(kwargs)

    def render_safe(self, **kwargs: Any) -> str:
        """Like render() but leaves unresolved placeholders as empty string."""

        class _DefaultDict(dict):
            def __missing__(self, key: str) -> str:
                return ""

        return string.Formatter().vformat(self._template, args=(), kwargs=_DefaultDict(kwargs))

    def __repr__(self) -> str:
        return f"PromptTemplate(len={len(self._template)})"


# ─────────────────────────────────────────────────────────────────────────────
# 1. Parse architecture → structured JSON
# ─────────────────────────────────────────────────────────────────────────────

PARSE_ARCHITECTURE_PROMPT = PromptTemplate(
    """\
You are a senior security architect.  Your task is to parse the architecture \
description below and produce a structured JSON representation.

{domain_context}{compliance_context}

## ARCHITECTURE TEXT
```
{architecture_text}
```

## OUTPUT REQUIREMENTS

Return ONLY a single valid JSON object (no explanations, no markdown fences) \
matching this exact schema:

{{
  "components": [
    {{
      "name": "<string — unique, human-readable>",
      "type": "<one of: Service|Database|Gateway|External|User|Queue|Cache|Storage|LoadBalancer|CDN|Auth|Scheduler|Monitor|CI/CD|Unknown>",
      "description": "<role and responsibility>",
      "technology": "<specific tech/version if mentioned, else empty string>",
      "trust_zone": "<trust boundary label e.g. Internet|DMZ|Internal|Data Tier|CI/CD Pipeline>",
      "data_classification": "<one of: Public|Internal|Confidential|Restricted|Secret>",
      "metadata": {{}}
    }}
  ],
  "interfaces": [
    {{
      "source_component": "<exact component name from components list>",
      "target_component": "<exact component name from components list>",
      "protocol": "<e.g. HTTPS|gRPC|AMQP|TCP|WebSocket|SQL>",
      "port": <integer or null>,
      "data_types": ["<e.g. UserCredentials|OrderPayload|HealthCheck>"],
      "authentication_method": "<e.g. JWT|mTLS|API Key|Basic Auth|None>",
      "encryption": <true|false>,
      "description": "<brief description of the data flow>"
    }}
  ],
  "trust_boundaries": ["<boundary names present in the architecture>"],
  "external_dependencies": ["<third-party services, APIs, or external systems>"],
  "external_access_vectors": [
    {{
      "component": "<component name that owns this interface>",
      "interface_type": "<Ethernet|WiFi|Bluetooth|USB|Serial|GSM-LTE|REST-API|WebSocket|MQTT|OCPP|Modbus|OPC-UA|BACnet|CAN-Bus|PROFINET|ZigBee|NFC|OTA-Update|Cloud-API|Payment-Gateway|VPN>",
      "protocol": "<specific protocol, e.g. HTTPS, Modbus-TCP, MQTT-over-TLS>",
      "port": <integer or null>,
      "direction": "<Inbound|Outbound|Bidirectional>",
      "authenticated": <true|false>,
      "encrypted": <true|false>,
      "exposed_to": "<Internet|Partner-Network|Local-LAN|Field-Devices|Physical-Access|Cloud>",
      "description": "<what is accessible / transmitted via this interface>"
    }}
  ],
  "summary": "<2-3 sentence description of the overall system purpose and key security properties>"
}}

RULES:
- Include ALL components visible in the architecture (do not omit any).
- Include ALL data flows (directed edges).  If a flow is bidirectional, add two interface entries.
- Use the EXACT component names from the components list when referencing source/target.
- Infer trust_zone from context (e.g. public-facing = Internet, behind load balancer = Internal).
- Infer data_classification from the data described (credentials → Confidential, public content → Internal).
- Do NOT add components or flows not present in the architecture.
- For external_access_vectors: identify ALL physical ports (USB, RS-232, Ethernet), wireless radios (WiFi, Bluetooth, Zigbee, GSM/LTE), industrial fieldbus interfaces (Modbus, OPC-UA, BACnet, CAN, PROFINET), application-layer APIs (REST, WebSocket, MQTT, OCPP) and cloud/payment integrations that touch the outside world. Each entry MUST name the specific component that exposes it.
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 2. Analyse a single component
# ─────────────────────────────────────────────────────────────────────────────

ANALYZE_COMPONENT_PROMPT = PromptTemplate(
    """\
You are an expert cybersecurity threat modeler.  Perform a comprehensive \
security analysis of the following architecture component.

## TARGET COMPONENT
Name:             {component_name}
Type:             {component_type}
Description:      {component_description}
Technology:       {component_technology}
Trust Zone:       {component_trust_zone}
Data handled:     {component_data_classification}

## CONNECTED INTERFACES
{interfaces_text}

## ARCHITECTURE CONTEXT (for reference only — do NOT analyse other components here)
{architecture_summary}

## DOMAIN & COMPLIANCE
{domain_context}
{compliance_context}

## RELEVANT SECURITY KNOWLEDGE (from knowledge base)
{rag_context}

## TASK

Return ONLY a single valid JSON object matching this schema:

{{
  "component": {{
    "name": "{component_name}",
    "type": "{component_type}",
    "description": "{component_description}",
    "technology": "{component_technology}",
    "trust_zone": "{component_trust_zone}",
    "data_classification": "{component_data_classification}"
  }},
  "assets": [
    {{
      "name": "<specific asset name>",
      "type": "<Data|System|Person|Intangible>",
      "owner_component": "{component_name}",
      "sensitivity": "<Public|Internal|Confidential|Restricted|Secret>",
      "description": "<what this asset is and why it matters>"
    }}
  ],
  "attack_surfaces": [
    {{
      "component": "{component_name}",
      "surface_type": "<NetworkEndpoint|API|UI|FileSystem|DatabaseConnection|MessageQueue|AdminInterface|InterProcess|PhysicalPort|WirelessInterface|IndustrialProtocol|FieldBus>",
      "exposure": "<Internet|DMZ|Internal|Private>",
      "authentication_required": <true|false>,
      "description": "<specific endpoint, interface, port, or radio interface being exposed>",
      "details": ["<port number, path, method, radio standard, baud rate, fieldbus address or other interface-specific details>"]
    }}
  ],
  "threats": [
    {{
      "id": "T-{component_prefix}-001",
      "title": "<concise threat title>",
      "description": "<detailed description of this specific threat>",
      "stride_category": "<Spoofing|Tampering|Repudiation|InformationDisclosure|DenialOfService|ElevationOfPrivilege>",
      "affected_components": ["{component_name}"],
      "attack_vector": "<Network|Adjacent|Local|Physical>",
      "preconditions": ["<what must be true for this attack to succeed>"],
      "impact": "<specific business / security impact if exploited>",
      "likelihood": "<Critical|High|Medium|Low>",
      "severity": "<Critical|High|Medium|Low>",
      "risk_level": "<Critical|High|Medium|Low>",
      "cwe_id": "<e.g. CWE-89 or null>",
      "mitre_technique_id": "<e.g. T1190 or null>",
      "rag_references": []
    }}
  ],
  "design_flaws": [
    {{
      "id": "DF-{component_prefix}-001",
      "title": "<concise flaw title>",
      "description": "<what is wrong at the design level>",
      "affected_components": ["{component_name}"],
      "severity": "<Critical|High|Medium|Low>",
      "recommendation": "<specific architectural or implementation fix>",
      "category": "<e.g. Missing Defense-in-Depth|Hardcoded Secret|Missing Encryption|Trust Boundary Violation>"
    }}
  ],
  "security_controls": [
    {{
      "id": "C-{component_prefix}-001",
      "title": "<control title>",
      "control_type": "<Preventive|Detective|Corrective|Deterrent|Compensating>",
      "description": "<what this control does>",
      "addresses_threats": ["<threat IDs this control mitigates>"],
      "implementation_status": "<Existing|Missing|Partial|Recommended>",
      "implementation_notes": "<where/how to implement or current implementation detail>"
    }}
  ],
  "analysis_notes": "<any important caveats or assumptions made during analysis>"
}}

RULES:
- Be SPECIFIC to this component — no generic advice.
- Identify at least one threat per STRIDE category where applicable.
- Map CWE IDs and MITRE ATT&CK technique IDs where known.
- Distinguish between controls that EXIST in the architecture and those that are MISSING.
- Include at least one design flaw if any architectural weakness is present.
- Use IDs like T-{component_prefix}-001, T-{component_prefix}-002 etc.
- INTERFACES RULE: For every physical port (USB, Ethernet, RS-232/RS-485), wireless interface (WiFi 802.11, Bluetooth, Zigbee, NFC, GSM/LTE), industrial protocol interface (Modbus, OPC-UA, BACnet, PROFINET, CAN bus), and application-level external interface (REST API, WebSocket, MQTT broker, OCPP, payment terminal), create at least one attack_surface entry of the appropriate type (PhysicalPort|WirelessInterface|IndustrialProtocol|FieldBus) and at least one threat for each such external-facing interface.
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Analyse interaction between two components
# ─────────────────────────────────────────────────────────────────────────────

ANALYZE_INTERACTION_PROMPT = PromptTemplate(
    """\
You are an expert cybersecurity threat modeler.  Analyse the security of the \
data flow between two components.

## SOURCE COMPONENT
Name:        {source_name}
Type:        {source_type}
Trust Zone:  {source_trust_zone}

## TARGET COMPONENT
Name:        {target_name}
Type:        {target_type}
Trust Zone:  {target_trust_zone}

## INTERFACE / DATA FLOW
Protocol:            {protocol}
Port:                {port}
Data types:          {data_types}
Authentication:      {authentication_method}
Encryption:          {encryption}
Description:         {interface_description}
Trust boundary crossed: {trust_boundary_crossed}

## DOMAIN & COMPLIANCE
{domain_context}
{compliance_context}

## RELEVANT SECURITY KNOWLEDGE (from knowledge base)
{rag_context}

Return ONLY a single valid JSON object:

{{
  "source_component": "{source_name}",
  "target_component": "{target_name}",
  "trust_boundary_crossed": <true|false>,
  "threats": [
    {{
      "id": "IT-{flow_prefix}-001",
      "title": "<threat title specific to this data flow>",
      "description": "<how the attack works on this specific channel>",
      "stride_category": "<Spoofing|Tampering|Repudiation|InformationDisclosure|DenialOfService|ElevationOfPrivilege>",
      "affected_components": ["{source_name}", "{target_name}"],
      "attack_vector": "<Network|Adjacent|Local|Physical>",
      "preconditions": ["<required attacker position/capability>"],
      "impact": "<impact if this link is compromised>",
      "likelihood": "<Critical|High|Medium|Low>",
      "severity": "<Critical|High|Medium|Low>",
      "risk_level": "<Critical|High|Medium|Low>",
      "cwe_id": "<e.g. CWE-319 or null>",
      "mitre_technique_id": "<e.g. T1557 or null>",
      "rag_references": []
    }}
  ],
  "design_flaws": [
    {{
      "id": "IDF-{flow_prefix}-001",
      "title": "<design flaw title>",
      "description": "<what is architecturally weak about this link>",
      "affected_components": ["{source_name}", "{target_name}"],
      "severity": "<Critical|High|Medium|Low>",
      "recommendation": "<specific fix for this data flow>",
      "category": "<e.g. Missing mTLS|Unencrypted Channel|Over-Privileged Connection|Missing Rate Limiting>"
    }}
  ],
  "analysis_notes": "<caveats or assumptions>"
}}

Focus ONLY on threats arising from the interaction/data flow itself:
- Man-in-the-middle / eavesdropping
- Authentication and authorisation gaps at the boundary
- Protocol-level vulnerabilities
- Trust boundary violations (unvalidated data crossing zones)
- Injection attacks (data originating from the source that targets the receiver)
- Replay, CSRF, or confused deputy attacks on the channel
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Identify systemic design flaws
# ─────────────────────────────────────────────────────────────────────────────

IDENTIFY_DESIGN_FLAWS_PROMPT = PromptTemplate(
    """\
You are an expert security architect reviewing a completed threat analysis.  \
Identify SYSTEMIC, ARCHITECTURAL design flaws that cut across multiple \
components — weaknesses that would not appear in any single component's \
analysis but emerge from the overall design.

## ARCHITECTURE SUMMARY
{architecture_summary}

## COMPONENT COUNT: {component_count}
## TOTAL THREATS FOUND SO FAR: {threat_count}
## TRUST BOUNDARIES: {trust_boundaries}

## COMPONENT ANALYSES SUMMARY
{component_summaries}

## INTERACTION ANALYSES SUMMARY
{interaction_summaries}

## DOMAIN & COMPLIANCE
{domain_context}
{compliance_context}

## RELEVANT SECURITY KNOWLEDGE (from knowledge base)
{rag_context}

Return ONLY a single valid JSON object:

{{
  "systemic_design_flaws": [
    {{
      "id": "SDF-001",
      "title": "<concise flaw title>",
      "description": "<what is architecturally wrong at the system level>",
      "affected_components": ["<component names>"],
      "severity": "<Critical|High|Medium|Low>",
      "recommendation": "<concrete architectural change or pattern to adopt>",
      "category": "<one of: Missing Defense-in-Depth|Single Point of Failure|Inadequate Network Segmentation|Missing Audit Trail|Privilege Accumulation|Missing Secrets Management|Insecure Default Configuration|Missing Incident Response Path|Weak Identity Federation|Supply Chain Risk|Missing Data Classification Enforcement>"
    }}
  ]
}}

Look for:
1. Missing defense-in-depth (no layered controls)
2. Missing or misconfigured network segmentation / trust boundaries
3. Single points of failure (no redundancy or fallback after compromise)
4. Privilege accumulation (components that have more access than needed)
5. Missing centralised audit / logging / SIEM integration
6. Secrets management gaps (hardcoded creds, shared secrets, key rotation)
7. Missing data-at-rest encryption for sensitive stores
8. No rate limiting / DDoS protection at internet-facing layers
9. CI/CD pipeline security risks (inadequate supply chain controls)
10. Missing incident response readiness (no kill switch, no blast radius limitation)
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 5. Generate prioritised mitigations
# ─────────────────────────────────────────────────────────────────────────────

GENERATE_MITIGATIONS_PROMPT = PromptTemplate(
    """\
You are a senior cybersecurity consultant.  Based on all threats identified \
in this analysis, produce a prioritised mitigation roadmap.

## ARCHITECTURE
{architecture_summary}

## ALL IDENTIFIED THREATS ({threat_count} total)
{threats_json}

## SYSTEMIC DESIGN FLAWS ({flaw_count} total)
{flaws_json}

## DOMAIN & COMPLIANCE
{domain_context}
{compliance_context}

## RELEVANT SECURITY CONTROLS (from knowledge base)
{rag_context}

Return ONLY a single valid JSON object:

{{
  "controls": [
    {{
      "id": "C-001",
      "title": "<brief control name>",
      "control_type": "<Preventive|Detective|Corrective|Deterrent|Compensating>",
      "description": "<what this control does and where it applies>",
      "addresses_threats": ["<threat IDs>"],
      "implementation_status": "<Existing|Missing|Partial|Recommended>",
      "implementation_notes": "<specific implementation guidance, tool, or pattern>"
    }}
  ],
  "mitigations": [
    {{
      "threat_id": "<threat ID>",
      "control_id": "<control ID or null>",
      "title": "<mitigation title>",
      "description": "<specific action to take — tool, config, code change, architecture change>",
      "residual_risk": "<Critical|High|Medium|Low — risk level AFTER mitigation is applied>",
      "priority": <1-5 integer where 1=most urgent>,
      "effort": "<Low|Medium|High|Very High>"
    }}
  ]
}}

PRIORITISATION GUIDANCE:
- Priority 1: Critical risk level + internet-facing + no existing control
- Priority 2: High risk + multiple components affected
- Priority 3: Medium risk + easy to exploit + compliance requirement
- Priority 4: Low risk / information disclosure / limited blast radius
- Priority 5: Informational / hardening recommendations

Each threat MUST have at least one mitigation entry.
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# Export registry
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# 6. Parse Markdown threat model → structured JSON  (tc_graph Node 0)
# ─────────────────────────────────────────────────────────────────────────────

PARSE_THREAT_MODEL_PROMPT = PromptTemplate(
    """\
You are a senior security analyst. A Markdown threat-model document is provided below.
Extract its structured content and return it as a single JSON object.

## THREAT MODEL DOCUMENT
```
{threat_model_text}
```

## OUTPUT REQUIREMENTS

Return ONLY a single valid JSON object (no markdown, no explanations) with this schema:

{{
  "components": [
    {{
      "name": "<unique human-readable component name>",
      "type": "<Service|Database|Gateway|External|User|Queue|Cache|Storage|LoadBalancer|CDN|Auth|Scheduler|Monitor|CI/CD|Unknown>",
      "technology": "<specific tech stack if mentioned, else empty string>",
      "trust_zone": "<Internet|DMZ|Internal|Data Tier|Private — or empty>",
      "data_classification": "<Public|Internal|Confidential|Restricted|Secret>",
      "description": "<role and responsibility>"
    }}
  ],
  "threats": [
    {{
      "id": "<original ID from document, e.g. T-001>",
      "title": "<threat title>",
      "description": "<detailed description>",
      "stride_category": "<Spoofing|Tampering|Repudiation|InformationDisclosure|DenialOfService|ElevationOfPrivilege>",
      "affected_components": ["<exact component name from components list>"],
      "risk_level": "<Critical|High|Medium|Low>",
      "cwe_id": "<CWE-NNN or null>",
      "mitre_technique_id": "<TNNNN or null>"
    }}
  ],
  "interfaces": [
    {{
      "source_component": "<exact component name>",
      "target_component": "<exact component name>",
      "protocol": "<HTTPS|gRPC|AMQP|TCP|WebSocket|SQL|etc>",
      "port": <integer or null>,
      "data_types": [],
      "authentication_method": "<JWT|mTLS|API Key|Basic Auth|None>",
      "encryption": <true|false>,
      "description": ""
    }}
  ]
}}

Rules:
- Preserve all threat IDs exactly as they appear (T-001, T-API-003, etc.)
- If a threat doesn't specify affected_components, infer from context
- List ALL threats found in the document — do not omit any
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 7. Generate test cases for a SINGLE component  (tc_graph Node 3 fan-out)
# ─────────────────────────────────────────────────────────────────────────────

GENERATE_COMPONENT_TEST_CASES_PROMPT = PromptTemplate(
    """\
You are a senior penetration tester and application security expert.
Generate machine-executable security test cases for the component described below.
You MUST produce at least one test case for EVERY threat listed — no omissions.

## COMPONENT
Name:       {component_name}
Type:       {component_type}
Technology: {technology}
Trust Zone: {trust_zone}

## THREATS TO COVER (cover ALL of them)
{threats_json}

## INTERFACES / DATA FLOWS
{interfaces_text}

## ASSETS
{assets_text}

## SECURITY KNOWLEDGE BASE CONTEXT
{rag_context}

## RULES
- Each test case MUST reference its source threat via the `threat_id` field
- Use execution.mode "automated" when a CLI tool can execute the test
- Automated tests MUST include tool.name, tool.docker_image, and tool.command[]
  (use {{{{base_url}}}} as placeholder for the target URL)
- Manual tests MUST include step-by-step instructions[] and checklist[]
- preconditions must be structured objects (type, url, expected_status) — not plain strings
- assertions must specify type, operator, and expected value
- Reference STRIDE category, OWASP Top 10, MITRE ATT&CK, and CWE where relevant
- Prefer well-known tools: sqlmap, nmap, nikto, testssl.sh, zaproxy, nuclei, jwt_tool, hydra

## OUTPUT — return ONLY valid JSON, no explanations outside the JSON:
{{
  "test_cases": [
    {{
      "id": "PLACEHOLDER",
      "title": "<short descriptive title>",
      "threat_id": "<exact ID from THREATS TO COVER list>",
      "category": "<Authentication|Authorization|Input Validation|Cryptography|Configuration|Network|etc>",
      "risk_level": "<Critical|High|Medium|Low>",
      "objective": "<one sentence: what we are testing and why>",
      "execution": {{
        "mode": "automated",
        "tool": {{
          "name": "sqlmap",
          "docker_image": "sqlmap/sqlmap:latest",
          "command": ["sqlmap", "-u", "{{{{base_url}}}}", "--batch"]
        }}
      }},
      "preconditions": [
        {{"type": "http_check", "url": "{{{{base_url}}}}/health", "expected_status": 200}}
      ],
      "assertions": [
        {{"type": "exit_code", "operator": "eq", "expected": 0}}
      ],
      "references": ["OWASP ASVS 2.1.1", "CWE-89"]
    }}
  ]
}}
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# 8. Fill-gaps: generate test cases only for uncovered threats  (tc_graph Node 5)
# ─────────────────────────────────────────────────────────────────────────────

FILL_GAPS_TEST_CASES_PROMPT = PromptTemplate(
    """\
You are a senior penetration tester. The threats listed below are NOT yet covered by any
test case in the current test suite. Generate at least one test case for EACH threat.

## UNCOVERED THREATS
{uncovered_threats_json}

## RELEVANT COMPONENT CONTEXT
{component_context}

## SECURITY KNOWLEDGE BASE CONTEXT
{rag_context}

## RULES
- Every test case MUST include the `threat_id` field matching an ID from the list above
- Follow the same automation/manual and schema rules as the main generator
- Be concise — only generate what is needed to cover the gap

## OUTPUT — return ONLY valid JSON:
{{
  "test_cases": [
    {{
      "id": "PLACEHOLDER",
      "title": "<descriptive title>",
      "threat_id": "<exact ID from uncovered threats list>",
      "category": "<category>",
      "risk_level": "<Critical|High|Medium|Low>",
      "objective": "<one sentence>",
      "execution": {{
        "mode": "automated",
        "tool": {{
          "name": "<tool>",
          "docker_image": "<image>",
          "command": ["<cmd>", "{{{{base_url}}}}"]
        }}
      }},
      "preconditions": [],
      "assertions": [{{"type": "exit_code", "operator": "eq", "expected": 0}}],
      "references": []
    }}
  ]
}}
"""
)


# ─────────────────────────────────────────────────────────────────────────────
# Export registry
# ─────────────────────────────────────────────────────────────────────────────

TEMPLATES: Dict[str, PromptTemplate] = {
    "parse_architecture": PARSE_ARCHITECTURE_PROMPT,
    "analyze_component": ANALYZE_COMPONENT_PROMPT,
    "analyze_interaction": ANALYZE_INTERACTION_PROMPT,
    "identify_design_flaws": IDENTIFY_DESIGN_FLAWS_PROMPT,
    "generate_mitigations": GENERATE_MITIGATIONS_PROMPT,
    "parse_threat_model": PARSE_THREAT_MODEL_PROMPT,
    "generate_component_test_cases": GENERATE_COMPONENT_TEST_CASES_PROMPT,
    "fill_gaps_test_cases": FILL_GAPS_TEST_CASES_PROMPT,
}
