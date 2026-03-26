/**
 * component-wise-utils.ts
 *
 * Utilities for converting structured component-wise threat analysis data
 * into markdown for unified reporting, and helper constants/types.
 */

import type {
  ThreatAnalysisResponse,
  ThreatItem,
  InteractionSummary,
  MitigationItem,
} from "./threat-analysis-api";

// ─────────────────────────────────────────────────────────────────────────────
// Constants shared by ComponentWiseResults and ComponentDrawer
// ─────────────────────────────────────────────────────────────────────────────

export const RISK_COLOURS: Record<string, string> = {
  Critical: "bg-red-600 text-white",
  High: "bg-orange-500 text-white",
  Medium: "bg-yellow-500 text-black",
  Low: "bg-blue-500 text-white",
  Info: "bg-slate-400 text-white",
};

export const EFFORT_COLOURS: Record<string, string> = {
  Low: "bg-green-600 text-white",
  Medium: "bg-yellow-500 text-black",
  High: "bg-red-500 text-white",
};

export const SEVERITY_COLOURS: Record<string, string> = {
  Critical: "bg-red-600 text-white",
  High: "bg-orange-500 text-white",
  Medium: "bg-yellow-500 text-black",
  Low: "bg-blue-400 text-white",
  Info: "bg-slate-400 text-white",
};

// ─────────────────────────────────────────────────────────────────────────────
// Markdown Generation
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Generate a full markdown report from structured component-wise analysis data.
 * Used to save as ThreatReport.content for unified Reports + TestCases consumption.
 */
export function generateMarkdownFromAnalysis(
  analysis: ThreatAnalysisResponse,
  threats: ThreatItem[],
  interactions: InteractionSummary[],
  mitigations: MitigationItem[],
  reportJson?: Record<string, unknown>
): string {
  const lines: string[] = [];

  // ── helpers for extracting full-detail data from report_json ─────────────
  type JsonAny = Record<string, unknown>;
  const compAnalyses: JsonAny[] = (reportJson?.component_analyses as JsonAny[] | undefined) ?? [];
  const parsedIfaces: JsonAny[] = ((reportJson?.parsed_architecture as JsonAny | undefined)?.interfaces as JsonAny[] | undefined) ?? [];

  const compMap: Record<string, JsonAny> = {};
  for (const ca of compAnalyses) {
    const name = ((ca.component as JsonAny)?.name as string) ?? "";
    if (name) compMap[name] = ca;
  }

  lines.push("# Component-Wise STRIDE Threat Analysis Report\n");
  lines.push(`> Generated via LangGraph pipeline · ${analysis.total_components} components · ${analysis.summary.total_threats} threats`);
  if (analysis.domain) lines.push(`> Domain: ${analysis.domain}`);
  if (analysis.compliance.length > 0) lines.push(`> Compliance: ${analysis.compliance.join(", ")}`);
  lines.push("");

  // ── Summary ────────────────────────────────────────────────────────────────

  lines.push("## Executive Summary\n");
  lines.push(`| Metric | Value |`);
  lines.push(`|---|---|`);
  lines.push(`| Components Analysed | ${analysis.total_components} |`);
  lines.push(`| Total Threats | ${analysis.summary.total_threats} |`);
  lines.push(`| Design Flaws | ${analysis.summary.design_flaw_count} |`);
  lines.push(`| Missing Controls | ${analysis.summary.missing_controls_count} |`);
  lines.push("");

  // Risk breakdown
  if (Object.keys(analysis.summary.by_risk_level).length > 0) {
    lines.push("### Threats by Risk Level\n");
    lines.push("| Risk Level | Count |");
    lines.push("|---|---|");
    for (const lvl of ["Critical", "High", "Medium", "Low", "Info"]) {
      const count = analysis.summary.by_risk_level[lvl];
      if (count !== undefined && count > 0) {
        lines.push(`| ${lvl} | ${count} |`);
      }
    }
    lines.push("");
  }

  // STRIDE breakdown
  if (Object.keys(analysis.summary.by_stride_category).length > 0) {
    lines.push("### STRIDE Category Breakdown\n");
    lines.push("| Category | Count |");
    lines.push("|---|---|");
    for (const [cat, count] of Object.entries(analysis.summary.by_stride_category)) {
      lines.push(`| ${cat} | ${count} |`);
    }
    lines.push("");
  }

  // Top risky components
  if (analysis.summary.top_components_by_risk.length > 0) {
    lines.push("### Highest-Risk Components\n");
    analysis.summary.top_components_by_risk.forEach((c, i) => {
      lines.push(`${i + 1}. ${c}`);
    });
    lines.push("");
  }

  // ── Components & Assets ────────────────────────────────────────────────────

  lines.push("## Components & Assets\n");
  for (const c of analysis.components) {
    lines.push(`### ${c.name}\n`);
    lines.push(`- **Type**: ${c.comp_type}`);
    if (c.trust_zone) lines.push(`- **Trust Zone**: ${c.trust_zone}`);
    if (c.data_classification) lines.push(`- **Data Classification**: ${c.data_classification}`);
    lines.push(`- **Threats**: ${c.threat_count} · **Flaws**: ${c.flaw_count} · **Controls**: ${c.control_count}`);

    const ca = compMap[c.name];
    if (ca) {
      const compDetail = ca.component as JsonAny | undefined;
      if (compDetail?.description) lines.push(`- **Description**: ${compDetail.description}`);
      if (compDetail?.technology) lines.push(`- **Technology**: ${compDetail.technology}`);

      // Assets
      const assets = (ca.assets as JsonAny[] | undefined) ?? [];
      if (assets.length > 0) {
        lines.push("\n**Assets:**");
        lines.push("| Asset | Type | Sensitivity | Description |");
        lines.push("|---|---|---|---|");
        for (const a of assets) {
          lines.push(`| ${a.name ?? ""} | ${a.type ?? ""} | ${a.sensitivity ?? ""} | ${String(a.description ?? "").replace(/\|/g, "‖")} |`);
        }
      }

      // Attack surfaces
      const surfaces = (ca.attack_surfaces as JsonAny[] | undefined) ?? [];
      if (surfaces.length > 0) {
        lines.push("\n**Attack Surfaces:**");
        lines.push("| Surface Type | Exposure | Auth Required | Description |");
        lines.push("|---|---|---|---|");
        for (const s of surfaces) {
          lines.push(`| ${s.surface_type ?? ""} | ${s.exposure ?? ""} | ${s.authentication_required ? "✅ Yes" : "❌ No"} | ${String(s.description ?? "").replace(/\|/g, "‖")} |`);
        }
      }
    }
    lines.push("");
  }

  // ── Interfaces & Access Vectors ────────────────────────────────────────────

  lines.push("## Interfaces & Access Vectors\n");
  lines.push("> Interfaces represent all channels through which components interact with each other or the outside world — including network protocols, hardware buses (Ethernet, WiFi, Bluetooth, USB), APIs, and inter-process communication.\n");

  if (parsedIfaces.length > 0) {
    lines.push("### Parsed Architecture Interfaces\n");
    lines.push("| Source | Target | Protocol | Port | Auth Method | Encrypted | Data Types |");
    lines.push("|---|---|---|---|---|---|---|");
    for (const iface of parsedIfaces) {
      const dataTypes = Array.isArray(iface.data_types) ? (iface.data_types as string[]).join(", ") : String(iface.data_types ?? "");
      lines.push(
        `| ${iface.source_component ?? ""} | ${iface.target_component ?? ""} | ${iface.protocol ?? "—"} | ${iface.port ?? "—"} | ${iface.authentication_method || "—"} | ${iface.encryption ? "✅ Yes" : "❌ No"} | ${dataTypes || "—"} |`
      );
    }
    lines.push("");
  }

  if (interactions.length > 0) {
    lines.push("### Interaction Analysis Summary\n");
    lines.push("| Source | → Target | Protocol | Encrypted | Trust Boundary | Threats |");
    lines.push("|---|---|---|---|---|---|");
    for (const i of interactions) {
      lines.push(
        `| ${i.source_component} | ${i.target_component} | ${i.protocol || "—"} | ${i.encryption ? "✅ Yes" : "❌ No"} | ${i.trust_boundary_crossed ? "⚠️ Crossed" : "Same zone"} | ${i.threat_count} |`
      );
    }
    lines.push("");

    // Interaction threats
    const interactionThreats = interactions.filter((i) => i.threats && i.threats.length > 0);
    if (interactionThreats.length > 0) {
      lines.push("### Threats at Component Interfaces\n");
      for (const i of interactionThreats) {
        lines.push(`**${i.source_component} → ${i.target_component}** (${i.protocol || "unknown protocol"}):\n`);
        for (const t of i.threats) {
          lines.push(`- **[${t.risk_level}] ${t.title}** (${t.stride_category})`);
          if (t.cwe_id) lines.push(`  - CWE: [${t.cwe_id}](https://cwe.mitre.org/data/definitions/${t.cwe_id.replace("CWE-", "")}.html)`);
          if (t.mitre_technique_id) lines.push(`  - ATT&CK: [${t.mitre_technique_id}](https://attack.mitre.org/techniques/${t.mitre_technique_id}/)`);
        }
        lines.push("");
      }
    }
  }

  // ── Threat Details ─────────────────────────────────────────────────────────

  lines.push("## Threat Details\n");
  lines.push("| Risk | Title | STRIDE | Affected Components | CWE | MITRE ATT&CK |");
  lines.push("|---|---|---|---|---|---|");
  for (const t of threats) {
    const affected = t.affected_components.join(", ");
    lines.push(
      `| **${t.risk_level}** | ${t.title} | ${t.stride_category} | ${affected} | ${t.cwe_id || "—"} | ${t.mitre_technique_id || "—"} |`
    );
  }
  lines.push("");

  // Per-threat verbose descriptions
  for (const t of threats) {
    lines.push(`### ${t.title}\n`);
    lines.push(`- **Risk Level**: ${t.risk_level}`);
    lines.push(`- **STRIDE Category**: ${t.stride_category}`);
    if (t.description) lines.push(`- **Description**: ${t.description}`);
    if (t.attack_vector) lines.push(`- **Attack Vector**: ${t.attack_vector}`);
    if (t.impact) lines.push(`- **Impact**: ${t.impact}`);
    if (t.likelihood) lines.push(`- **Likelihood**: ${t.likelihood}`);
    if (t.cwe_id) lines.push(`- **CWE**: [${t.cwe_id}](https://cwe.mitre.org/data/definitions/${t.cwe_id.replace("CWE-", "")}.html)`);
    if (t.mitre_technique_id) lines.push(`- **MITRE ATT&CK**: [${t.mitre_technique_id}](https://attack.mitre.org/techniques/${t.mitre_technique_id}/)`);
    lines.push(`- **Affected Components**: ${t.affected_components.join(", ")}`);
    lines.push("");
  }

  // ── Mitigation Roadmap ─────────────────────────────────────────────────────

  if (mitigations.length > 0) {
    lines.push("## Mitigation Roadmap\n");
    for (const m of mitigations) {
      lines.push(`### P${m.priority}: ${m.title}\n`);
      if (m.description) lines.push(`${m.description}\n`);
      lines.push(`- **Effort**: ${m.effort}`);
      if (m.residual_risk) lines.push(`- **Residual Risk**: ${m.residual_risk}`);
      if (m.threat_id) lines.push(`- **Addresses Threat**: ${m.threat_id}`);
      if (m.control_id) lines.push(`- **Control**: ${m.control_id}`);
      lines.push("");
    }
  }

  // ── CVE & Vulnerability References ────────────────────────────────────────

  const threatsWithCwe = threats.filter((t) => t.cwe_id);
  const threatsWithMitre = threats.filter((t) => t.mitre_technique_id);

  if (threatsWithCwe.length > 0 || threatsWithMitre.length > 0) {
    lines.push("## CVE & Vulnerability References\n");
    lines.push("> CWE IDs map to classes of weaknesses. Use the NVD CVE search below to find specific CVEs associated with each CWE in your technology stack.\n");

    if (threatsWithCwe.length > 0) {
      lines.push("### CWE → CVE Lookup Links\n");
      lines.push("| Threat | CWE | NVD CVE Search | Severity |");
      lines.push("|---|---|---|---|");
      const seen = new Set<string>();
      for (const t of threatsWithCwe) {
        if (!seen.has(t.cwe_id!)) {
          seen.add(t.cwe_id!);
          const cweNum = t.cwe_id!.replace("CWE-", "");
          lines.push(
            `| ${t.title} | [${t.cwe_id}](https://cwe.mitre.org/data/definitions/${cweNum}.html) | [Search NVD](https://nvd.nist.gov/vuln/search/results?form_type=Basic&results_type=overview&query=${t.cwe_id!}&search_type=all) | ${t.risk_level} |`
          );
        }
      }
      lines.push("");
    }

    if (threatsWithMitre.length > 0) {
      lines.push("### MITRE ATT&CK Techniques\n");
      lines.push("| Threat | Technique | Link | STRIDE |");
      lines.push("|---|---|---|---|");
      const seen = new Set<string>();
      for (const t of threatsWithMitre) {
        if (!seen.has(t.mitre_technique_id!)) {
          seen.add(t.mitre_technique_id!);
          const techId = t.mitre_technique_id!;
          lines.push(
            `| ${t.title} | ${techId} | [ATT&CK](https://attack.mitre.org/techniques/${techId}/) | ${t.stride_category} |`
          );
        }
      }
      lines.push("");
    }

    lines.push("> **Recommended CVE hunting workflow**: (1) Note the CWE IDs above, (2) search NVD filtered by your technology stack / vendor, (3) assess CVSS scores against your components, (4) add confirmed CVEs to your risk register.\n");
  }

  // ── Errors / warnings ─────────────────────────────────────────────────────

  if (analysis.errors.length > 0) {
    lines.push("## Analysis Notes\n");
    for (const e of analysis.errors) {
      lines.push(`- ⚠️ ${e}`);
    }
    lines.push("");
  }

  return lines.join("\n");
}
