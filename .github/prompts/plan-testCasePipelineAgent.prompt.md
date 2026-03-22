# Plan: Goal-Oriented TestCase Pipeline Agent

The generator's current failure modes (malformed JSON, truncated output, missing required fields) stem from a single-shot, parse-or-fail approach. Replacing it with a **Reflexion-style agent loop** — generate → validate → repair with targeted feedback → retry — handles these at the source.

Per your requirement: the full pipeline (threat-model → test-case generation → scan-result parsing) is covered, but each stage is its own independent async job so any stage can be triggered in isolation from the UI or API.

---

## Architecture Overview

Three independent `Agent` classes, each following the same `generate → validate → repair loop`:

```
ThreatModelAgent  →  TestCaseAgent  →  ScanResultParserAgent
   (Stage 1)            (Stage 2)            (Stage 3)
```

Each stage: fires as its own `AIJobManager` job, polls independently, reports partial progress, can be retried in isolation.

---

## Steps

### 1. Create `backend/app/ai_modules/test_case_generator/tc_agent.py`

New sibling module. Contains:

- **`BaseReflectionAgent`** — shared abstract base with the reflexion loop: `_generate()` → `_validate()` → if errors: `_build_repair_prompt(output, errors)` → `_generate()` again, up to `max_retries=3`. Backend-agnostic using the same multi-backend dispatch pattern from `UniversalThreatModeler` (Ollama/LMStudio/OpenAI/Anthropic/Gemini etc.)

- **`ThreatModelAgent(BaseReflectionAgent)`** — wraps `threat_modeler_universal.py`. Validation checks: required Markdown sections present (`## Threats`, `## Mitigations`, `## Data Flows`), minimum threat count, threat IDs parseable. On repair, re-sends Markdown + list of missing/malformed sections.

- **`TestCaseAgent(BaseReflectionAgent)`** — wraps `gen_tc_from_threatmodel.py`. Validation: Pydantic schema check on each `test_case` object (required fields: `id`, `title`, `risk_level`, `execution.mode`, `assertions`, at least one command if `mode=automated`). On repair, sends exactly which test-case IDs failed and why (e.g. "TC-003 missing execution.tool.command[]") so the LLM fixes targeted errors without regenerating everything.

- **`ScanResultParserAgent(BaseReflectionAgent)`** — reads raw scanner JSON from `/tmp/scan_output/<id>/` and validates it against the common envelope schema (all scanners share the same `vulnerabilities[]` envelope). Detects issues like missing `severity` normalization (`CRITICAL` → `critical`), missing `recommendation` fields, malformed CVE IDs. On repair loop, asks the LLM to complete/normalize only the invalid entries rather than regenerating the full output.

### 2. Add Pydantic validation schemas inside `tc_agent.py` (or a separate `tc_schemas.py`)

- `TestCaseSchema` — mirrors the v2.0 JSON spec already used, enforces `Literal` on `risk_level` and `execution.mode`
- `ThreatModelValidation` — structural check on the Markdown sections
- `ScanResultSchema` — mirrors the scanner envelope, normalizes severity enum

### 3. Add three new API endpoints in `backend/app/api/v1/endpoints/ai_services.py`

- `POST /api/v1/ai/agent/threat-model` — runs `ThreatModelAgent` as a background `AIJobManager` job
- `POST /api/v1/ai/agent/test-cases` — runs `TestCaseAgent`, accepts `job_id` of a prior threat-model job or a raw Markdown body
- `POST /api/v1/ai/agent/parse-scan` — runs `ScanResultParserAgent`, accepts a `scan_id`
- `GET /api/v1/ai/agent/job/{job_id}` — reuses the existing `AIJobManager` polling pattern already in place for `/ai/jobs/{job_id}`

### 4. Extend `AIJobManager` in `backend/app/services/ai_job_manager.py`

Add three new `type` values: `"agent_threat_model"`, `"agent_test_cases"`, `"agent_scan_parse"`. The `partial_content` field already exists and will carry per-retry progress (e.g. `"Retry 2/3: fixing TC-003, TC-007"`).

### 5. Wire repair prompt templates inside each agent

The key differentiator from the current approach. Example for `TestCaseAgent`:

> "Your previous output had the following issues: [list]. Return ONLY the corrected JSON for the affected test cases, merged into the original structure. Do not regenerate unaffected entries."

This keeps token usage low on retries and avoids full re-generation for minor fixes.

### 6. Standalone CLI entry-point

Keep `gen_tc_from_threatmodel.py` intact. Add a `__main__` block to `tc_agent.py` so each agent is independently runnable from the terminal as well (same pattern as the existing generator).

---

## Verification

- Run `TestCaseAgent` directly against an existing threat model Markdown in `ai_modules/test_cases/` with a deliberately bad system prompt to trigger repair — confirm retry loop kicks in and produces valid JSON
- Hit `POST /api/v1/ai/agent/test-cases`, poll `/agent/job/{job_id}`, verify `partial_content` shows retry diagnostics
- Run `ScanResultParserAgent` against a saved scan result JSON from `/tmp/scan_output/` — verify severity normalization
- Existing `/api/v1/ai/test-cases/async` endpoint remains unchanged for backward compat

---

## Decisions

- **Backend-agnostic**: inherits the same `_call_llm(backend, model, prompt)` dispatch already proven in `UniversalThreatModeler` rather than picking one provider
- **New sibling module `tc_agent.py`** — `gen_tc_from_threatmodel.py` stays untouched, no regressions
- **Each pipeline stage = its own independent `AIJobManager` job**, so the UI can trigger, poll, and display them separately without coupling
- **Repair prompts target only failing entities** (not full regeneration) to keep token cost acceptable with local models like Ollama and LMStudio, which are more sensitive to prompt length and cost than OpenAI's pay-per-token models.
