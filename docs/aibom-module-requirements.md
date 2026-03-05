# AI Bill of Materials Generator — Module Integration Requirements
> **Coding Agent Prompt & Technical Specification**  
> Stack: Node.js · TypeScript · PostgreSQL · MongoDB  
> BOM Standard: CycloneDX 1.6  
> Version: 1.0 | Date: 2026-02-26

---

## Document Meta

| Field | Value |
|---|---|
| Document Type | Coding Agent Prompt / PRD |
| Target Module | `aibom-generator` |
| Stack | Node.js · TypeScript · PostgreSQL / MongoDB |
| BOM Standard | CycloneDX 1.6 |
| Reference Model | Allen Institute for AI — OLMo-3-1025-7B |
| Version | 1.0 |

---

## 1. Overview & Objective

**Goal:** Add a self-contained `aibom-generator` module to the existing Node.js / TypeScript project. The module must generate fully-compliant **CycloneDX 1.6 AI Bills of Materials (AI BOM)** for machine-learning models by pulling data from multiple sources, enriching it with domain knowledge, validating it against the spec, and persisting + serving it via REST.

> **Design Principle:** The OWASP AIBOM Generator only scrapes the Hugging Face `config.json` and produces a thin, often incorrect BOM — wrong component types, HF class names used as architecture descriptions, invalid CycloneDX enums, non-UUID serial numbers, and duplicate properties. This module treats the OWASP output as a raw starting signal, then applies multi-source enrichment, schema validation, and discrepancy detection to produce audit-grade AI BOMs.

---

## 2. Key Terms

| Term | Definition |
|---|---|
| AI BOM | AI Bill of Materials — a machine-readable supply chain document for AI/ML models following the CycloneDX 1.6 specification |
| CycloneDX 1.6 | Open SBOM/AI BOM standard by OWASP. Adds `machine-learning-model` component type and `modelCard` schema |
| PURL | Package URL — unique identifier for software/model components e.g. `pkg:huggingface/allenai/Olmo-3-1025-7B@3.0` |
| modelCard | CycloneDX 1.6 extension inside a component capturing `modelParameters`, `datasets`, `quantitativeAnalysis`, and `considerations` |
| Enrichment | Augmenting a base BOM (e.g. OWASP output) with data from HF API, technical report PDFs, and manual input |
| Discrepancy | A field value that is incorrect, a non-spec enum value, or an internal inconsistency within the same BOM document |
| OWASP Generator | The existing open-source OWASP AIBOM Generator tool (v1.0.0) used as one input signal |

---

## 3. Module Scope

### 3.1 In Scope

- TypeScript module integrated into the existing Node.js project as a feature-isolated directory: `src/modules/aibom/`
- Four data ingestion adapters: Hugging Face API, manual JSON upload, PDF technical report parser, OWASP AIBOM Generator enricher
- CycloneDX 1.6 BOM builder with full `modelCard` support (all schema fields)
- Schema validator and discrepancy detector comparing generated BOM against known-correct values
- REST API layer (Express/Fastify — match existing project router pattern) exposing CRUD + generation endpoints
- Dual-database persistence: PostgreSQL (structured metadata + relations) and MongoDB (raw BOM JSON documents)
- CycloneDX 1.6 JSON file export
- Unit + integration tests (Jest) with ≥80% coverage on module code

### 3.2 Out of Scope

- Frontend / UI — API only
- SBOM generation for non-AI software components
- CycloneDX XML output format (JSON only)
- Authentication / authorization — assume existing project auth middleware applies
- Real-time model monitoring or drift detection

---

## 4. Module Architecture

### 4.1 Directory Structure

Add the following inside the existing project. Do not modify files outside these paths except to mount the new router in the existing main router file.

```
src/
  modules/
    aibom/
      adapters/
        hf.adapter.ts               # Hugging Face API scraper
        owasp.adapter.ts            # OWASP generator runner + response parser
        pdf.adapter.ts              # Technical report PDF parser
        manual.adapter.ts           # Manual JSON upload handler
      builder/
        bom.builder.ts              # CycloneDX 1.6 BOM assembler
        modelcard.builder.ts        # modelCard sub-document builder
        enricher.ts                 # Multi-source enrichment orchestrator
      validator/
        schema.validator.ts         # CycloneDX 1.6 JSON schema validation (AJV)
        discrepancy.detector.ts     # Field-level discrepancy detection rules
        enum.maps.ts                # Valid CycloneDX enum values per field
      persistence/
        postgres.repo.ts            # PostgreSQL repository (metadata + relations)
        mongo.repo.ts               # MongoDB repository (raw BOM JSON)
        db.types.ts                 # Shared DB types
      routes/
        aibom.router.ts             # Express/Fastify route definitions
        aibom.controller.ts         # Request handlers
        aibom.dto.ts                # Request/response DTOs (zod or class-validator)
      types/
        cyclonedx.types.ts          # Full CycloneDX 1.6 TypeScript interfaces
        aibom.types.ts              # Module-internal types
      utils/
        uuid.ts                     # UUID v4 generation
        purl.ts                     # PURL construction + validation helpers
        hash.ts                     # SHA-256 hashing of model shards
      __tests__/
        adapters/                   # Unit tests per adapter
        builder/                    # Unit tests for builder + enricher
        validator/                  # Unit tests for discrepancy detector
        e2e/                        # Integration / e2e tests
      index.ts                      # Module barrel export
  config/
    aibom.config.ts                 # Module config (env vars, defaults)
migrations/
  YYYYMMDD_create_aibom_tables.sql
docs/
  aibom-module.md                   # Module-level documentation
```

### 4.2 Data Flow

End-to-end flow for generating an AI BOM from a Hugging Face model ID:

1. **Input** — Client sends `POST /api/aibom/generate` with `{ modelId, sources[], arXivId?, manualInput? }`
2. **Adapters run in parallel** — HF API adapter, OWASP adapter, PDF adapter (if arXiv URL provided), Manual JSON (if uploaded)
3. **Enricher merges** — Takes all adapter outputs, applies priority rules (`manual > pdf > hf > owasp`), resolves field conflicts
4. **BOM Builder** — Constructs CycloneDX 1.6 compliant JSON from enriched data, generates UUID `serialNumber`, PURL, hashes
5. **Validator** — Validates against CycloneDX 1.6 JSON schema; runs discrepancy detector; flags issues with severity + fix suggestions
6. **Persistence** — Saves structured metadata to PostgreSQL; saves raw BOM JSON to MongoDB; returns `bomId`
7. **Response** — Returns `{ bomId, bom: CycloneDX16JSON, validationReport: { issues[], score } }`

---

## 5. Data Ingestion Adapters

### 5.1 Hugging Face API Adapter (`hf.adapter.ts`)

Scrape the Hugging Face Hub API **and** model card README to extract BOM-relevant data. Go beyond `config.json` — the OWASP generator only reads `config.json`, which is why it produces shallow, incorrect BOMs.

#### 5.1.1 Endpoints to Call

| HF Endpoint | BOM Fields Populated |
|---|---|
| `GET /api/models/{modelId}` | `name`, `version`, `author`, `license`, `tags`, `pipeline_tag`, `cardData` |
| `GET /{modelId}/resolve/main/config.json` | `architectures[]`, `model_type`, `hidden_size`, `num_hidden_layers`, `num_attention_heads`, `vocab_size`, `max_position_embeddings` |
| `GET /{modelId}/resolve/main/README.md` | `description`, `datasets`, `metrics`, `limitations`, `biases`, `intended_uses`, `training details`, `citation` |
| `GET /api/models/{modelId}/siblings` | File list for hash verification — get `sha256` of model shards |
| `GET /{modelId}/resolve/main/tokenizer_config.json` | Tokenizer type, vocabulary size, special tokens |
| `GET /{modelId}/resolve/main/generation_config.json` | Context window, temperature defaults, output format |

#### 5.1.2 Field Mapping & Correction Rules

These are the **exact errors the OWASP generator makes** — apply these corrections when mapping HF API responses to CycloneDX fields:

| HF API Value | OWASP (Wrong) | Correct CycloneDX Value |
|---|---|---|
| `architectures[0]` class name e.g. `"Olmo3ForCausalLM"` | Used directly as `modelArchitecture` | Map via `architectureClassMap` to human-readable string |
| `model_type` | Used directly as `architectureFamily` | Map via `architectureFamilyMap` to CycloneDX enum value |
| `pipeline_tag` output format | `"generated-text"` (HF pipeline tag — **invalid CycloneDX enum**) | Always map to `"text"` for text-generation models |
| No version in HF repo | `"1.0"` (hardcoded default) | Parse from model card YAML front matter or tags. Fall back to `"unversioned"` — **NEVER default to `"1.0"`** |
| `author.name` + `license` known | `"NOASSERTION"` for copyright | Derive: `"© {author org}"`. Only use `NOASSERTION` if genuinely unknown |
| BOM subject in `metadata.component` | `type: "application"` | Always `type: "machine-learning-model"` |
| `serialNumber` | Non-UUID string like `"urn:uuid:allenai-Olmo-3-1025-7B"` | Generate valid UUID v4: `urn:uuid:{uuidv4()}` |

#### 5.1.3 Architecture Family Mapping

```typescript
// src/modules/aibom/utils/architecture.maps.ts

export const architectureFamilyMap: Record<string, string> = {
  // Decoder-only (LLaMA-family)
  'llama':     'llama',
  'mistral':   'llama',
  'olmo':      'llama',
  'olmo3':     'llama',
  'qwen2':     'llama',
  'phi':       'llama',
  'falcon':    'llama',
  'mpt':       'llama',
  // GPT-family
  'opt':       'gpt',
  'gpt2':      'gpt',
  'gptj':      'gpt',
  'gpt_neox':  'gpt',
  // Encoder-decoder
  't5':        't5',
  'mt5':       't5',
  'bart':      'bert',
  // Encoder-only
  'bert':      'bert',
  'roberta':   'bert',
  'deberta':   'bert',
  // Diffusion / generative
  'unet2d':    'diffusion',
  'vae':       'vae',
  // MoE
  'mixtral':   'mixture-of-experts',
  // Default — only if nothing else matches
  'default':   'transformer',
};

// Map HF class names → human-readable architecture descriptions
export const architectureClassMap: Record<string, string> = {
  'OlmoForCausalLM':                    'Dense Decoder-Only Transformer (OLMo)',
  'Olmo3ForCausalLM':                   'Dense Decoder-Only Transformer (OLMo 3 — SWA + RMSNorm + QK-norm + RoPE)',
  'LlamaForCausalLM':                   'Dense Decoder-Only Transformer (LLaMA)',
  'MistralForCausalLM':                 'Dense Decoder-Only Transformer with Sliding Window Attention (Mistral)',
  'MixtralForCausalLM':                 'Sparse Mixture-of-Experts Decoder-Only Transformer (Mixtral)',
  'GPTNeoXForCausalLM':                 'Dense Decoder-Only Transformer (GPT-NeoX)',
  'GPT2LMHeadModel':                    'Dense Decoder-Only Transformer (GPT-2)',
  'T5ForConditionalGeneration':         'Encoder-Decoder Transformer (T5)',
  'BertForMaskedLM':                    'Encoder-Only Transformer (BERT)',
  'RobertaForMaskedLM':                 'Encoder-Only Transformer (RoBERTa)',
  'BartForConditionalGeneration':       'Encoder-Decoder Transformer (BART)',
  'Qwen2ForCausalLM':                   'Dense Decoder-Only Transformer (Qwen2)',
  'PhiForCausalLM':                     'Dense Decoder-Only Transformer (Phi)',
  'FalconForCausalLM':                  'Dense Decoder-Only Transformer (Falcon)',
};
```

---

### 5.2 OWASP AIBOM Adapter (`owasp.adapter.ts`)

Run the OWASP AIBOM Generator and consume its output as a **lowest-priority starting signal only**. The adapter must pipe output through the discrepancy detector and only retain fields that pass validation.

#### 5.2.1 Integration

```typescript
// Option A: CLI subprocess
import { execFile } from 'child_process';
const owaspRaw: string = await runOwaspCli(modelId);  // returns JSON string

// Option B: HTTP (if OWASP exposes an endpoint in your setup)
const owaspRaw = await fetch(`${config.OWASP_AIBOM_API_URL}/generate?model=${modelId}`);

// Always validate before merging — never trust OWASP output directly
const owaspBom = JSON.parse(owaspRaw);
const report   = await discrepancyDetector.run(owaspBom);
const safeBom  = stripInvalidFields(owaspBom, report.issues.filter(i => i.severity === 'ERROR'));
// Merge safeBom at LOWEST priority in enricher
```

#### 5.2.2 Known OWASP Bugs to Auto-Correct

The following confirmed bugs (identified by comparing OWASP output against the OLMo 3 gold-standard BOM) must be **automatically corrected** by this adapter before the output is passed to the enricher:

| Bug ID | OWASP Bug | Auto-Correction |
|---|---|---|
| BUG-01 | `outputs[].format = "generated-text"` (invalid CycloneDX enum) | Replace with `"text"` |
| BUG-02 | `metadata.component.type = "application"` | Replace with `"machine-learning-model"` |
| BUG-03 | `serialNumber = "urn:uuid:{name-string}"` (not a valid UUID) | Regenerate as valid UUID v4 |
| BUG-04 | `version = "1.0"` or `"1.0.0"` when no explicit version exists | Set to `null`; let HF or manual provide real version |
| BUG-05 | Duplicate keys in `metadata.properties[]` array | Deduplicate keeping last occurrence; emit warning log |
| BUG-06 | `architectureFamily = "transformer"` (too generic) | Re-derive from `architectureFamilyMap` using `model_type` |
| BUG-07 | `modelArchitecture` = HF class name e.g. `"Olmo3ForCausalLM"` | Re-derive from `architectureClassMap` or set to `null` |
| BUG-08 | Inverted dependency: `wrapper-ref → model-ref` | Rebuild dependency graph: `model → libraries` |
| BUG-09 | `description = "No description available"` | Set to `null`; pull from HF README or manual input |
| BUG-10 | `copyright = "NOASSERTION"` when org and license are known | Derive from `author.name` + `license` fields |

---

### 5.3 PDF Technical Report Adapter (`pdf.adapter.ts`)

Parse arXiv PDFs or uploaded technical report PDFs to extract high-fidelity BOM fields not available via the HF API — benchmark scores, exact architecture details, training compute, dataset descriptions, and ethical considerations.

#### 5.3.1 PDF Parsing Strategy

- **Library:** Use `pdf-parse` for text extraction. Fall back to `pdfjs-dist` for complex/large PDFs.
- **arXiv integration:** Accept arXiv URL or bare ID. Auto-download from `https://arxiv.org/pdf/{id}.pdf`.
- **Section detection:** Match section headers via regex. Sections to target: `Abstract`, `Model Architecture`, `Training Data`, `Evaluation`, `Limitations`, `Broader Impacts`, `Ethical Considerations`, `Appendix`.
- **Table extraction:** Detect benchmark result tables by row/column patterns; extract metric name + numeric score pairs.

#### 5.3.2 Fields Extractable from Technical Reports

| BOM Field | Extraction Regex / Strategy |
|---|---|
| `modelParameters.parameters` | `/([0-9]+(?:\.[0-9]+)?)\s*[Bb](?:illion)?\s*param/i` |
| `modelParameters.contextWindow` | `/context[\s-]*(?:window\|length)[\s:=]*([0-9,]+)\s*tokens/i` |
| `modelParameters.architectureFamily` | Match known family keywords in Architecture section |
| `modelParameters.fineTuningType` | Match: `RLHF`, `DPO`, `LoRA`, `QLoRA`, `SFT`, `instruction-tuned` |
| `datasets[].name` | Extract from "Training Data" section; match known dataset names |
| `datasets[].contents` | Sentence(s) following dataset name in training data section |
| `quantitativeAnalysis.performanceMetrics[]` | Table extraction: benchmark name + numeric score |
| `considerations.technicalLimitations[]` | Bullet points from "Limitations" section |
| `considerations.ethicalConsiderations[]` | Extract from "Broader Impact" or "Ethics" section |
| `properties["ai:training:compute"]` | `/([0-9.e+]+)\s*FLOPs/i` or GPU-hours pattern |
| `properties["ai:training:hardware"]` | Match GPU/TPU model names in training details |
| `properties["ai:data:knowledge-cutoff"]` | Date patterns in data description sections |
| `properties["ai:training:co2e"]` | `/([0-9.]+)\s*tCO2e/i` |

---

### 5.4 Manual JSON Input Adapter (`manual.adapter.ts`)

Accept a user-uploaded JSON payload that directly provides BOM field values. **Manual input has the highest priority in the enrichment merge** — it always overrides other sources for fields that are explicitly provided.

#### 5.4.1 Accepted Input Schema

```typescript
// src/modules/aibom/types/aibom.types.ts

export interface ManualBomInput {
  modelId:              string;                    // required
  version?:             string;
  description?:         string;
  architectureFamily?:  CycloneDXArchFamily;       // must be valid CycloneDX enum
  modelArchitecture?:   string;                    // human-readable, not HF class name
  parameters?:          string;                    // e.g. '7B', '70B', '175B'
  contextWindow?:       number;
  fineTuningType?:      CycloneDXFinetuneType;     // must be valid CycloneDX enum
  quantizationLevel?:   CycloneDXQuantLevel;       // must be valid CycloneDX enum
  datasets?:            Partial<CycloneDXDataset>[];
  performanceMetrics?:  CycloneDXMetric[];
  properties?:          Record<string, string>;
  considerations?:      Partial<CycloneDXConsiderations>;
  hashes?:              CycloneDXHash[];
  arXivId?:             string;                    // triggers PDF adapter
}
```

Apply `class-validator` or `zod` schema validation on all provided fields before accepting. Reject with field-level error messages on any validation failure — never silently accept invalid enum values.

---

## 6. CycloneDX 1.6 TypeScript Interfaces

Define all interfaces in `src/modules/aibom/types/cyclonedx.types.ts`. These are the authoritative type definitions the entire module must use.

```typescript
// ── Top-level BOM ─────────────────────────────────────────────────────────────

export interface CycloneDX16Bom {
  bomFormat:       'CycloneDX';
  specVersion:     '1.6';
  serialNumber:    `urn:uuid:${string}`;   // must be valid UUID v4
  version:         number;                 // integer; start at 1
  metadata:        BomMetadata;
  components:      BomComponent[];
  services?:       BomService[];
  dependencies:    BomDependency[];
  vulnerabilities?: BomVulnerability[];
  annotations?:    BomAnnotation[];
}

// ── Metadata ──────────────────────────────────────────────────────────────────

export interface BomMetadata {
  timestamp:   string;                // ISO 8601 UTC
  tools?:      { components: ToolComponent[] };
  authors?:    { name: string; email?: string }[];
  component:   BomComponent;          // the BOM subject — type MUST be 'machine-learning-model'
  licenses?:   { expression: string }[];
  properties?: BomProperty[];
}

// ── Component ─────────────────────────────────────────────────────────────────

export type ComponentType =
  | 'machine-learning-model'   // ← always use this for AI models
  | 'library'
  | 'framework'
  | 'data'
  | 'container'
  | 'device'
  | 'firmware'
  | 'file'
  | 'service';
  // NOTE: 'application' is a valid CycloneDX type but NEVER correct for an AI model component

export interface BomComponent {
  type:               ComponentType;
  'bom-ref':          string;
  supplier?:          { name: string; url?: string[] };
  author?:            string;
  publisher?:         string;
  name:               string;
  version?:           string;
  description?:       string;
  scope?:             'required' | 'optional' | 'excluded';
  hashes?:            CycloneDXHash[];
  licenses?:          { expression: string }[];
  purl?:              string;
  cpe?:               string;
  externalReferences?: ExternalReference[];
  modelCard?:         ModelCard;       // AI-specific extension
}

// ── Model Card ────────────────────────────────────────────────────────────────

export interface ModelCard {
  modelParameters?:     ModelParameters;
  quantitativeAnalysis?: QuantitativeAnalysis;
  considerations?:      ModelConsiderations;
  properties?:          BomProperty[];
}

export interface ModelParameters {
  task?:               CycloneDXTask;
  architectureFamily?: CycloneDXArchFamily;
  modelArchitecture?:  string;
  fineTuningType?:     CycloneDXFinetuneType;
  quantizationLevel?:  CycloneDXQuantLevel;
  contextWindow?:      number;
  parameters?:         string;
  inputs?:             { format: CycloneDXIOFormat; description?: string }[];
  outputs?:            { format: CycloneDXIOFormat; description?: string }[];
  datasets?:           CycloneDXDataset[];
}

// ── CycloneDX Enums ───────────────────────────────────────────────────────────

export type CycloneDXTask =
  | 'text-classification' | 'text-generation' | 'text-summarization'
  | 'translation' | 'question-answering' | 'named-entity-recognition'
  | 'sentiment-analysis' | 'image-classification' | 'object-detection'
  | 'image-segmentation' | 'image-generation' | 'image-captioning'
  | 'visual-question-answering' | 'audio-classification' | 'speech-recognition'
  | 'speech-synthesis' | 'tabular-classification' | 'tabular-regression'
  | 'recommendation' | 'reinforcement-learning' | 'embedding'
  | 'code-generation' | 'fill-mask';

export type CycloneDXArchFamily =
  | 'transformer' | 'cnn' | 'rnn' | 'lstm' | 'gru' | 'gan' | 'vae'
  | 'diffusion' | 'mamba' | 'mixture-of-experts' | 'bert' | 'gpt'
  | 't5' | 'llama' | 'mistral' | 'stable-diffusion';

export type CycloneDXFinetuneType =
  | 'none' | 'fine-tuned' | 'instruction-tuned' | 'rlhf' | 'dpo'
  | 'lora' | 'qlora' | 'adapter';

export type CycloneDXQuantLevel =
  | 'none' | 'int8' | 'int4' | 'fp16' | 'bf16' | 'fp32'
  | 'gptq' | 'awq' | 'gguf';

// CRITICAL: 'generated-text' is NOT a valid CycloneDX output format
// The OWASP generator incorrectly uses HF pipeline tags here
export type CycloneDXIOFormat =
  | 'text' | 'image' | 'audio' | 'video' | 'structured-data'
  | 'label' | 'embedding' | 'probability';

export type CycloneDXHashAlg =
  | 'MD5' | 'SHA-1' | 'SHA-256' | 'SHA-384' | 'SHA-512'
  | 'SHA3-256' | 'BLAKE2b-256';

// ── Dataset ───────────────────────────────────────────────────────────────────

export interface CycloneDXDataset {
  type:            'training' | 'testing' | 'validation' | 'fine-tuning' | 'reinforcement-learning';
  name:            string;
  contents?:       string;
  classification:  'public' | 'private' | 'proprietary' | 'restricted' | 'internal';
  sensitiveData?:  string[];
  governance?:     DataGovernance;
}

export interface DataGovernance {
  custodians?: { organization: { name: string } }[];
  stewards?:   { organization: { name: string } }[];
  owners?:     { organization: { name: string } }[];
}

// ── Quantitative Analysis ─────────────────────────────────────────────────────

export interface QuantitativeAnalysis {
  performanceMetrics?: CycloneDXMetric[];
}

export type CycloneDXMetricType =
  | 'accuracy' | 'f1-score' | 'precision' | 'recall' | 'auc-roc'
  | 'bleu' | 'rouge' | 'perplexity' | 'mse' | 'mae' | 'r2'
  | 'ndcg' | 'mrr' | 'latency-p50' | 'latency-p99' | 'throughput';

export interface CycloneDXMetric {
  type:                CycloneDXMetricType;
  value:               number;
  slice?:              string;
  confidenceInterval?: { lowerBound: number; upperBound: number };
}

// ── Considerations ────────────────────────────────────────────────────────────

export interface ModelConsiderations {
  users?:                string[];
  useCases?:             string[];
  technicalLimitations?: string[];
  performanceTradeoffs?: string[];
  ethicalConsiderations?: { name: string; mitigationStrategy: string }[];
  fairnessAssessments?:  { groupAtRisk: string; benefitsRisks: string; mitigationStrategy: string }[];
}

// ── Supporting types ──────────────────────────────────────────────────────────

export interface CycloneDXHash {
  alg:     CycloneDXHashAlg;
  content: string;
}

export interface BomProperty {
  name:  string;
  value: string;
}

export interface ExternalReference {
  type: 'website' | 'documentation' | 'model-card' | 'source' | 'distribution'
      | 'license' | 'advisories' | 'bom' | 'issue-tracker' | 'vcs';
  url:  string;
}

export interface BomDependency {
  ref:       string;
  dependsOn: string[];
}

export interface BomVulnerability {
  'bom-ref'?:    string;
  id:            string;
  source?:       { name: string; url?: string };
  ratings?:      { source?: { name: string }; severity: VulnSeverity; method?: string; score?: number }[];
  description?:  string;
  recommendation?: string;
  affects?:      { ref: string }[];
  analysis?:     { state: string; justification?: string; responses?: string[]; detail?: string };
}

export type VulnSeverity = 'critical' | 'high' | 'medium' | 'low' | 'info' | 'none';
```

---

## 7. BOM Builder (`bom.builder.ts`)

The BOM builder receives a merged `EnrichedModelData` object from the enricher and constructs the final CycloneDX 1.6 JSON document.

### 7.1 Component Type Rules

| Component | `type` value |
|---|---|
| The AI model itself | `"machine-learning-model"` |
| Training datasets | `"data"` |
| Python / npm libraries (PyTorch, Transformers, etc.) | `"library"` |
| Training / eval frameworks | `"library"` |
| Container images | `"container"` |
| **`metadata.component` (BOM subject)** | **`"machine-learning-model"` — NOT `"application"`** |

### 7.2 Auto-Generated Fields

```typescript
// src/modules/aibom/utils/uuid.ts
import { v4 as uuidv4 } from 'uuid';
export const generateSerialNumber = (): `urn:uuid:${string}` => `urn:uuid:${uuidv4()}`;

// src/modules/aibom/utils/purl.ts
// Format: pkg:huggingface/{org}/{modelName}@{version}
export const buildHFPurl = (org: string, name: string, version?: string): string =>
  `pkg:huggingface/${org}/${name}${version ? `@${version}` : ''}`;

// src/modules/aibom/utils/hash.ts
// Fetch SHA-256 from HF siblings list — do not compute locally
export const extractHashesFromSiblings = (siblings: HFSibling[]): CycloneDXHash[] =>
  siblings
    .filter(s => s.rfilename.endsWith('.safetensors') || s.rfilename.endsWith('.bin'))
    .filter(s => s.lfs?.sha256)
    .map(s => ({ alg: 'SHA-256' as const, content: s.lfs!.sha256 }));
```

### 7.3 Dependency Graph Rules

```typescript
// The model depends on its libraries and datasets — NOT the reverse
// OWASP gets this backwards (BUG-08)
const dependencies: BomDependency[] = [
  {
    ref:       modelComponent['bom-ref'],
    dependsOn: [...libraryBomRefs, ...datasetBomRefs],
  },
  // Each library/dataset has no further dependsOn unless explicitly known
  ...libraryComponents.map(lib => ({ ref: lib['bom-ref'], dependsOn: [] })),
  ...datasetComponents.map(ds  => ({ ref: ds['bom-ref'],  dependsOn: [] })),
];
```

---

## 8. Validator & Discrepancy Detector

### 8.1 Schema Validator (`schema.validator.ts`)

```typescript
import Ajv from 'ajv';
import addFormats from 'ajv-formats';
// Download schema from:
// https://raw.githubusercontent.com/CycloneDX/specification/master/schema/bom-1.6.schema.json
// Bundle locally as: src/modules/aibom/validator/cyclonedx-bom-1.6.schema.json
import schema from './cyclonedx-bom-1.6.schema.json';

const ajv = new Ajv({ allErrors: true, strict: false });
addFormats(ajv);
const validate = ajv.compile(schema);

export function validateBomSchema(bom: unknown): SchemaValidationResult {
  const valid = validate(bom);
  return { valid, errors: validate.errors ?? [] };
}
```

### 8.2 Discrepancy Detector (`discrepancy.detector.ts`)

Apply these 15 rule-based checks that go beyond JSON schema validation. They catch semantic errors, incorrect enum usage, and cross-field inconsistencies — including all confirmed OWASP generator bugs.

| Rule ID | Check | Severity |
|---|---|---|
| `DISC-001` | `outputs[].format` not in valid CycloneDX enum (catches `"generated-text"`) | `ERROR` |
| `DISC-002` | `metadata.component.type !== "machine-learning-model"` | `ERROR` |
| `DISC-003` | `serialNumber` does not match `^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$` | `ERROR` |
| `DISC-004` | `architectureFamily === "transformer"` — too generic; check if specific family can be derived | `WARNING` |
| `DISC-005` | `modelArchitecture` matches `/[A-Z][a-zA-Z]+For(CausalLM\|Seq2SeqLM\|MaskedLM)/` — HF class name used, not arch | `ERROR` |
| `DISC-006` | `version === "1.0"` or `"1.0.0"` with no explicit version source — likely OWASP default | `WARNING` |
| `DISC-007` | Duplicate keys in any `properties[]` array within the same parent object | `WARNING` |
| `DISC-008` | `dependencies`: any component depends on a ref with the same logical name under a different PURL scheme (self-referential wrapper) | `ERROR` |
| `DISC-009` | `description === "No description available"` or `description` is `null`/empty on main component | `WARNING` |
| `DISC-010` | `copyright === "NOASSERTION"` when `author.name` and `license` are both known | `INFO` |
| `DISC-011` | `purl` does not conform to Package URL spec (validate with `packageurl-js`) | `ERROR` |
| `DISC-012` | `hashes[].alg` not in: `MD5`, `SHA-1`, `SHA-256`, `SHA-384`, `SHA-512`, `SHA3-256`, `BLAKE2b-256` | `ERROR` |
| `DISC-013` | Components present in `components[]` but not referenced in any `dependencies[].dependsOn` (orphan components) | `WARNING` |
| `DISC-014` | `metadata.component.name` or `.version` conflicts with `components[0].name` or `.version` | `ERROR` |
| `DISC-015` | `quantitativeAnalysis.performanceMetrics[].type` not in recognized CycloneDX metric type list | `WARNING` |

### 8.3 ValidationReport Interface

```typescript
export interface ValidationReport {
  valid:           boolean;
  score:           number;         // 0–100 completeness + correctness score
  issues: {
    ruleId:        string;         // e.g. 'DISC-005'
    severity:      'ERROR' | 'WARNING' | 'INFO';
    field:         string;         // JSON path e.g. 'components[0].modelArchitecture'
    found:         unknown;        // actual value found
    expected?:     string;         // description of correct value
    suggestion?:   string;         // auto-fix suggestion
    autoCorrected: boolean;        // true if adapter already fixed it
  }[];
  missingFields:   string[];       // required fields that are absent
  transparencyScore: {
    weights:       boolean;
    trainingData:  boolean;
    trainingCode:  boolean;
    checkpoints:   boolean;
    logs:          boolean;
    evalCode:      boolean;
    level: 'full' | 'partial' | 'described-only' | 'undisclosed';
  };
}
```

---

## 9. Enrichment Merge Logic (`enricher.ts`)

### 9.1 Source Priority (highest → lowest)

1. **`manual`** — user-provided values always win for any field they specify
2. **`pdf`** — technical report values (most authoritative for arch details, benchmarks, compute cost)
3. **`hf`** — Hugging Face API (authoritative for name, license, PURL, hashes, tags)
4. **`owasp`** — lowest trust; only use fields that passed `DISC-*` checks and were not auto-corrected away

### 9.2 Merge Rules per Field Category

| Field Category | Merge Rule |
|---|---|
| Identity fields (`name`, `purl`, `license`, `hashes[]`) | HF is authoritative. Manual can override. |
| Architecture fields (`architectureFamily`, `modelArchitecture`) | `pdf > manual > hf-derived`. Never use raw OWASP class-name value. |
| Dataset fields (`datasets[]`) | Union all sources. Deduplicate by `name`. PDF descriptions override HF card descriptions. |
| Performance metrics (`quantitativeAnalysis`) | PDF is most authoritative. HF card metrics merged if not already present from PDF. |
| Properties (arbitrary key-value) | Deep merge all sources. On key conflict: `manual > pdf > hf > owasp`. |
| Considerations (limitations, ethical) | Union all. PDF limitations take precedence on conflict. |
| Version | `manual > pdf-extracted > hf-tag`. OWASP `"1.0"` default always rejected. |
| Description | `pdf-abstract > hf-card > manual`. OWASP `"No description available"` always rejected. |

```typescript
// src/modules/aibom/builder/enricher.ts

export async function enrichModel(
  modelId: string,
  sources: ('hf' | 'owasp' | 'pdf' | 'manual')[],
  options: { arXivId?: string; manualInput?: ManualBomInput; owaspBomPath?: string }
): Promise<EnrichedModelData> {

  // Run all requested adapters in parallel
  const [hfData, owaspData, pdfData, manualData] = await Promise.allSettled([
    sources.includes('hf')     ? hfAdapter.fetch(modelId)                     : null,
    sources.includes('owasp')  ? owaspAdapter.run(modelId, options.owaspBomPath) : null,
    sources.includes('pdf')    ? pdfAdapter.parse(options.arXivId)            : null,
    sources.includes('manual') ? manualAdapter.validate(options.manualInput)  : null,
  ]);

  // Merge by priority: manual > pdf > hf > owasp
  return mergeByPriority({ manual: manualData, pdf: pdfData, hf: hfData, owasp: owaspData });
}
```

---

## 10. Database Schema

### 10.1 PostgreSQL — Structured Metadata

Run as a migration matching the existing project migration pattern.

```sql
-- migrations/YYYYMMDD_create_aibom_tables.sql

CREATE TABLE ai_boms (
  id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  serial_number        VARCHAR(64) NOT NULL UNIQUE,    -- urn:uuid:...
  model_id             VARCHAR(256) NOT NULL,           -- HF model ID
  model_name           VARCHAR(256) NOT NULL,
  model_version        VARCHAR(64),
  supplier             VARCHAR(256),
  architecture_family  VARCHAR(64),
  task                 VARCHAR(64),
  license              VARCHAR(256),
  purl                 VARCHAR(512) UNIQUE,
  spec_version         VARCHAR(8)  NOT NULL DEFAULT '1.6',
  bom_version          INTEGER     NOT NULL DEFAULT 1,
  validation_score     INTEGER,                         -- 0–100
  transparency_level   VARCHAR(20),                     -- full|partial|described-only|undisclosed
  issue_count_error    INTEGER DEFAULT 0,
  issue_count_warning  INTEGER DEFAULT 0,
  mongo_doc_id         VARCHAR(64),                     -- ref to MongoDB doc _id
  sources_used         TEXT[],                          -- ['hf','owasp','pdf','manual']
  created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE ai_bom_datasets (
  id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  bom_id           UUID        NOT NULL REFERENCES ai_boms(id) ON DELETE CASCADE,
  dataset_type     VARCHAR(32),   -- training|fine-tuning|testing|validation
  name             VARCHAR(256),
  classification   VARCHAR(32),   -- public|private|proprietary|restricted
  license          VARCHAR(256),
  hf_url           VARCHAR(512),
  downloadable     BOOLEAN DEFAULT FALSE,
  token_count      BIGINT,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE ai_bom_metrics (
  id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  bom_id       UUID        NOT NULL REFERENCES ai_boms(id) ON DELETE CASCADE,
  metric_type  VARCHAR(64),    -- accuracy|f1-score|bleu|perplexity|throughput|...
  value        NUMERIC(10,4),
  slice        VARCHAR(256),   -- e.g. 'MMLU 5-shot', 'English subset'
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE ai_bom_issues (
  id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  bom_id       UUID        NOT NULL REFERENCES ai_boms(id) ON DELETE CASCADE,
  rule_id      VARCHAR(16),    -- DISC-001 etc.
  severity     VARCHAR(10),    -- ERROR|WARNING|INFO
  field        VARCHAR(256),   -- JSON path
  found        TEXT,
  suggestion   TEXT,
  auto_fixed   BOOLEAN DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_boms_model_id   ON ai_boms(model_id);
CREATE INDEX idx_ai_boms_purl       ON ai_boms(purl);
CREATE INDEX idx_datasets_bom_id    ON ai_bom_datasets(bom_id);
CREATE INDEX idx_metrics_bom_id     ON ai_bom_metrics(bom_id);
CREATE INDEX idx_issues_bom_id      ON ai_bom_issues(bom_id);
CREATE INDEX idx_issues_severity    ON ai_bom_issues(severity);
```

### 10.2 MongoDB — Raw BOM JSON Documents

**Collection name:** `ai_boms`

```typescript
// MongoDB document structure
interface MongoBomDoc {
  _id:              ObjectId;
  postgresId:       string;        // UUID linking to PostgreSQL ai_boms.id
  serialNumber:     string;        // urn:uuid:...
  modelId:          string;
  version:          number;        // BOM version integer
  bom:              CycloneDX16Bom;  // Full BOM JSON
  validationReport: ValidationReport;
  sources: {
    hf?:     unknown;             // Raw HF API response
    owasp?:  unknown;             // Raw OWASP generator output (pre-correction)
    pdf?:    unknown;             // Extracted PDF fields
    manual?: unknown;             // Manual input payload
  };
  createdAt: Date;
  updatedAt: Date;
}

// Indexes to create on startup
// db.ai_boms.createIndex({ postgresId: 1 })
// db.ai_boms.createIndex({ serialNumber: 1 }, { unique: true })
// db.ai_boms.createIndex({ modelId: 1 })
// db.ai_boms.createIndex({ 'bom.metadata.timestamp': -1 })
```

---

## 11. REST API Endpoints

Mount all routes at `/api/aibom` by importing `aibom.router.ts` in the existing main router.

### 11.1 Endpoint Specification

| Method + Path | Description | Request Body / Query | Response |
|---|---|---|---|
| `POST /api/aibom/generate` | Generate a new AI BOM from one or more sources | `{ modelId, sources[], arXivId?, manualInput? }` | `{ bomId, bom, validationReport }` |
| `POST /api/aibom/upload/owasp` | Upload existing OWASP BOM JSON; detect discrepancies; optionally enrich | `multipart/form-data`: JSON file + `{ enrich: boolean }` | `{ bomId, discrepancyReport, enrichedBom? }` |
| `GET /api/aibom/:bomId` | Retrieve a stored BOM by ID | — | `{ bom, validationReport }` |
| `GET /api/aibom/:bomId/export` | Download BOM as CycloneDX 1.6 JSON file | — | `application/json` file download |
| `GET /api/aibom/:bomId/validation` | Get only the validation report | — | `ValidationReport` |
| `GET /api/aibom` | List all stored BOMs (paginated) | `?page&limit&modelId&license` | `{ items[], total, page }` |
| `PATCH /api/aibom/:bomId` | Update BOM with manual overrides; re-run validation | `Partial<ManualBomInput>` | `{ bom, validationReport }` |
| `DELETE /api/aibom/:bomId` | Soft-delete a BOM | — | `{ success: true }` |
| `POST /api/aibom/validate` | Validate any CycloneDX 1.6 JSON without storing | `{ bom: object }` | `ValidationReport` |
| `GET /api/aibom/enums` | Return all valid CycloneDX 1.6 enum values per field | — | `{ task[], architectureFamily[], fineTuningType[], quantizationLevel[], ioFormat[], hashAlg[] }` |

### 11.2 Error Response Shape

```typescript
// All errors must follow this shape
interface ApiError {
  status:   number;       // HTTP status code
  code:     string;       // e.g. 'INVALID_MODEL_ID' | 'HF_API_ERROR' | 'SCHEMA_INVALID'
  message:  string;       // human-readable
  details?: unknown;      // field-level validation errors if applicable
}
```

---

## 12. Configuration (`aibom.config.ts`)

All configuration via environment variables. Extend the existing project `.env` and config loader.

```bash
# .env additions

# Hugging Face
HF_API_TOKEN=hf_xxxxxxxxxxxxxxxxxxxxx        # optional; increases rate limits
HF_API_BASE_URL=https://huggingface.co

# OWASP AIBOM Generator
OWASP_AIBOM_CLI_PATH=/usr/local/bin/owasp-aibom   # path to installed CLI
OWASP_AIBOM_API_URL=                               # optional HTTP endpoint
OWASP_TIMEOUT_MS=30000

# PostgreSQL (use existing project DB or add separate)
AIBOM_PG_HOST=localhost
AIBOM_PG_PORT=5432
AIBOM_PG_DB=aibom_db
AIBOM_PG_USER=aibom_user
AIBOM_PG_PASSWORD=secret

# MongoDB
AIBOM_MONGO_URI=mongodb://localhost:27017/aibom

# CycloneDX Schema (download once and bundle locally)
CYCLONEDX_SCHEMA_PATH=./src/modules/aibom/validator/cyclonedx-bom-1.6.schema.json

# File paths
AIBOM_EXPORT_DIR=./exports/aibom
PDF_TEMP_DIR=/tmp/aibom-pdfs
PDF_MAX_SIZE_MB=50

# arXiv
ARXIV_BASE_URL=https://arxiv.org/pdf
```

---

## 13. NPM Dependencies

### 13.1 Production

```bash
npm install \
  axios \
  pdf-parse \
  pdfjs-dist \
  ajv ajv-formats \
  packageurl-js \
  uuid \
  pg \
  mongoose \
  multer \
  zod \
  js-yaml \
  node-html-parser
```

### 13.2 Development / Test

```bash
npm install --save-dev \
  @types/uuid \
  @types/pg \
  @types/multer \
  @types/pdf-parse \
  jest \
  ts-jest \
  @types/jest \
  nock \
  testcontainers \
  supertest \
  @types/supertest \
  @faker-js/faker
```

---

## 14. Testing Requirements

### 14.1 Unit Tests

- **`hf.adapter.ts`** — Mock HF API with `nock`. Test: field extraction, `architectureFamilyMap` mapping, version fallback behaviour, hash extraction from siblings, README YAML front matter parsing.
- **`owasp.adapter.ts`** — Feed the actual uploaded file `allenai_Olmo-3-1025-7B_aibom.json` as test input. Assert all 10 bugs (BUG-01 through BUG-10) are detected and corrected.
- **`pdf.adapter.ts`** — Test each of the 12 regex extractors against synthetic fixture text. Test arXiv URL construction and PDF download mocking.
- **`discrepancy.detector.ts`** — One positive (issue detected) and one negative (clean BOM passes) test case per rule DISC-001 through DISC-015.
- **`bom.builder.ts`** — Assert `serialNumber` is valid UUID v4, `purl` format correct, all component types correct, dependency graph not inverted.
- **`enricher.ts`** — Test all source priority combinations. Verify OWASP defaulted version `"1.0"` is rejected in favour of HF value. Verify manual input overrides all other sources.

### 14.2 Integration Tests

- **Full generate pipeline** — `POST /api/aibom/generate` with mocked HF API → assert valid CycloneDX 1.6 BOM returned and stored in both PostgreSQL and MongoDB.
- **OWASP upload + discrepancy** — `POST /api/aibom/upload/owasp` with `allenai_Olmo-3-1025-7B_aibom.json` → assert all 10 known bugs flagged in `discrepancyReport`.
- **Export round-trip** — generate → export JSON → re-validate exported file with `schema.validator.ts` → assert `valid: true`.
- Use `testcontainers` to spin up real PostgreSQL + MongoDB Docker instances for all integration tests.

### 14.3 Coverage Target

```bash
# Must achieve ≥80% line + branch coverage on all module files
jest --coverage --collectCoverageFrom="src/modules/aibom/**/*.ts"
```

---

## 15. Implementation Order (Checklist for Coding Agent)

Complete in this exact order to avoid circular dependency and integration issues.

### Phase 1 — Scaffolding
- [ ] Create full directory structure from Section 4.1
- [ ] Define all TypeScript interfaces in `types/cyclonedx.types.ts` and `types/aibom.types.ts` (Section 6)
- [ ] Install all npm dependencies (Section 13)
- [ ] Create `aibom.config.ts` with typed env var loading and defaults
- [ ] Create `aibom.router.ts` with all 10 route stubs returning `501 Not Implemented`
- [ ] Mount `aibom.router` in existing main application router

### Phase 2 — Adapters
- [ ] Implement `hf.adapter.ts` — all 6 HF endpoints + field mapping + `architectureFamilyMap` + `architectureClassMap`
- [ ] Implement `owasp.adapter.ts` — subprocess runner + all 10 auto-corrections (BUG-01 through BUG-10)
- [ ] Implement `pdf.adapter.ts` — PDF download + text extraction + all 12 regex field extractors
- [ ] Implement `manual.adapter.ts` — zod/class-validator schema + type-safe input handling

### Phase 3 — Core Logic
- [ ] Implement `enum.maps.ts` — all valid CycloneDX 1.6 enum arrays per field (for DISC rules + `/enums` endpoint)
- [ ] Implement `discrepancy.detector.ts` — all 15 rules (DISC-001 through DISC-015)
- [ ] Download and bundle CycloneDX 1.6 JSON schema locally
- [ ] Implement `schema.validator.ts` — AJV setup with bundled schema
- [ ] Implement `enricher.ts` — priority merge logic per Section 9
- [ ] Implement `modelcard.builder.ts` — `modelCard` sub-document assembly
- [ ] Implement `bom.builder.ts` — full CycloneDX 1.6 document construction with auto-generated fields

### Phase 4 — Persistence & API
- [ ] Write and apply PostgreSQL migration (Section 10.1)
- [ ] Implement `postgres.repo.ts` — CRUD for all 4 tables (`ai_boms`, `ai_bom_datasets`, `ai_bom_metrics`, `ai_bom_issues`)
- [ ] Implement `mongo.repo.ts` — BOM document storage, retrieval, and index creation
- [ ] Implement `aibom.controller.ts` — wire all 10 endpoints to business logic, typed DTOs, error handling
- [ ] Replace all `501` stubs in `aibom.router.ts` with real controller handlers

### Phase 5 — Tests & Documentation
- [ ] Write unit tests for all adapters, builder, enricher, validator (Section 14.1)
- [ ] Write integration tests for generate pipeline and OWASP upload (Section 14.2)
- [ ] Verify ≥80% test coverage
- [ ] Write `docs/aibom-module.md` — setup guide, env vars reference, API endpoint examples

---

## 16. Hard Constraints

> ⚠️ **These rules are non-negotiable. The coding agent must not violate any of them.**

1. **Never use `"application"` as component type for an AI model** — always `"machine-learning-model"`
2. **Never generate a non-UUID `serialNumber`** — always `urn:uuid:${uuidv4()}`
3. **Never use `"generated-text"` as output format** — always `"text"` for text-generation models
4. **Never default `version` to `"1.0"`** — use `null` or `"unversioned"` if unknown
5. **Never trust OWASP adapter output** without running it through `discrepancy.detector.ts` first
6. **All TypeScript must be strict mode** — `tsconfig.json` must have `"strict": true`
7. **All async functions must have typed error handling** — try/catch with `ApiError` responses; never let unhandled promise rejections propagate
8. **Only modify these paths** — `src/modules/aibom/`, `src/config/aibom.config.ts`, `migrations/`, `docs/aibom-module.md`, and the single-line router mount in the existing main router file

---

## 17. Reference Files & Resources

| File / Resource | Purpose |
|---|---|
| `allenai_Olmo-3-1025-7B_aibom.json` (attached in project) | **Primary test fixture for OWASP adapter** — feed to discrepancy detector; assert all 10 bugs caught |
| `olmo3-ai-bom.json` (generated gold standard) | **Expected-output fixture** for enrichment + builder tests |
| [CycloneDX 1.6 JSON Schema](https://github.com/CycloneDX/specification/blob/master/schema/bom-1.6.schema.json) | Download and bundle as `src/modules/aibom/validator/cyclonedx-bom-1.6.schema.json` |
| [CycloneDX 1.6 Spec](https://cyclonedx.org/docs/1.6/json/) | Authoritative field definitions and enum values |
| [MITRE ATLAS](https://atlas.mitre.org) | AI vulnerability taxonomy for `vulnerabilities[]` block |
| [Package URL Spec](https://github.com/package-url/purl-spec) | PURL format validation reference |
| [HF Hub API Docs](https://huggingface.co/docs/hub/api) | Hugging Face REST API reference |
| [OLMo 3 Technical Report](https://arxiv.org/abs/2512.13961) | Reference arXiv PDF for testing the PDF adapter |

---

*End of Requirements — AI BOM Generator Module v1.0*
