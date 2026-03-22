"""
ai_modules.core — Shared infrastructure for all AI pipeline modules.

Exports:
  LLMClient / LLMConfig  — unified multi-backend LLM dispatcher
  RAGService             — Qdrant-backed retrieval-augmented generation
  PromptTemplate         — parameterised prompt rendering
"""

from .llm_client import LLMClient, LLMConfig
from .prompt_templates import PromptTemplate, TEMPLATES

__all__ = ["LLMClient", "LLMConfig", "PromptTemplate", "TEMPLATES"]
