/**
 * ai-settings.ts
 *
 * Centralised localStorage-backed configuration for LLM generation
 * parameters and RAG settings. Used by Settings page, ThreatModeler,
 * TestCases, and any future AI-powered pages.
 *
 * Pipeline config (TC pipeline tuning) is backed by the server-side
 * config/pipeline_config.json — read/write via the /api/v1/ai/pipeline-config
 * REST endpoints instead of localStorage.
 */

import { API_BASE_URL } from "@/lib/api";

// ─── LLM Generation Config ──────────────────────────────────────────────────

export interface LLMGenerationConfig {
  temperature: number;
  maxTokens: number;
  topP: number;
  repeatPenalty: number;
}

export const LLM_DEFAULTS: LLMGenerationConfig = {
  temperature: 0.3,
  maxTokens: 4096,
  topP: 0.9,
  repeatPenalty: 1.2,
};

const LLM_STORAGE_KEY = "cw_llm_config";

export function getLLMConfig(): LLMGenerationConfig {
  try {
    const raw = localStorage.getItem(LLM_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...LLM_DEFAULTS, ...parsed };
    }
  } catch {
    /* ignore */
  }
  return { ...LLM_DEFAULTS };
}

export function saveLLMConfig(config: Partial<LLMGenerationConfig>): void {
  const current = getLLMConfig();
  const merged = { ...current, ...config };
  localStorage.setItem(LLM_STORAGE_KEY, JSON.stringify(merged));
}

// ─── RAG Config ──────────────────────────────────────────────────────────────

export interface RAGConfig {
  enableRag: boolean;
  topK: number;
  maxContextChars: number;
}

export const RAG_DEFAULTS: RAGConfig = {
  enableRag: true,
  topK: 5,
  maxContextChars: 3000,
};

const RAG_STORAGE_KEY = "cw_rag_config";

export function getRAGConfig(): RAGConfig {
  try {
    const raw = localStorage.getItem(RAG_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...RAG_DEFAULTS, ...parsed };
    }
  } catch {
    /* ignore */
  }
  return { ...RAG_DEFAULTS };
}

export function saveRAGConfig(config: Partial<RAGConfig>): void {
  const current = getRAGConfig();
  const merged = { ...current, ...config };
  localStorage.setItem(RAG_STORAGE_KEY, JSON.stringify(merged));
}

// ─── Agent Config ────────────────────────────────────────────────────────────

export interface AgentConfig {
  maxRetries: number;
  agentMaxTokens: number;
}

export const AGENT_DEFAULTS: AgentConfig = {
  maxRetries: 3,
  agentMaxTokens: 8000,
};

const AGENT_STORAGE_KEY = "cw_agent_config";

export function getAgentConfig(): AgentConfig {
  try {
    const raw = localStorage.getItem(AGENT_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...AGENT_DEFAULTS, ...parsed };
    }
  } catch {
    /* ignore */
  }
  return { ...AGENT_DEFAULTS };
}

export function saveAgentConfig(config: Partial<AgentConfig>): void {
  const current = getAgentConfig();
  const merged = { ...current, ...config };
  localStorage.setItem(AGENT_STORAGE_KEY, JSON.stringify(merged));
}

// ─── Reset all ───────────────────────────────────────────────────────────────

export function resetAllAIConfig(): void {
  localStorage.removeItem(LLM_STORAGE_KEY);
  localStorage.removeItem(RAG_STORAGE_KEY);
  localStorage.removeItem(AGENT_STORAGE_KEY);
}

// ─── TC Pipeline Config (server-side) ───────────────────────────────────────

export interface PipelineConfig {
  /** Below this size (chars) the threat model is parsed in a single LLM call. */
  parse_single_chunk_limit: number;
  /** Max chars per chunk when input exceeds the single-chunk limit. Lower = less KV pressure. */
  parse_chunk_max_chars: number;
  /** Max output tokens for each parse call (extract components/threats). */
  parse_max_output_tokens: number;
  /** Max output tokens for each per-component TC generation call. */
  tc_max_tokens: number;
  /** Max simultaneous LLM calls in the parallel fan-out node. Lower = less KV contention. */
  max_parallel_workers: number;
  /** Maximum coverage → gap-fill loop iterations before giving up. */
  max_gap_fill_iterations: number;
  /** Default min fraction of threat IDs that must have TCs (0.0–1.0). */
  default_coverage_threshold: number;
}

export const PIPELINE_DEFAULTS: PipelineConfig = {
  parse_single_chunk_limit: 14000,
  parse_chunk_max_chars: 8000,
  parse_max_output_tokens: 2048,
  tc_max_tokens: 4096,
  max_parallel_workers: 2,
  max_gap_fill_iterations: 2,
  default_coverage_threshold: 1.0,
};

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem("access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function getPipelineConfig(): Promise<PipelineConfig> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/ai/pipeline-config`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return { ...PIPELINE_DEFAULTS, ...data };
  } catch {
    return { ...PIPELINE_DEFAULTS };
  }
}

export async function savePipelineConfig(
  updates: Partial<PipelineConfig>
): Promise<PipelineConfig> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/pipeline-config`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(updates),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}

export async function resetPipelineConfig(): Promise<PipelineConfig> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/pipeline-config/reset`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}


// ─── RAG Knowledge Sources ───────────────────────────────────────────────────

export interface RAGSource {
  id: string;
  label: string;
  description: string;
  filename: string;
  type: "file" | "folder";
  builtin: boolean;
  enabled: boolean;
  ingested: boolean;
}

export interface RAGSourceFile {
  name: string;
  size_bytes: number;
}

export async function getRagSources(): Promise<RAGSource[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return data.sources ?? [];
  } catch {
    return [];
  }
}

export async function toggleRagSource(sourceId: string, enabled: boolean): Promise<RAGSource | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources/${sourceId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ enabled }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return data.source ?? null;
  } catch {
    return null;
  }
}

export async function reingestRagSources(sourceIds?: string[]): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/reingest`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(sourceIds ? { source_ids: sourceIds } : {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
}

export async function createRagSource(label: string, description: string): Promise<RAGSource> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ label, description }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  const data = await res.json();
  return data.source;
}

export async function deleteRagSource(sourceId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources/${sourceId}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
}

export async function getRagSourceFiles(sourceId: string): Promise<RAGSourceFile[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources/${sourceId}/files`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json();
  return data.files ?? [];
}

export async function uploadRagSourceFile(sourceId: string, file: File): Promise<RAGSourceFile> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources/${sourceId}/files`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}

export async function deleteRagSourceFile(sourceId: string, filename: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/ai/rag/sources/${sourceId}/files/${encodeURIComponent(filename)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
}
