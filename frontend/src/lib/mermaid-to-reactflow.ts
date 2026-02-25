/**
 * Client-side parser that extracts nodes & edges from (potentially broken)
 * Mermaid graph/flowchart code and returns a React Flow–compatible structure.
 *
 * This is intentionally lenient — it uses regex to pull out whatever structure
 * it can even when Mermaid's own parser rejects the code.
 */

export interface RFNode {
  id: string;
  data: { label: string };
  position: { x: number; y: number };
  type?: string;
  parentId?: string;
  extent?: "parent";
  style?: Record<string, string | number>;
}

export interface RFEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  animated?: boolean;
  type?: string;
  markerEnd?: { type: string; color?: string; width?: number; height?: number };
  style?: Record<string, string | number>;
  labelStyle?: Record<string, string>;
}

export interface ReactFlowResult {
  nodes: RFNode[];
  edges: RFEdge[];
  direction: "TB" | "LR";
}

// ── helpers ──────────────────────────────────────────────────────────────────

function stripQuotes(s: string): string {
  return s.replace(/^["']|["']$/g, "").trim();
}

/** Build a BFS level map from root nodes (nodes with no incoming edges). */
function bfsLevels(
  nodeIds: string[],
  edgeList: Array<{ source: string; target: string }>
): Map<string, number> {
  const incoming = new Set(edgeList.map((e) => e.target));
  const roots = nodeIds.filter((id) => !incoming.has(id));
  if (roots.length === 0) roots.push(...nodeIds.slice(0, 1));

  const adj = new Map<string, string[]>();
  for (const e of edgeList) {
    if (!adj.has(e.source)) adj.set(e.source, []);
    adj.get(e.source)!.push(e.target);
  }

  const levels = new Map<string, number>();
  const queue = roots.map((r) => ({ id: r, level: 0 }));
  for (const r of roots) levels.set(r, 0);

  while (queue.length > 0) {
    const { id, level } = queue.shift()!;
    for (const child of adj.get(id) ?? []) {
      if (!levels.has(child)) {
        levels.set(child, level + 1);
        queue.push({ id: child, level: level + 1 });
      }
    }
  }

  // Assign remaining (disconnected) nodes
  let maxLevel = Math.max(0, ...levels.values());
  for (const id of nodeIds) {
    if (!levels.has(id)) {
      levels.set(id, ++maxLevel);
    }
  }

  return levels;
}

// ── main parser ──────────────────────────────────────────────────────────────

export function parseMermaidToReactFlow(
  code: string
): ReactFlowResult | null {
  // Clean up
  let clean = code.trim();
  clean = clean.replace(/^```mermaid\s*/i, "").replace(/```\s*$/, "");

  // Detect direction
  const dirMatch = clean.match(
    /(?:graph|flowchart)\s+(TD|TB|LR|RL|BT)/i
  );
  const direction: "TB" | "LR" =
    dirMatch && /LR|RL/i.test(dirMatch[1]) ? "LR" : "TB";

  // Remove comments
  const lines = clean
    .split("\n")
    .filter((l) => !l.trim().startsWith("%%"));

  const nodesMap = new Map<string, string>(); // id -> label
  const edgeList: Array<{
    source: string;
    target: string;
    label: string;
    dotted: boolean;
  }> = [];
  const subgraphs: Array<{ id: string; label: string; children: string[] }> =
    [];
  const subgraphStack: Array<{ id: string; label: string; children: string[] }> =
    [];

  let edgeCounter = 0;

  for (const rawLine of lines) {
    const line = rawLine.trim();

    // Skip directives, classDef, class, empty
    if (
      !line ||
      line.startsWith("graph ") ||
      line.startsWith("flowchart ") ||
      line.startsWith("classDef ") ||
      line.startsWith("class ") ||
      line.startsWith("style ") ||
      line.startsWith("click ") ||
      line.startsWith("linkStyle ")
    ) {
      continue;
    }

    // Subgraph start
    const sgMatch = line.match(/^subgraph\s+(?:"([^"]+)"|(\S+))/i);
    if (sgMatch) {
      const label = sgMatch[1] ?? sgMatch[2];
      const id = `sg_${subgraphs.length + subgraphStack.length}`;
      subgraphStack.push({ id, label, children: [] });
      continue;
    }

    // Subgraph end
    if (line === "end") {
      const sg = subgraphStack.pop();
      if (sg) subgraphs.push(sg);
      continue;
    }

    // ── Try to extract edges ──
    // Pattern: NodeA -->|"label"| NodeB  or  NodeA --> NodeB  etc.
    // We handle multiple arrows per line by iterating with regex.
    const edgeRegex =
      /([A-Za-z_]\w*)\s*(-->|-.->|==>|---|-\.->|-->>|--->>|->)\s*(?:\|"?([^"|]*)"?\|\s*)?([A-Za-z_]\w*)/g;
    let edgeMatch: RegExpExecArray | null;
    let foundEdge = false;
    while ((edgeMatch = edgeRegex.exec(line)) !== null) {
      foundEdge = true;
      const [, src, arrow, label, tgt] = edgeMatch;
      const dotted = arrow.includes(".");
      edgeList.push({
        source: src,
        target: tgt,
        label: label ? stripQuotes(label) : "",
        dotted,
      });

      // Register nodes from edges if not already known
      if (!nodesMap.has(src)) nodesMap.set(src, src);
      if (!nodesMap.has(tgt)) nodesMap.set(tgt, tgt);

      // Track subgraph membership
      if (subgraphStack.length > 0) {
        const current = subgraphStack[subgraphStack.length - 1];
        if (!current.children.includes(src)) current.children.push(src);
        if (!current.children.includes(tgt)) current.children.push(tgt);
      }
    }

    // ── Try to extract node definitions ──
    // Patterns: ID["label"], ID[("label")], ID(["label"]), ID{"label"}, ID(("label")), ID("label"), ID[label]
    const nodeRegex =
      /\b([A-Za-z_]\w*)\s*(?:\[\("([^"]*?)"\)\]|\(\["([^"]*?)"\]\)|\["([^"]*?)"\]|\[([^\]]*?)\]|\(\("([^"]*?)"\)\)|\("([^"]*?)"\)|\(([^)]*?)\)|\{"([^"]*?)"\}|\{([^}]*?)\})/g;
    let nodeMatch: RegExpExecArray | null;
    while ((nodeMatch = nodeRegex.exec(line)) !== null) {
      const id = nodeMatch[1];
      // Skip keywords
      if (
        ["graph", "flowchart", "subgraph", "classDef", "class", "style", "end", "click", "linkStyle"].includes(id)
      )
        continue;
      const label =
        nodeMatch[2] ??
        nodeMatch[3] ??
        nodeMatch[4] ??
        nodeMatch[5] ??
        nodeMatch[6] ??
        nodeMatch[7] ??
        nodeMatch[8] ??
        nodeMatch[9] ??
        nodeMatch[10] ??
        id;
      nodesMap.set(id, stripQuotes(label));

      if (subgraphStack.length > 0) {
        const current = subgraphStack[subgraphStack.length - 1];
        if (!current.children.includes(id)) current.children.push(id);
      }
    }
  }

  // Need at least 2 nodes to render something useful
  if (nodesMap.size < 2) return null;

  // ── Layout ──
  const nodeIds = [...nodesMap.keys()];
  const levels = bfsLevels(nodeIds, edgeList);

  // Group by level
  const levelGroups = new Map<number, string[]>();
  for (const [id, level] of levels) {
    if (!levelGroups.has(level)) levelGroups.set(level, []);
    levelGroups.get(level)!.push(id);
  }

  const H_SPACING = 250;
  const V_SPACING = 120;

  const nodes: RFNode[] = [];

  for (const [level, ids] of levelGroups) {
    ids.forEach((id, idx) => {
      const x = direction === "TB" ? idx * H_SPACING : level * H_SPACING;
      const y = direction === "TB" ? level * V_SPACING : idx * V_SPACING;
      nodes.push({
        id,
        data: { label: nodesMap.get(id) ?? id },
        position: { x, y },
        type: "default",
        style: {
          background: "#1e293b",
          color: "#e2e8f0",
          border: "1px solid #3b82f6",
          borderRadius: "8px",
          padding: "10px 16px",
          fontSize: "13px",
          minWidth: "120px",
          textAlign: "center",
        },
      });
    });
  }

  // ── Subgraph group nodes ──
  for (const sg of subgraphs) {
    if (sg.children.length === 0) continue;
    const childNodes = nodes.filter((n) => sg.children.includes(n.id));
    if (childNodes.length === 0) continue;

    const minX = Math.min(...childNodes.map((n) => n.position.x)) - 30;
    const minY = Math.min(...childNodes.map((n) => n.position.y)) - 50;
    const maxX = Math.max(...childNodes.map((n) => n.position.x)) + 200;
    const maxY = Math.max(...childNodes.map((n) => n.position.y)) + 80;

    nodes.push({
      id: sg.id,
      data: { label: sg.label },
      position: { x: minX, y: minY },
      type: "group",
      style: {
        width: maxX - minX,
        height: maxY - minY,
        background: "rgba(59, 130, 246, 0.05)",
        border: "1px dashed rgba(59, 130, 246, 0.3)",
        borderRadius: "12px",
        fontSize: "12px",
        color: "#94a3b8",
        padding: "8px",
      },
    });

    // Re-position children relative to group
    for (const child of childNodes) {
      child.parentId = sg.id;
      child.extent = "parent";
      child.position.x -= minX;
      child.position.y -= minY;
    }
  }

  // ── Edges ──
  const edges: RFEdge[] = edgeList
    .filter((e) => nodesMap.has(e.source) && nodesMap.has(e.target))
    .map((e) => {
      const edge: RFEdge = {
        id: `e${edgeCounter++}`,
        source: e.source,
        target: e.target,
        type: "smoothstep",
        markerEnd: { type: "arrowclosed", color: "#94a3b8", width: 20, height: 20 },
        style: { stroke: "#94a3b8", strokeWidth: 1.5 },
        labelStyle: { fill: "#cbd5e1", fontSize: "11px" },
      };
      if (e.label) edge.label = e.label;
      if (e.dotted) edge.animated = true;
      return edge;
    });

  return { nodes, edges, direction };
}
