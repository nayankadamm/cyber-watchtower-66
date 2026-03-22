## Plan: Production-Grade Component-Wise Threat Analysis Module

### TL;DR

Refactor the monolithic `UniversalThreatModeler` into a production-grade, modular threat analysis system using **LangGraph** for multi-step orchestration, **Qdrant** (containerized) for RAG retrieval of security knowledge + project history, and **new normalized database tables** for structured component/threat storage. The architecture text is first LLM-parsed into a structured component graph, then each component is analyzed independently, then inter-component interaction threats are identified, and finally results are aggregated. All 9 LLM backends are retained via a unified dispatch layer extracted from the current duplicated code.

**Steps**

### Phase 1: Foundation — Unified LLM Client & Structured Models

1. **Extract a unified LLM client** from the duplicated dispatch code into a new file `backend/app/ai_modules/core/llm_client.py`. Pull the 9-backend dispatch logic currently duplicated across `UniversalThreatModeler.generate_analysis()`, `generate_analysis_stream()`, `BaseReflectionAgent._dispatch_llm()`, and inline code in `ai_services.py`. This class (`LLMClient`) should:
   - Accept backend config via a Pydantic `LLMConfig` model
   - Have `complete(prompt, system_prompt) -> str` and `stream(prompt, system_prompt) -> Generator[str]` methods
   - Handle connection checks, retries with exponential backoff, and `logging.getLogger(__name__)` logs at DEBUG/INFO/ERROR levels
   - Support structured output (JSON mode) where backends allow it

2. **Define Pydantic domain models** in `backend/app/ai_modules/threat_modeler/models.py`:
   - `ArchitectureComponent` — `name`, `type` (enum: Service, Database, Gateway, External, User, Queue, Cache, etc.), `description`, `technology`, `trust_zone`, `data_classification`
   - `ComponentInterface` — `source_component`, `target_component`, `protocol`, `port`, `data_types[]`, `authentication_method`, `encryption`
   - `Asset` — `name`, `type` (Data, System, Person, Intangible), `owner_component`, `sensitivity` (enum), `description`
   - `AttackSurface` — `component`, `surface_type` (enum: NetworkEndpoint, API, UI, FileSystem, Database, MessageQueue), `exposure` (Internal/External/Both), `authentication_required`, `description`
   - `Threat` — `id`, `title`, `description`, `stride_category`, `affected_components[]`, `attack_vector`, `preconditions`, `impact`, `likelihood`, `risk_level`, `cwe_id`, `mitre_technique_id`
   - `SecurityControl` — `id`, `title`, `control_type` (Preventive/Detective/Corrective), `description`, `addresses_threats[]`, `implementation_status` (Existing/Missing/Partial)
   - `DesignFlaw` — `id`, `title`, `description`, `affected_components[]`, `severity`, `recommendation`
   - `Mitigation` — `threat_id`, `control_id`, `description`, `residual_risk`, `priority`
   - `ComponentAnalysisResult` — `component`, `assets[]`, `attack_surfaces[]`, `threats[]`, `design_flaws[]`, `security_controls[]`
   - `InteractionAnalysisResult` — `source`, `target`, `interface`, `threats[]`, `design_flaws[]`
   - `ThreatAnalysisReport` — top-level aggregate: `components[]`, `interactions[]`, `threat_summary`, `risk_matrix`, `prioritized_mitigations[]`

3. **Create new database models** in `backend/app/models/threat_analysis.py`:
   - `ThreatAnalysis` table — FK to `users`, FK to `threat_reports` (optional), `architecture_text`, `status`, `created_at`, stores the JSON snapshot as `report_json` (Text/JSON column)
   - `AnalyzedComponent` table — FK to `ThreatAnalysis`, fields matching `ArchitectureComponent`
   - `AnalyzedInterface` table — FK to source/target `AnalyzedComponent`
   - `AnalyzedThreat` table — FK to `ThreatAnalysis`, many-to-many to `AnalyzedComponent`, all `Threat` fields
   - `AnalyzedControl` table — FK to `ThreatAnalysis`, many-to-many to `AnalyzedThreat`
   - Register these in `backend/app/models/__init__.py` and create an Alembic migration

### Phase 2: RAG Infrastructure — Qdrant + Knowledge Ingestion

4. **Add Qdrant to docker-compose** in `backend/docker-compose.yml`:
   ```yaml
   qdrant:
     image: qdrant/qdrant:latest
     container_name: cyber-watchtower-qdrant
     ports: ["6333:6333", "6334:6334"]
     volumes: [qdrant_data:/qdrant/storage]
   ```

5. **Create RAG service** at `backend/app/ai_modules/core/rag_service.py`:
   - `RAGService` class wrapping `qdrant-client` Python SDK
   - Collections: `security_knowledge` (OWASP, MITRE ATT&CK, CWE, NIST guidelines), `project_history` (past threat reports and architectures from DB)
   - Methods: `ingest_documents(docs, collection)`, `query(text, collection, top_k) -> List[Document]`, `ingest_security_kb()` (one-time bootstrap from bundled JSON/markdown files)
   - Embedding: use `sentence-transformers/all-MiniLM-L6-v2` (lightweight, runs on CPU) via `sentence-transformers` library, or delegate to the configured LLM backend for embeddings where supported
   - Add `qdrant-client` and `sentence-transformers` to `backend/requirements.txt`

6. **Bundle security knowledge base** in `backend/app/ai_modules/knowledge/`:
   - `owasp_top10.json` — OWASP Top 10 threats with descriptions, examples, mitigations
   - `mitre_attack_techniques.json` — relevant MITRE ATT&CK techniques (enterprise matrix subset)
   - `cwe_top25.json` — CWE Top 25 most dangerous software weaknesses
   - `nist_controls.json` — NIST 800-53 control families relevant to threat modeling
   - A bootstrap script/CLI command to ingest these into Qdrant on first run

7. **Auto-ingest project history**: After each threat analysis completes and is saved, index the report content + source architecture into the `project_history` collection for future RAG retrieval.

### Phase 3: LangGraph Orchestration — The Core Pipeline

8. **Add LangGraph dependency**: Add `langgraph>=0.2.0` and `langchain-core>=0.3.0` to `backend/requirements.txt`. LangGraph is used purely for workflow orchestration (not LangChain's LLM wrappers — we keep our own `LLMClient`).

9. **Create the threat analysis graph** at `backend/app/ai_modules/threat_modeler/threat_analysis_graph.py`:
   
   **Graph State** (`TypedDict`):
   - `architecture_text: str`
   - `components: List[ArchitectureComponent]`
   - `interfaces: List[ComponentInterface]`
   - `component_analyses: Dict[str, ComponentAnalysisResult]`
   - `interaction_analyses: List[InteractionAnalysisResult]`
   - `rag_context: Dict[str, str]` — retrieved knowledge per component
   - `report: ThreatAnalysisReport`
   - `errors: List[str]`
   - `log: List[str]` — debug trace
   
   **Nodes** (each is a function receiving state, returning partial state update):
   
   - **`parse_architecture`** — LLM call to extract structured `components[]` and `interfaces[]` from raw architecture text. Prompt instructs the LLM to output JSON matching the Pydantic schema. Uses `LLMClient` with JSON mode. Validates output against `ArchitectureComponent` / `ComponentInterface` models. Logs: `"[PARSE] Extracted {n} components and {m} interfaces"`.
   
   - **`retrieve_rag_context`** — For each extracted component, queries Qdrant's `security_knowledge` collection with the component type + technology. Also queries `project_history` for similar past analyses. Assembles per-component context snippets. Logs: `"[RAG] Retrieved {n} relevant docs for component {name}"`.
   
   - **`analyze_component`** — **Fan-out node**: For each component, issues an independent LLM call with a prompt that includes: (a) the component details, (b) its interfaces, (c) RAG-retrieved context, (d) domain/compliance context. Prompt asks for: assets, attack surfaces, access vectors, attack vectors, STRIDE threats, design flaws, existing/missing security controls. Output validated against `ComponentAnalysisResult`. Logs: `"[COMPONENT] Analyzing {component.name} — {component.type}"`. Uses `asyncio.gather` for parallel execution across components.
   
   - **`analyze_interactions`** — For each interface (component pair), issues an LLM call analyzing the *interaction* between those two components: trust boundary crossings, data flow threats, protocol vulnerabilities, authentication gaps, injection points at the boundary. Output validated against `InteractionAnalysisResult`. Logs: `"[INTERACTION] Analyzing {source} <-> {target} via {protocol}"`.
   
   - **`identify_design_flaws`** — Aggregates all component + interaction analyses and issues a synthesizing LLM call to identify systemic design flaws (missing defense-in-depth, single points of failure, trust boundary violations, missing security controls at architectural level). RAG context for architectural security patterns is retrieved here. Logs: `"[DESIGN] Identifying architectural design flaws"`.
   
   - **`generate_mitigations`** — For all identified threats and design flaws, generates prioritized mitigations with RAG-augmented security control recommendations. Maps mitigations to specific components and interfaces. Logs: `"[MITIGATE] Generating mitigations for {n} threats"`.
   
   - **`aggregate_report`** — Assembles the final `ThreatAnalysisReport` from all node outputs: component analyses, interaction analyses, overall risk matrix, prioritized threat list, mitigation roadmap. Logs: `"[REPORT] Aggregated report: {n} threats, {m} controls, {k} design flaws"`.
   
   **Edges**: `parse_architecture` → `retrieve_rag_context` → `analyze_component` (fan-out) → `analyze_interactions` → `identify_design_flaws` → `generate_mitigations` → `aggregate_report`
   
   **Error handling**: Each node catches LLM failures and appends to `state["errors"]`. If `parse_architecture` fails, the graph short-circuits to an error report. Individual component analysis failures are logged but don't block other components.

10. **Create the graph runner** at `backend/app/ai_modules/threat_modeler/threat_analysis_runner.py`:
    - `ThreatAnalysisRunner` class that compiles the LangGraph graph, provides `run(architecture_text, config) -> ThreatAnalysisReport` and `run_stream(architecture_text, config) -> AsyncGenerator` methods
    - Accepts `LLMConfig`, domain, compliance, framework preferences
    - Integrates with `AIJobManager` for progress tracking (percentage-based: parse=10%, RAG=20%, components=20-70% proportional, interactions=70-85%, design=85-90%, mitigations=90-95%, report=95-100%)
    - Handles DB persistence of the final report via the new models

### Phase 4: Prompt Engineering — Structured, Specific Prompts

11. **Create a prompt template system** at `backend/app/ai_modules/core/prompt_templates.py`:
    - `PromptTemplate` class with `render(**kwargs) -> str` method
    - Templates stored as string constants with named placeholders
    - Templates for each graph node: `PARSE_ARCHITECTURE_PROMPT`, `ANALYZE_COMPONENT_PROMPT`, `ANALYZE_INTERACTION_PROMPT`, `IDENTIFY_DESIGN_FLAWS_PROMPT`, `GENERATE_MITIGATIONS_PROMPT`

12. **Key prompt design for `ANALYZE_COMPONENT_PROMPT`** — the core per-component prompt should instruct the LLM to output structured JSON for:
    - **Assets**: What data/resources does this component own/process?
    - **Attack Surfaces**: Network endpoints, APIs, UIs, file systems, message queues — what's exposed?
    - **Access Vectors**: How can an attacker reach this component? (network, local, adjacent, physical)
    - **Attack Vectors**: Specific attack techniques applicable (SQLi, XSS, SSRF, privilege escalation, etc.)
    - **STRIDE Threats**: One or more threats per STRIDE category, with likelihood/impact
    - **Design Flaws**: Missing input validation, hardcoded secrets, lack of encryption, etc.
    - **Security Controls**: What's in place (from the architecture) and what's missing
    - **Mitigations**: Specific countermeasures for each identified threat

### Phase 5: API Integration

13. **Create new API endpoints** in a new file `backend/app/api/v1/endpoints/threat_analysis.py` (keeping the existing `ai_services.py` unchanged for backward compatibility):
    - `POST /api/v1/threat-analysis/run` — Trigger full component-wise analysis (async, returns job_id)
    - `POST /api/v1/threat-analysis/stream` — SSE streaming of analysis progress and results
    - `GET /api/v1/threat-analysis/{id}` — Get completed analysis report
    - `GET /api/v1/threat-analysis/{id}/components` — List analyzed components
    - `GET /api/v1/threat-analysis/{id}/components/{component_id}/threats` — Threats for a specific component
    - `GET /api/v1/threat-analysis/{id}/interactions` — Inter-component threat analysis
    - `GET /api/v1/threat-analysis/{id}/mitigations` — Prioritized mitigations
    - `DELETE /api/v1/threat-analysis/{id}` — Delete analysis

14. **Register the new router** in `backend/app/main.py` alongside existing routers.

15. **Create Pydantic request/response schemas** in `backend/app/schemas/threat_analysis.py` matching the domain models from step 2.

### Phase 6: Logging & Observability

16. **Replace all `print(..., file=sys.stderr)` calls** across the AI modules with Python `logging` module:
    - Configure a `threat_analysis` logger with structured format: `"%(asctime)s [%(name)s] %(levelname)s: %(message)s"`
    - DEBUG: LLM prompt snippets (first 200 chars), response lengths, RAG query results
    - INFO: Node entry/exit, component count, threat count, timing
    - WARNING: RAG retrieval returned <3 results, LLM response truncated, parse validation warnings
    - ERROR: LLM failures, JSON parse failures, DB write failures
    - Keep the existing `print` statements in `UniversalThreatModeler` untouched (backward compat)

### Phase 7: Dependencies & Docker

17. **Update `backend/requirements.txt`** — add:
    - `langgraph>=0.2.0`
    - `langchain-core>=0.3.0`
    - `qdrant-client>=1.12.0`
    - `sentence-transformers>=3.0.0`

18. **Update `backend/docker-compose.yml`** — add the Qdrant service and `qdrant_data` volume.

19. **Add a bootstrap command** — a CLI script or FastAPI startup event that checks if Qdrant collections exist, and if not, runs the security knowledge base ingestion.

### Verification

- **Unit tests**: Test each LangGraph node independently with mocked `LLMClient` responses — verify Pydantic validation, error handling, state transitions
- **Integration test**: Run the full graph against the sample architectures in `input/simple_architecture.md` and `input/sample_architecture_v2.md` with a live Ollama backend
- **RAG test**: Verify that querying Qdrant for "SQL injection" returns OWASP/CWE/MITRE content
- **API test**: Hit `POST /api/v1/threat-analysis/run` with a sample architecture, poll for completion, then verify the response contains structured components, threats, and mitigations
- **DB test**: Verify Alembic migration creates new tables, and analysis results are persisted and queryable
- **Docker test**: `docker-compose up -d` brings up Qdrant alongside existing services; bootstrap ingestion runs on first start
- **Logging test**: Verify DEBUG logs show LLM call details, INFO logs show pipeline progress, and no `print()` statements leak to stdout in the new module

### Decisions

- **LangGraph over custom async**: Chose LangGraph for declarative graph definition, built-in state management, checkpoint/resume capability, and future support for human-in-the-loop reviews
- **Qdrant over ChromaDB**: Chose containerized Qdrant for production-grade durability, filtering capabilities, and consistency with the existing Docker-based deployment model
- **Skip MCP for now**: REST API is sufficient; MCP can be layered on later if external AI agent integration is needed
- **LLM-based architecture parsing**: More robust than regex/keyword parsing for varied architecture formats; validated against Pydantic models for reliability
- **New API endpoints (not modifying existing)**: Backward compatibility with current frontend; new endpoints can be adopted incrementally
- **JSON snapshot + normalized tables**: Fast retrieval via JSON blob for the full report, plus queryable normalized tables for component-level queries and cross-analysis comparisons
