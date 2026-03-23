# Plan: LangGraph Test Case Generation Pipeline

**TL;DR**: Introduce a LangGraph `StateGraph` in a new `backend/app/ai_modules/test_case_generator/tc_graph.py` that decomposes the input into per-component chunks, generates test cases in parallel with RAG-augmented context, validates coverage against a configurable threshold, and fills gaps via a conditional loop. Supports both structured `ThreatAnalysisReport` and raw Markdown input. Legacy `gen_tc_from_threatmodel.py` is deprecated (with a warning) but not removed.

## Pipeline (7 Nodes)

```
parse_or_passthrough → decompose_threats → retrieve_tc_rag_context → generate_per_component (parallel fan-out)
    → validate_coverage → fill_gaps (conditional loop) → assemble_test_suite → END
```

## Steps

### 1. Create `tc_graph.py`

Define `TestCaseGenerationState` (TypedDict) with fields: `raw_markdown`, `input_report`, `component_map`, `per_component_test_cases`, `coverage_report`, `coverage_config`, `final_test_suite`. Add a `CoverageConfig` dataclass with a `min_threshold` float (default 1.0 for 100%), filterable by risk level (e.g., "only enforce on CRITICAL/HIGH").

### 2. Node 0 — `parse_or_passthrough` (conditional)

If input is raw Markdown, call the LLM to extract a structured `ThreatAnalysisReport` (reuse the `parse_architecture` prompt pattern from `threat_analysis_graph.py`). If input is already a `ThreatAnalysisReport`, pass through. This gives backward compatibility.

### 3. Node 1 — `decompose_threats` (pure Python)

Break the report into a `component_map`: for each component, collect its threats (with IDs, STRIDE categories), interfaces, assets, and risk levels.

### 4. Node 2 — `retrieve_tc_rag_context`

Per-component queries to `RAGService` from `core/rag_service.py` — fetch exploit patterns, CWE details, and tool command examples from the `knowledge/` directory (OWASP Top 10, CWE Top 25, MITRE ATT&CK).

### 5. Node 3 — `generate_per_component` (parallel fan-out via `ThreadPoolExecutor`)

For each component, make a focused LLM call with only that component's context + RAG results. Apply the `BaseReflectionAgent` loop per-component (smaller JSON → fewer truncation issues). Use `LLMClient` from `core/llm_client.py` instead of the duplicated `_dispatch_llm`.

### 6. Node 4 — `validate_coverage` (pure Python)

Cross-reference generated test case `threat_id`s against input threat IDs. Compute coverage % overall and per risk level. Compare against `CoverageConfig.min_threshold`.

### 7. Node 5 — `fill_gaps` (conditional edge)

If coverage < threshold, generate targeted test cases only for uncovered threats. Loop back to `validate_coverage`. Cap at 2 iterations to prevent infinite loops.

### 8. Node 6 — `assemble_test_suite` (pure Python)

Merge, deduplicate by (threat_id + tool), assign sequential IDs (`TC-001`, `TC-002`...), attach `coverage_percentage` metadata.

### 9. Create `tc_runner.py`

Orchestrator modeled on `threat_analysis_runner.py` — sync `.run()` + async `.stream()`, `AIJobManager` integration, progress callbacks at each node.

### 10. Refactor `BaseReflectionAgent` in `tc_agent.py`

Replace `_dispatch_llm` with the shared `LLMClient`. Keep the generate/validate/repair loop intact — it's now used per-component inside Node 3.

### 11. Deprecate `gen_tc_from_threatmodel.py`

Add a deprecation warning at import time and in docstrings. Route new callers through `tc_runner.py`.

### 12. Wire into API

Update `backend/app/services/ai_service.py` and relevant API routes to use the new `TestCaseRunner` with configurable coverage threshold as an optional parameter.

## Architecture Comparison

| Aspect | Current (`TestCaseAgent`) | Proposed (`tc_graph.py`) |
|--------|--------------------------|--------------------------|
| Input | Raw Markdown blob | Structured `ThreatAnalysisReport` + Markdown fallback |
| Decomposition | None | Per-component chunking |
| LLM calls | 1 monolithic | N parallel (1 per component) + gap-fill |
| RAG context | None | Per-component OWASP/CWE/MITRE queries |
| Validation | Structural only (Pydantic) | Structural + coverage cross-reference |
| Repair | Fix broken JSON | Fix broken JSON + fill uncovered threats |
| Output tokens | 8,000 (all test cases) | ~4,000 per component (focused) |
| Truncation risk | High | Low (smaller per-call payloads) |
| Coverage guarantee | None | Configurable threshold (default 100%) |

## Verification

- **Unit test**: Feed a `ThreatAnalysisReport` with 5 components, 15 threats → assert all 15 threat IDs appear in the output when threshold is 1.0.
- **Coverage metric test**: Set threshold to 0.8, remove some threats from generation → confirm pipeline stops when 80% is reached.
- **Regression**: Compare test case count and quality against current single-shot on the same Markdown input.
- **Integration**: Run full pipeline (threat model → test cases) end-to-end via the API.

## Decisions

- Both input types supported via conditional Node 0 (Markdown → parse, structured → passthrough).
- Legacy file kept with deprecation warning, not removed.
- Coverage threshold is caller-configurable via `CoverageConfig`, defaulting to 100%.
- Gap-fill loop capped at 2 iterations to prevent runaway LLM calls.
- `BaseReflectionAgent` retained but scoped to per-component validation inside the graph node.
