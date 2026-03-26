/**
 * threat-analysis-api.ts
 *
 * Typed fetch wrappers for the component-wise threat analysis backend endpoints.
 * Base: /api/v1/threat-analysis/
 */

import { API_BASE_URL } from "./api";

// ─────────────────────────────────────────────────────────────────────────────
// Auth helper
// ─────────────────────────────────────────────────────────────────────────────

function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem("token") || "";
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  };
}

function handleUnauthorized() {
  window.location.href = "/login";
}

async function checkResponse(res: Response): Promise<void> {
  if (res.status === 401) {
    handleUnauthorized();
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {}
    throw new Error(detail);
  }
}

const BASE = `${API_BASE_URL}/api/v1/threat-analysis`;

// ─────────────────────────────────────────────────────────────────────────────
// Types (mirror backend Pydantic schemas)
// ─────────────────────────────────────────────────────────────────────────────

export type ServerType =
  | "ollama"
  | "lmstudio"
  | "huggingface"
  | "copilot"
  | "openai"
  | "anthropic"
  | "gemini"
  | "azure"
  | "openrouter";

export interface ThreatAnalysisRequest {
  architecture_text: string;
  project_id?: number;
  domain?: string;
  compliance?: string[];
  backend: ServerType;
  model: string;
  api_key?: string;
  ollama_url?: string;
  lmstudio_url?: string;
  enable_rag?: boolean;
  // LLM generation parameters
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  repeat_penalty?: number;
}

export interface AsyncJobResponse {
  job_id: string;
  analysis_id: string;
  status: string;
  message: string;
}

export interface ComponentSummary {
  name: string;
  comp_type: string;
  trust_zone: string;
  data_classification?: string;
  threat_count: number;
  flaw_count: number;
  control_count: number;
}

export interface ThreatItem {
  id: string;
  title: string;
  description: string;
  stride_category: string;
  risk_level: string;
  affected_components: string[];
  cwe_id?: string;
  mitre_technique_id?: string;
  attack_vector: string;
  impact: string;
  likelihood: string;
}

export interface AttackSurfaceItem {
  surface_type: string;
  exposure: string;
  authentication_required: boolean;
  description: string;
  details: string[];
}

export interface AssetItem {
  name: string;
  type: string;
  sensitivity: string;
  description: string;
}

export interface DesignFlawItem {
  id: string;
  title: string;
  description: string;
  severity: string;
  recommendation: string;
  category: string;
  affected_components: string[];
}

export interface ControlItem {
  id: string;
  title: string;
  control_type: string;
  implementation_status: string;
  description: string;
  addresses_threats: string[];
  implementation_notes: string;
}

export interface ComponentDetailResponse {
  name: string;
  comp_type: string;
  description: string;
  technology: string;
  trust_zone: string;
  data_classification: string;
  assets: AssetItem[];
  attack_surfaces: AttackSurfaceItem[];
  threats: ThreatItem[];
  design_flaws: DesignFlawItem[];
  security_controls: ControlItem[];
  rag_context_used: boolean;
  analysis_notes: string;
}

export interface InteractionSummary {
  source_component: string;
  target_component: string;
  protocol: string;
  encryption: boolean;
  trust_boundary_crossed: boolean;
  threat_count: number;
  threats: ThreatItem[];
  design_flaws: DesignFlawItem[];
}

export interface MitigationItem {
  threat_id: string;
  control_id?: string;
  title: string;
  description: string;
  residual_risk: string;
  priority: number;
  effort: string;
}

export interface ThreatSummaryResponse {
  total_threats: number;
  by_risk_level: Record<string, number>;
  by_stride_category: Record<string, number>;
  top_components_by_risk: string[];
  design_flaw_count: number;
  missing_controls_count: number;
}

export interface ThreatAnalysisListItem {
  id: string;
  status: string;
  domain?: string;
  compliance: string[];
  model?: string;
  backend?: string;
  total_components: number;
  total_threats: number;
  total_design_flaws: number;
  rag_enabled: boolean;
  created_at?: string;
  db_created_at?: string;
}

export interface ThreatAnalysisResponse {
  id: string;
  status: string;
  domain?: string;
  compliance: string[];
  model?: string;
  backend?: string;
  rag_enabled: boolean;
  total_components: number;
  total_threats: number;
  total_design_flaws: number;
  architecture_text?: string;
  components: ComponentSummary[];
  summary: ThreatSummaryResponse;
  errors: string[];
  created_at?: string;
  report_json?: Record<string, unknown>;
}

export interface RAGStatusResponse {
  qdrant_available: boolean;
  sentence_transformers_available: boolean;
  security_knowledge_count: number;
  project_history_count: number;
  message: string;
}

// ─────────────────────────────────────────────────────────────────────────────
// API functions
// ─────────────────────────────────────────────────────────────────────────────

/** Trigger async component-wise threat analysis. */
export async function runAnalysis(req: ThreatAnalysisRequest): Promise<AsyncJobResponse> {
  const res = await fetch(`${BASE}/run`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify(req),
  });
  await checkResponse(res);
  return res.json();
}

/** List past analyses for the current user. */
export async function listAnalyses(params?: {
  skip?: number;
  limit?: number;
  domain?: string;
  status?: string;
  project_id?: number;
}): Promise<ThreatAnalysisListItem[]> {
  const q = new URLSearchParams();
  if (params?.skip !== undefined) q.set("skip", String(params.skip));
  if (params?.limit !== undefined) q.set("limit", String(params.limit));
  if (params?.domain) q.set("domain", params.domain);
  if (params?.status) q.set("status", params.status);
  if (params?.project_id) q.set("project_id", String(params.project_id));
  const url = `${BASE}/?${q.toString()}`;
  const res = await fetch(url, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

/** Fetch a completed analysis (use full=true to include report_json). */
export async function getAnalysis(id: string, full = false): Promise<ThreatAnalysisResponse> {
  const res = await fetch(`${BASE}/${id}?full=${full}`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

/** List all components for an analysis. */
export async function getComponents(id: string): Promise<ComponentSummary[]> {
  const res = await fetch(`${BASE}/${id}/components`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

/** Get full detail for a single component. */
export async function getComponentDetail(
  id: string,
  componentName: string
): Promise<ComponentDetailResponse> {
  const res = await fetch(
    `${BASE}/${id}/components/${encodeURIComponent(componentName)}`,
    { headers: getAuthHeaders() }
  );
  await checkResponse(res);
  return res.json();
}

/** List threats, optionally filtered. */
export async function getThreats(
  id: string,
  filters?: {
    risk_level?: string;
    stride_category?: string;
    component?: string;
    skip?: number;
    limit?: number;
  }
): Promise<ThreatItem[]> {
  const q = new URLSearchParams();
  if (filters?.risk_level) q.set("risk_level", filters.risk_level);
  if (filters?.stride_category) q.set("stride_category", filters.stride_category);
  if (filters?.component) q.set("component", filters.component);
  if (filters?.skip !== undefined) q.set("skip", String(filters.skip));
  if (filters?.limit !== undefined) q.set("limit", String(filters.limit));
  const res = await fetch(`${BASE}/${id}/threats?${q.toString()}`, {
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

/** List interactions, optionally only trust-boundary-crossing ones. */
export async function getInteractions(
  id: string,
  trustBoundaryOnly = false
): Promise<InteractionSummary[]> {
  const res = await fetch(
    `${BASE}/${id}/interactions?trust_boundary_only=${trustBoundaryOnly}`,
    { headers: getAuthHeaders() }
  );
  await checkResponse(res);
  return res.json();
}

/** Get prioritised mitigations. */
export async function getMitigations(
  id: string,
  priorityMax = 5
): Promise<MitigationItem[]> {
  const res = await fetch(`${BASE}/${id}/mitigations?priority_max=${priorityMax}`, {
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

/** Delete an analysis. */
export async function deleteAnalysis(id: string): Promise<void> {
  const res = await fetch(`${BASE}/${id}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (res.status === 401) { handleUnauthorized(); return; }
  if (res.status !== 204 && !res.ok) {
    throw new Error(`Failed to delete: ${res.statusText}`);
  }
}

/** Get RAG / Qdrant service status. */
export async function getRagStatus(): Promise<RAGStatusResponse> {
  const res = await fetch(`${BASE}/rag/status`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

/** Trigger manual RAG bootstrap (re-ingest KB). */
export async function bootstrapRag(force = false): Promise<{ message: string; security_knowledge_count: number }> {
  const res = await fetch(`${BASE}/rag/bootstrap?force=${force}`, {
    method: "POST",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

// ─────────────────────────────────────────────────────────────────────────────
// Job polling helper (reuses /api/v1/ai/jobs/{job_id})
// ─────────────────────────────────────────────────────────────────────────────

export interface JobStatus {
  status: "running" | "completed" | "failed";
  progress: number;
  message?: string;
  partial_content?: string;
  result?: Record<string, unknown>;
  error?: string;
}

export async function pollJob(jobId: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${jobId}`, {
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}
