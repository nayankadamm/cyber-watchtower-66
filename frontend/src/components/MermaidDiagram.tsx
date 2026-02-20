import { useEffect, useRef, useState } from "react";
import mermaid from "mermaid";

// Initialize mermaid with dark theme support
mermaid.initialize({
  startOnLoad: false,
  theme: "dark",
  securityLevel: "loose",
  flowchart: {
    useMaxWidth: true,
    htmlLabels: true,
    curve: "basis",
  },
  themeVariables: {
    darkMode: true,
    background: "#1a1a2e",
    primaryColor: "#3b82f6",
    primaryTextColor: "#e2e8f0",
    primaryBorderColor: "#60a5fa",
    lineColor: "#94a3b8",
    secondaryColor: "#1e293b",
    tertiaryColor: "#0f172a",
  },
});

let mermaidCounter = 0;

/**
 * Sanitize Mermaid code to ensure all node labels are double-quoted.
 * Fixes common LLM output issues like:
 *   API_Server[API Server (Node.js)]  ->  API_Server["API Server (Node.js)"]
 *   DB[(PostgreSQL Database)]          ->  DB[("PostgreSQL Database")]
 */
function sanitizeMermaidLabels(code: string): string {
  const lines = code.split("\n");
  return lines
    .map((line) => {
      const stripped = line.trim();
      // Skip non-node lines (but NOT "class " — we need to fix those)
      if (
        stripped.startsWith("subgraph ") ||
        stripped.startsWith("classDef ") ||
        stripped === "end" ||
        stripped.startsWith("%%") ||
        stripped.startsWith("graph ") ||
        stripped.startsWith("flowchart ") ||
        stripped === ""
      ) {
        return line;
      }

      // Fix "class" statements: replace spaces with commas in the node list
      // Valid:   class Node1,Node2,Node3 className
      // Invalid: class Node1 Node2,Node3 className
      if (stripped.startsWith("class ")) {
        const indent = line.substring(0, line.length - line.trimStart().length);
        const parts = stripped.substring(6).trim(); // everything after "class "
        const tokens = parts.split(/\s+/);
        if (tokens.length >= 2) {
          const className = tokens[tokens.length - 1];
          const nodeTokens = tokens.slice(0, -1);
          const nodes = nodeTokens.flatMap((t) => t.split(",").filter(Boolean));
          return `${indent}class ${nodes.join(",")} ${className}`;
        }
        return line;
      }

      // Fix cylinder labels:  ID[(label)]  ->  ID[("label")]
      line = line.replace(
        /(\b\w+)\[\(([^")]+?)\)\]/g,
        (_, id, label) => `${id}[("${label}")]`
      );
      // Fix stadium labels:  ID([label])  ->  ID(["label"])
      line = line.replace(
        /(\b\w+)\(\[([^"\]]+?)\]\)/g,
        (_, id, label) => `${id}(["${label}"])`
      );
      // Fix square bracket labels:  ID[label]  ->  ID["label"]
      line = line.replace(
        /(\b\w+)\[([^"[\]]+?)\]/g,
        (_, id, label) => `${id}["${label}"]`
      );
      // Clean any accidental double-double quotes
      line = line.replace(/""/g, '"');

      return line;
    })
    .join("\n");
}

interface MermaidDiagramProps {
  chart: string;
}

const MermaidDiagram = ({ chart }: MermaidDiagramProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const idRef = useRef(`mermaid-${Date.now()}-${mermaidCounter++}`);

  useEffect(() => {
    const renderChart = async () => {
      if (!chart.trim()) return;

      try {
        // Clean up the mermaid code
        let cleanChart = chart.trim();
        // Remove any leading/trailing markdown code fence remnants
        cleanChart = cleanChart.replace(/^```mermaid\s*/i, "").replace(/```\s*$/, "");
        // Sanitize labels to ensure double-quoting (fixes LLM output)
        cleanChart = sanitizeMermaidLabels(cleanChart);

        const { svg: renderedSvg } = await mermaid.render(idRef.current, cleanChart);
        setSvg(renderedSvg);
        setError(null);
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : "Failed to render diagram";
        console.error("Mermaid render error:", err);
        setError(message);
        setSvg("");
      }
    };

    renderChart();
  }, [chart]);

  if (error) {
    return (
      <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/5 p-4">
        <p className="text-sm text-yellow-400 mb-2">⚠️ Diagram render error: {error}</p>
        <pre className="text-xs text-muted-foreground bg-muted p-3 rounded overflow-x-auto">
          <code>{chart}</code>
        </pre>
      </div>
    );
  }

  if (!svg) {
    return (
      <div className="flex items-center justify-center p-8 text-muted-foreground">
        <span className="animate-pulse">Rendering diagram...</span>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="mermaid-container overflow-x-auto rounded-lg bg-[#1a1a2e] p-4 border border-border"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
};

export default MermaidDiagram;
