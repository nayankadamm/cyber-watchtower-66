import { useEffect, useRef, useState } from "react";
import { API_BASE_URL } from "@/lib/api";
import mermaid from "mermaid";
import {
  parseMermaidToReactFlow,
  type ReactFlowResult,
} from "@/lib/mermaid-to-reactflow";
import ReactFlowDiagram from "@/components/ReactFlowDiagram";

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

      // Normalize broken arrow variants produced by LLMs:
      //   --->>  /  - ->>  /  - ->  →  -->
      //   - .->  /  -. ->           →  -.->
      line = line.replace(/\s*-\s*-\s*>>/g, "-->"); // --->> or - ->>
      line = line.replace(/\s*-\s*-\s*>/g, "-->"); // - ->
      line = line.replace(/\s*-\s*\.\s*-\s*>/g, "-.->"); // - .-> or -. ->

      // Strip stray `>` immediately after a pipe (label-end or empty label):
      //   -->|"label"|> NodeA  →  -->|"label"| NodeA
      //   -->|>               →  -->|
      line = line.replace(/\|>/g, "|");

      // Fix unclosed quoted edge labels: -->|"label| --> -->|"label"|
      line = line.replace(/(\|"[^"|]*)\|/g, (_match, p1) => `${p1}"|`);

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

export interface MermaidFixConfig {
  serviceType: string;
  model: string;
  apiKey?: string;
  serverUrl?: string;
}

interface MermaidDiagramProps {
  chart: string;
  fixConfig?: MermaidFixConfig;
}

const MermaidDiagram = ({ chart, fixConfig }: MermaidDiagramProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [isFixing, setIsFixing] = useState(false);
  const [isConverting, setIsConverting] = useState(false);
  const [fixedChart, setFixedChart] = useState<string | null>(null);
  const [reactFlowData, setReactFlowData] = useState<ReactFlowResult | null>(null);
  const lastParseErrorRef = useRef<string>("");
  const fixConfigRef = useRef(fixConfig);
  useEffect(() => {
    fixConfigRef.current = fixConfig;
  });
  const idRef = useRef(`mermaid-${Date.now()}-${mermaidCounter++}`);

  // Reset state whenever the source chart changes
  useEffect(() => {
    setFixedChart(null);
    setSvg("");
    setError(null);
    setIsFixing(false);
    setIsConverting(false);
    setReactFlowData(null);
    lastParseErrorRef.current = "";
  }, [chart]);

  // Render whenever chart or fixedChart changes
  useEffect(() => {
    const chartToRender = fixedChart ?? chart;
    if (!chartToRender.trim()) return;

    /** Remove any stale error element Mermaid v11 may have injected into the DOM */
    const cleanupMermaidDom = () => {
      const id = idRef.current;
      document.getElementById(id)?.remove();
      document.getElementById(`d${id}`)?.remove();
    };

    const renderChart = async () => {
      let cleanChart = chartToRender.trim();
      cleanChart = cleanChart.replace(/^```mermaid\s*/i, "").replace(/```\s*$/, "");
      cleanChart = sanitizeMermaidLabels(cleanChart);

      // Validate first — mermaid.parse() throws without touching the DOM,
      // which prevents the big bomb/error SVG from being injected into the page.
      let parseOk = false;
      let parseMessage = "Failed to render diagram";
      try {
        await mermaid.parse(cleanChart);
        parseOk = true;
      } catch (parseErr: unknown) {
        parseMessage = parseErr instanceof Error ? parseErr.message : String(parseErr);
        cleanupMermaidDom();
      }

      if (!parseOk) {
        lastParseErrorRef.current = parseMessage;

        // Try client-side conversion to React Flow
        const rfResult = parseMermaidToReactFlow(chartToRender);
        if (rfResult && rfResult.nodes.length >= 2) {
          setReactFlowData(rfResult);
          setError(null);
          setSvg("");
          return;
        }

        // Client-side conversion also failed — show error
        setError(parseMessage);
        setSvg("");
        return;
      }

      // Parse succeeded — safe to render
      try {
        const { svg: renderedSvg } = await mermaid.render(idRef.current, cleanChart);
        setSvg(renderedSvg);
        setError(null);
        setReactFlowData(null);
      } catch (renderErr: unknown) {
        cleanupMermaidDom();
        const msg = renderErr instanceof Error ? renderErr.message : "Render failed";
        lastParseErrorRef.current = msg;

        // Try React Flow fallback on render failure too
        const rfResult = parseMermaidToReactFlow(chartToRender);
        if (rfResult && rfResult.nodes.length >= 2) {
          setReactFlowData(rfResult);
          setError(null);
          setSvg("");
          return;
        }

        setError(msg);
        setSvg("");
      }
    };

    renderChart();
  }, [chart, fixedChart]);

  const handleFixWithAI = async (parseError: string) => {
    const cfg = fixConfigRef.current;
    if (!cfg) return;

    setIsFixing(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/ai/fix-diagram`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mermaid_code: chart,
          service_type: cfg.serviceType,
          model: cfg.model,
          api_key: cfg.apiKey || undefined,
          server_url: cfg.serverUrl || undefined,
          parse_error: parseError || undefined,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        setFixedChart(data.fixed_code);
      } else {
        setError("AI fix request failed");
      }
    } catch {
      setError("AI fix request failed");
    } finally {
      setIsFixing(false);
    }
  };

  const handleConvertToReactFlow = async (parseError: string) => {
    const cfg = fixConfigRef.current;
    if (!cfg) return;

    setIsConverting(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/ai/fix-diagram`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mermaid_code: chart,
          service_type: cfg.serviceType,
          model: cfg.model,
          api_key: cfg.apiKey || undefined,
          server_url: cfg.serverUrl || undefined,
          parse_error: parseError || undefined,
          output_format: "reactflow",
        }),
      });

      if (res.ok) {
        const data = await res.json();
        if (data.reactflow_data) {
          setReactFlowData(data.reactflow_data);
        } else {
          setError("AI returned invalid flow diagram data");
        }
      } else {
        setError("AI conversion request failed");
      }
    } catch {
      setError("AI conversion request failed");
    } finally {
      setIsConverting(false);
    }
  };

  if (isFixing || isConverting) {
    return (
      <div className="flex items-center justify-center gap-2 p-6 rounded-lg border border-blue-500/30 bg-blue-500/5 text-blue-400 text-sm">
        <span className="animate-spin inline-block w-4 h-4 border-2 border-blue-400 border-t-transparent rounded-full" />
        {isConverting ? "Converting to flow diagram…" : "Fixing diagram with AI…"}
      </div>
    );
  }

  if (reactFlowData) {
    return (
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-block w-2 h-2 rounded-full bg-blue-500" />
          Rendered with React Flow (Mermaid syntax had errors)
        </div>
        <ReactFlowDiagram
          nodes={reactFlowData.nodes}
          edges={reactFlowData.edges}
          direction={reactFlowData.direction}
        />
        {fixConfig && (
          <button
            onClick={() => handleFixWithAI(lastParseErrorRef.current)}
            className="text-xs px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white transition-colors"
          >
            Try to fix Mermaid syntax with AI
          </button>
        )}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/5 p-4 space-y-3">
        <p className="text-sm text-yellow-400">⚠️ Diagram render error: {error}</p>
        <pre className="text-xs text-muted-foreground bg-muted p-3 rounded overflow-x-auto">
          <code>{chart}</code>
        </pre>
        {fixConfig && (
          <div className="flex gap-2">
            <button
              onClick={() => handleFixWithAI(error)}
              className="text-xs px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white transition-colors"
            >
              Fix with AI
            </button>
            <button
              onClick={() => handleConvertToReactFlow(error)}
              className="text-xs px-3 py-1.5 rounded border border-blue-500/40 text-blue-400 hover:bg-blue-500/10 transition-colors"
            >
              View as Flow Diagram
            </button>
          </div>
        )}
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
