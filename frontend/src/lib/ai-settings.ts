/**
 * ai-settings.ts
 *
 * Centralised localStorage-backed configuration for LLM generation
 * parameters and RAG settings. Used by Settings page, ThreatModeler,
 * TestCases, and any future AI-powered pages.
 */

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
