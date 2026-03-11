/**
 * Export utilities for threat model downloads.
 * Supports: Markdown, PDF, SVG, DrawIO, OWASP Threat Dragon JSON
 */

import jsPDF from "jspdf";
import html2canvas from "html2canvas";

// ─── Generic Helpers ────────────────────────────────────────────

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function timestamp(): string {
  return new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
}

// ─── Markdown Export ────────────────────────────────────────────

export function downloadMarkdown(content: string, filename?: string) {
  const blob = new Blob([content], { type: "text/markdown" });
  downloadBlob(blob, `${filename ?? `threat-analysis-${timestamp()}`}.md`);
}

// ─── PDF Export ─────────────────────────────────────────────────

export async function downloadPDF(
  containerEl: HTMLElement | null,
  title = "Threat Analysis Report"
) {
  if (!containerEl) {
    throw new Error("No content element to export");
  }

  // Temporarily expand the container so html2canvas captures everything
  const origMaxHeight = containerEl.style.maxHeight;
  const origOverflow = containerEl.style.overflow;
  containerEl.style.maxHeight = "none";
  containerEl.style.overflow = "visible";

  try {
    const canvas = await html2canvas(containerEl, {
      scale: 2,
      useCORS: true,
      backgroundColor: "#1a1a2e",
      logging: false,
    });

    const imgData = canvas.toDataURL("image/png");
    const pdf = new jsPDF({
      orientation: "portrait",
      unit: "mm",
      format: "a4",
    });

    const pageWidth = pdf.internal.pageSize.getWidth();
    const pageHeight = pdf.internal.pageSize.getHeight();
    const margin = 10;
    const contentWidth = pageWidth - margin * 2;

    // Fill page with dark background to match the captured content
    const fillPageBg = () => {
      pdf.setFillColor(26, 26, 46); // #1a1a2e
      pdf.rect(0, 0, pageWidth, pageHeight, "F");
    };
    fillPageBg();

    // Calculate image dimensions to fit page width
    const imgWidth = contentWidth;
    const imgHeight = (canvas.height * imgWidth) / canvas.width;

    // Add title
    pdf.setFontSize(16);
    pdf.setTextColor(59, 130, 246); // blue-500
    pdf.text(title, margin, margin + 6);

    // Add date
    pdf.setFontSize(9);
    pdf.setTextColor(148, 163, 184); // slate-400
    pdf.text(`Generated: ${new Date().toLocaleString()}`, margin, margin + 12);

    let yOffset = margin + 18;
    const availableHeight = pageHeight - yOffset - margin;

    if (imgHeight <= availableHeight) {
      // Fits on one page
      pdf.addImage(imgData, "PNG", margin, yOffset, imgWidth, imgHeight);
    } else {
      // Multi-page: slice the canvas into page-sized chunks
      let remainingHeight = imgHeight;
      let sourceY = 0;

      while (remainingHeight > 0) {
        const sliceHeight = Math.min(availableHeight, remainingHeight);
        const sourceSliceHeight = (sliceHeight / imgHeight) * canvas.height;

        // Create a slice canvas
        const sliceCanvas = document.createElement("canvas");
        sliceCanvas.width = canvas.width;
        sliceCanvas.height = sourceSliceHeight;
        const ctx = sliceCanvas.getContext("2d");
        if (ctx) {
          ctx.drawImage(
            canvas,
            0,
            sourceY,
            canvas.width,
            sourceSliceHeight,
            0,
            0,
            canvas.width,
            sourceSliceHeight
          );
          const sliceData = sliceCanvas.toDataURL("image/png");
          pdf.addImage(sliceData, "PNG", margin, yOffset, imgWidth, sliceHeight);
        }

        remainingHeight -= sliceHeight;
        sourceY += sourceSliceHeight;

        if (remainingHeight > 0) {
          pdf.addPage();
          fillPageBg();
          yOffset = margin;
        }
      }
    }

    pdf.save(`threat-analysis-${timestamp()}.pdf`);
  } finally {
    // Restore original styles
    containerEl.style.maxHeight = origMaxHeight;
    containerEl.style.overflow = origOverflow;
  }
}

// ─── SVG Export (for diagrams) ──────────────────────────────────

export function downloadSVG(containerEl: HTMLElement | null) {
  if (!containerEl) {
    throw new Error("No diagram container found");
  }

  // Find the rendered SVG inside the mermaid container
  const svgEl = containerEl.querySelector(".mermaid-container svg") ?? containerEl.querySelector("svg");
  if (!svgEl) {
    // Fallback: try to get the innerHTML that contains svg markup
    const mermaidDiv = containerEl.querySelector(".mermaid-container");
    if (mermaidDiv && mermaidDiv.innerHTML.includes("<svg")) {
      const blob = new Blob([mermaidDiv.innerHTML], { type: "image/svg+xml" });
      downloadBlob(blob, `threat-diagram-${timestamp()}.svg`);
      return;
    }
    throw new Error("No SVG diagram found in the content");
  }

  const svgData = new XMLSerializer().serializeToString(svgEl);
  const blob = new Blob([svgData], { type: "image/svg+xml" });
  downloadBlob(blob, `threat-diagram-${timestamp()}.svg`);
}

// ─── DrawIO Export ──────────────────────────────────────────────

/**
 * Converts mermaid code into a Draw.io XML file.
 * Parses flowchart node definitions and edges to create proper Draw.io cells.
 */
export function downloadDrawIO(mermaidCode: string) {
  if (!mermaidCode) {
    throw new Error("No diagram code available for DrawIO export");
  }

  const { nodes, edges } = parseMermaidForDrawIO(mermaidCode);

  // Build Draw.io XML
  const cellsXml = buildDrawIOCells(nodes, edges);

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<mxfile host="Cyber Watchtower" modified="${new Date().toISOString()}" type="device">
  <diagram id="threat-model" name="Threat Model">
    <mxGraphModel dx="1422" dy="762" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1169" pageHeight="827" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
${cellsXml}
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>`;

  const blob = new Blob([xml], { type: "application/xml" });
  downloadBlob(blob, `threat-diagram-${timestamp()}.drawio`);
}

interface DrawIONode {
  id: string;
  label: string;
  shape: string; // rectangle, cylinder, stadium, etc.
}

interface DrawIOEdge {
  source: string;
  target: string;
  label: string;
}

function parseMermaidForDrawIO(code: string): {
  nodes: DrawIONode[];
  edges: DrawIOEdge[];
} {
  const nodes: DrawIONode[] = [];
  const edges: DrawIOEdge[] = [];
  const nodeIds = new Set<string>();

  const lines = code.split("\n");

  for (const rawLine of lines) {
    const line = rawLine.trim();

    // Skip directives, comments, empty lines, class/classDef/subgraph/end
    if (
      !line ||
      line.startsWith("%%") ||
      line.startsWith("graph ") ||
      line.startsWith("flowchart ") ||
      line.startsWith("classDef ") ||
      line.startsWith("class ") ||
      line.startsWith("subgraph ") ||
      line === "end" ||
      line.startsWith("style ") ||
      line.startsWith("linkStyle ")
    ) {
      continue;
    }

    // Try to parse edges:  A --> B  or  A -->|label| B  or  A -- text --> B
    const edgeMatch = line.match(
      /^(\w+)(?:\[.*?\]|\(.*?\))?\s*(?:-->|==>|-.->|---)(?:\|([^|]*)\|)?\s*(\w+)/
    );
    if (edgeMatch) {
      const [, src, label, tgt] = edgeMatch;
      edges.push({ source: src, target: tgt, label: label || "" });

      // Also extract node definitions from the edge line
      extractNodeDef(line, src, nodes, nodeIds);
      extractNodeDef(line, tgt, nodes, nodeIds);
      continue;
    }

    // Standalone node definition:  A["Label"]  or  B[(DB)]  or  C(["Stadium"])
    const nodeDef = line.match(/^(\w+)[[({]/);
    if (nodeDef) {
      extractNodeDef(line, nodeDef[1], nodes, nodeIds);
    }
  }

  return { nodes, edges };
}

function extractNodeDef(
  line: string,
  nodeId: string,
  nodes: DrawIONode[],
  seen: Set<string>
) {
  if (seen.has(nodeId)) return;

  // Try to find the label for this nodeId in the line
  const patterns: Array<{ re: RegExp; shape: string }> = [
    { re: new RegExp(`${nodeId}\\[\\("([^"]*)"\\)\\]`), shape: "cylinder" },
    { re: new RegExp(`${nodeId}\\[\\(([^)]*?)\\)\\]`), shape: "cylinder" },
    { re: new RegExp(`${nodeId}\\(\\["([^"]*)"\\]\\)`), shape: "stadium" },
    { re: new RegExp(`${nodeId}\\(\\[([^\\]]*?)\\]\\)`), shape: "stadium" },
    { re: new RegExp(`${nodeId}\\["([^"]*)"\\]`), shape: "rectangle" },
    { re: new RegExp(`${nodeId}\\[([^\\]]*?)\\]`), shape: "rectangle" },
    { re: new RegExp(`${nodeId}\\("([^"]*)"\\)`), shape: "rounded" },
    { re: new RegExp(`${nodeId}\\(([^)]*?)\\)`), shape: "rounded" },
    { re: new RegExp(`${nodeId}\\{"([^"]*)"\\}`), shape: "diamond" },
    { re: new RegExp(`${nodeId}\\{([^}]*?)\\}`), shape: "diamond" },
  ];

  for (const { re, shape } of patterns) {
    const m = line.match(re);
    if (m) {
      seen.add(nodeId);
      nodes.push({ id: nodeId, label: m[1], shape });
      return;
    }
  }

  // No label found, just use the id as label
  seen.add(nodeId);
  nodes.push({ id: nodeId, label: nodeId, shape: "rectangle" });
}

function escapeXml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildDrawIOCells(nodes: DrawIONode[], edges: DrawIOEdge[]): string {
  const lines: string[] = [];
  let cellId = 2; // 0 and 1 are reserved

  // Position nodes in a grid
  const cols = Math.ceil(Math.sqrt(nodes.length));
  const xSpacing = 200;
  const ySpacing = 120;

  const nodeIdMap = new Map<string, number>();

  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i];
    const id = cellId++;
    nodeIdMap.set(node.id, id);
    const x = (i % cols) * xSpacing + 40;
    const y = Math.floor(i / cols) * ySpacing + 40;

    let style = "rounded=1;whiteSpace=wrap;html=1;";
    if (node.shape === "cylinder") {
      style = "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=15;";
    } else if (node.shape === "diamond") {
      style = "rhombus;whiteSpace=wrap;html=1;";
    } else if (node.shape === "stadium") {
      style = "shape=mxgraph.flowchart.terminator;whiteSpace=wrap;html=1;";
    }

    lines.push(
      `        <mxCell id="${id}" value="${escapeXml(node.label)}" style="${style}" vertex="1" parent="1">
          <mxGeometry x="${x}" y="${y}" width="160" height="60" as="geometry" />
        </mxCell>`
    );
  }

  // Add edges
  for (const edge of edges) {
    const id = cellId++;
    const srcId = nodeIdMap.get(edge.source) ?? 1;
    const tgtId = nodeIdMap.get(edge.target) ?? 1;
    const label = edge.label ? ` value="${escapeXml(edge.label)}"` : "";
    lines.push(
      `        <mxCell id="${id}"${label} style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="${srcId}" target="${tgtId}" parent="1">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>`
    );
  }

  return lines.join("\n");
}

// ─── OWASP Threat Dragon Export ─────────────────────────────────

/**
 * Generates an OWASP Threat Dragon V2 compatible JSON file
 * from the analysis markdown content and optional mermaid diagram code.
 */
export function downloadThreatDragonJSON(
  markdownContent: string,
  mermaidCode?: string
) {
  // Parse STRIDE threats from the markdown
  const threats = parseSTRIDEThreats(markdownContent);
  // Parse components/nodes from the mermaid code if available
  const cells = mermaidCode
    ? parseMermaidToCells(mermaidCode, threats)
    : createDefaultCells(threats);

  const model = {
    version: "2.2.0",
    summary: {
      title: "Threat Model - Cyber Watchtower Export",
      owner: "Cyber Watchtower",
      description: extractDescription(markdownContent),
      id: 0,
    },
    detail: {
      contributors: [{ name: "Cyber Watchtower AI" }],
      diagrams: [
        {
          id: 0,
          title: "Main Threat Model Diagram",
          diagramType: "STRIDE",
          placeholder: "STRIDE Threat Model",
          thumbnail: "./public/content/images/thumbnail.stride.jpg",
          version: "2.2.0",
          cells: cells,
        },
      ],
      diagramTop: 1,
      reviewer: "",
      threatTop: threats.length,
    },
  };

  const json = JSON.stringify(model, null, 2);
  const blob = new Blob([json], { type: "application/json" });
  downloadBlob(blob, `threat-model-dragon-${timestamp()}.json`);
}

function extractDescription(md: string): string {
  // Try to grab the first paragraph or section after the title
  const lines = md.split("\n").filter((l) => l.trim());
  const descLines: string[] = [];
  let foundContent = false;

  for (const line of lines) {
    if (line.startsWith("#")) {
      if (foundContent) break;
      foundContent = true;
      continue;
    }
    if (foundContent && !line.startsWith("```") && !line.startsWith("|")) {
      descLines.push(line.trim());
      if (descLines.length >= 3) break;
    }
  }

  return descLines.join(" ") || "Threat model generated by Cyber Watchtower AI";
}

interface ParsedThreat {
  title: string;
  type: string;
  status: string;
  severity: string;
  description: string;
  mitigation: string;
}

function parseSTRIDEThreats(md: string): ParsedThreat[] {
  const threats: ParsedThreat[] = [];
  const strideCategories = [
    "Spoofing",
    "Tampering",
    "Repudiation",
    "Information Disclosure",
    "Denial of Service",
    "Elevation of Privilege",
  ];

  let currentCategory = "";

  for (const line of md.split("\n")) {
    const trimmed = line.trim();

    // Detect STRIDE category headings
    for (const cat of strideCategories) {
      if (
        trimmed.toLowerCase().includes(cat.toLowerCase()) &&
        (trimmed.startsWith("#") || trimmed.startsWith("**"))
      ) {
        currentCategory = cat;
        break;
      }
    }

    // Detect threat items (bullet points or numbered lists under a category)
    if (
      currentCategory &&
      (trimmed.startsWith("- ") || trimmed.startsWith("* ") || /^\d+\.\s/.test(trimmed))
    ) {
      const threatText = trimmed.replace(/^[-*]\s+/, "").replace(/^\d+\.\s+/, "");
      // Split on ":" or "–" to separate title from description
      const colonIdx = threatText.indexOf(":");
      const title =
        colonIdx > 0 ? threatText.slice(0, colonIdx).trim() : threatText.slice(0, 80);
      const desc =
        colonIdx > 0 ? threatText.slice(colonIdx + 1).trim() : threatText;

      threats.push({
        title,
        type: currentCategory,
        status: "Open",
        severity: "Medium",
        description: desc,
        mitigation: "",
      });
    }

    // Detect mitigations under a threat
    if (
      threats.length > 0 &&
      (trimmed.toLowerCase().startsWith("mitigation:") ||
        trimmed.toLowerCase().startsWith("- mitigation:"))
    ) {
      const lastThreat = threats[threats.length - 1];
      lastThreat.mitigation = trimmed
        .replace(/^-\s*/, "")
        .replace(/^mitigation:\s*/i, "")
        .trim();
    }
  }

  return threats;
}

function parseMermaidToCells(
  code: string,
  threats: ParsedThreat[]
): Array<Record<string, unknown>> {
  const { nodes, edges } = parseMermaidForDrawIO(code);
  const cells: Array<Record<string, unknown>> = [];
  let threatIdx = 0;

  // Add nodes as process/store cells
  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i];
    let shape = "process";
    if (node.shape === "cylinder") shape = "store";
    else if (node.shape === "stadium" || node.shape === "rounded") shape = "actor";

    const nodeThreats: ParsedThreat[] = [];
    // Distribute threats round-robin across nodes
    if (threats.length > 0 && threatIdx < threats.length) {
      nodeThreats.push(threats[threatIdx]);
      threatIdx++;
    }

    cells.push({
      shape,
      zIndex: 1,
      id: `cell-${i}`,
      data: {
        name: node.label,
        type: `td.${shape}`,
        description: "",
        outOfScope: false,
        reasonOutOfScope: "",
        hasOpenThreats: nodeThreats.some((t) => t.status === "Open"),
        threats: nodeThreats.map((t, ti) => ({
          id: `threat-${i}-${ti}`,
          title: t.title,
          type: t.type,
          status: t.status,
          severity: t.severity,
          description: t.description,
          mitigation: t.mitigation,
          modelType: "STRIDE",
        })),
      },
      width: 160,
      height: 80,
      position: {
        x: (i % 4) * 220 + 50,
        y: Math.floor(i / 4) * 150 + 50,
      },
    });
  }

  // Add remaining threats to the last node
  while (threatIdx < threats.length && cells.length > 0) {
    const lastCell = cells[cells.length - 1];
    const data = lastCell.data as { threats: Array<Record<string, unknown>>; hasOpenThreats: boolean };
    data.threats.push({
      id: `threat-extra-${threatIdx}`,
      title: threats[threatIdx].title,
      type: threats[threatIdx].type,
      status: threats[threatIdx].status,
      severity: threats[threatIdx].severity,
      description: threats[threatIdx].description,
      mitigation: threats[threatIdx].mitigation,
      modelType: "STRIDE",
    });
    data.hasOpenThreats = true;
    threatIdx++;
  }

  // Add edges as flow cells
  for (let i = 0; i < edges.length; i++) {
    const edge = edges[i];
    const srcIdx = nodes.findIndex((n) => n.id === edge.source);
    const tgtIdx = nodes.findIndex((n) => n.id === edge.target);

    cells.push({
      shape: "flow",
      zIndex: 10,
      id: `flow-${i}`,
      data: {
        name: edge.label || `Data Flow ${i + 1}`,
        type: "tm.Flow",
        description: "",
        isBidirectional: false,
        hasOpenThreats: false,
        threats: [],
      },
      source: { cell: `cell-${srcIdx >= 0 ? srcIdx : 0}` },
      target: { cell: `cell-${tgtIdx >= 0 ? tgtIdx : 0}` },
      connector: "smooth",
      labels: [
        {
          attrs: {
            label: { text: edge.label || "" },
          },
        },
      ],
    });
  }

  return cells;
}

function createDefaultCells(threats: ParsedThreat[]): Array<Record<string, unknown>> {
  // Create a simple default diagram with one process node containing all threats
  return [
    {
      shape: "process",
      zIndex: 1,
      id: "cell-0",
      data: {
        name: "Application",
        type: "td.process",
        description: "Main application process",
        outOfScope: false,
        reasonOutOfScope: "",
        hasOpenThreats: threats.some((t) => t.status === "Open"),
        threats: threats.map((t, i) => ({
          id: `threat-${i}`,
          title: t.title,
          type: t.type,
          status: t.status,
          severity: t.severity,
          description: t.description,
          mitigation: t.mitigation,
          modelType: "STRIDE",
        })),
      },
      width: 160,
      height: 80,
      position: { x: 300, y: 200 },
    },
  ];
}

// ─── Extract Mermaid Code from Markdown ─────────────────────────

/**
 * Finds and extracts the first mermaid code block from markdown content.
 */
export function extractMermaidFromMarkdown(md: string): string | null {
  const match = md.match(/```mermaid\s*\n([\s\S]*?)```/);
  return match ? match[1].trim() : null;
}
