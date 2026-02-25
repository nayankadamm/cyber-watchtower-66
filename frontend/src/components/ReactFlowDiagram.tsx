import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  MarkerType,
  type Node,
  type Edge,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

interface ReactFlowDiagramProps {
  nodes: Node[];
  edges: Edge[];
  direction?: "TB" | "LR";
}

const defaultEdgeOptions = {
  type: "smoothstep",
  markerEnd: {
    type: MarkerType.ArrowClosed,
    color: "#94a3b8",
    width: 20,
    height: 20,
  },
  style: { stroke: "#94a3b8", strokeWidth: 1.5 },
};

const ReactFlowDiagram = ({
  nodes,
  edges,
  direction = "TB",
}: ReactFlowDiagramProps) => {
  return (
    <div
      className="rounded-lg border border-border overflow-hidden"
      style={{ height: 500 }}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        defaultEdgeOptions={defaultEdgeOptions}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable
        nodesConnectable={false}
        elementsSelectable={false}
        style={{ background: "#1a1a2e" }}
      >
        <Background color="#334155" gap={20} />
        <Controls
          style={{
            background: "#1e293b",
            borderColor: "#334155",
            color: "#e2e8f0",
          }}
        />
        <MiniMap
          style={{ background: "#0f172a" }}
          nodeColor="#3b82f6"
          maskColor="rgba(15, 23, 42, 0.7)"
        />
      </ReactFlow>
    </div>
  );
};

export default ReactFlowDiagram;
