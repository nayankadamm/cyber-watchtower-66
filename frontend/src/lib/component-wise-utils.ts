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
  mitigations: MitigationItem[]
): string {
  const lines: string[] = [];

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

  // ── Components ─────────────────────────────────────────────────────────────

  lines.push("## Components\n");
  for (const c of analysis.components) {
    lines.push(`### ${c.name}\n`);
    lines.push(`- **Type**: ${c.comp_type}`);
    if (c.trust_zone) lines.push(`- **Trust Zone**: ${c.trust_zone}`);
    if (c.data_classification) lines.push(`- **Data Classification**: ${c.data_classification}`);
    lines.push(`- **Threats**: ${c.threat_count} · **Flaws**: ${c.flaw_count} · **Controls**: ${c.control_count}`);
    lines.push("");
  }

  // ── Threat Matrix ──────────────────────────────────────────────────────────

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

  // Detailed threat descriptions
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

  // ── Interactions ───────────────────────────────────────────────────────────

  if (interactions.length > 0) {
    lines.push("## Component Interactions\n");
    lines.push("| Source | → Target | Protocol | Encrypted | Trust Boundary | Threats |");
    lines.push("|---|---|---|---|---|---|");
    for (const i of interactions) {
      lines.push(
        `| ${i.source_component} | ${i.target_component} | ${i.protocol || "—"} | ${i.encryption ? "✅ Yes" : "❌ No"} | ${i.trust_boundary_crossed ? "⚠️ Crossed" : "Same zone"} | ${i.threat_count} |`
      );
    }
    lines.push("");
  }

  // ── Mitigations ────────────────────────────────────────────────────────────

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
