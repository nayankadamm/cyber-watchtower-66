# Frontend Plan: Component-Wise Threat Analysis UI

**Date:** 2026-03-22  
**Branch:** `feature/component-wise-with-rag`  
**Status:** Implementation in progress

---

## Background

The backend gained a full `/api/v1/threat-analysis/` REST surface (12 endpoints) powered by a LangGraph 7-node pipeline with Qdrant RAG. The existing `ThreatModeler` page and `threat-reports.ts` library only talk to the old `/api/v1/ai/threat-model/async` endpoint and render results as flat Markdown. None of the new structured endpoints are wired up.

---

## Gap Analysis

| Backend endpoint | UI coverage before this plan |
|---|---|
| `POST /run` | ❌ |
| `POST /stream` (SSE) | ❌ |
| `GET /` (list) | ❌ |
| `GET /{id}` | ❌ |
| `GET /{id}/components` | ❌ |
| `GET /{id}/components/{name}` | ❌ |
| `GET /{id}/threats` | ❌ |
| `GET /{id}/interactions` | ❌ |
| `GET /{id}/mitigations` | ❌ |
| `GET /rag/status` | ❌ |
| `DELETE /{id}` | ❌ |

---

## Solution

### Approach — New dedicated page, old page untouched

`ThreatModeler` stays 100% intact (it serves basic / comprehensive / matrix / diagram / agent modes). A new page **Component Analysis** (`/component-analysis`) is added that is purpose-built for the structured, LangGraph-powered flow.

The two pages share:
- The same AI-provider config panel (server type, URL, model, API key)
- The same file upload

They differ in:
- Submission path (`/run` vs `/ai/threat-model/async`)
- Results rendering (structured tabs vs Markdown blob)

---

## Files to Create / Modify

### New files

| File | Purpose |
|---|---|
| `frontend/src/lib/threat-analysis-api.ts` | Typed fetch wrappers for all `/api/v1/threat-analysis/*` endpoints |
| `frontend/src/pages/ComponentAnalysis.tsx` | New full-page UI with structured results (tabs) |

### Modified files

| File | Change |
|---|---|
| `frontend/src/App.tsx` | Add `<Route path="/component-analysis" …>` |
| `frontend/src/components/Header.tsx` | Add nav link "⚡ Component Analysis" |

---

## `lib/threat-analysis-api.ts`

TypeScript types mirroring backend Pydantic schemas:

```ts
ThreatAnalysisRequest, AsyncJobResponse,
ThreatAnalysisListItem, ThreatAnalysisResponse,
ComponentSummary, ComponentDetailResponse,
ThreatItem, InteractionSummary, MitigationItem,
RAGStatusResponse
```

Functions:
- `runAnalysis(req) → AsyncJobResponse`
- `listAnalyses(params?) → ThreatAnalysisListItem[]`
- `getAnalysis(id, full?) → ThreatAnalysisResponse`
- `getComponents(id) → ComponentSummary[]`
- `getComponentDetail(id, name) → ComponentDetailResponse`
- `getThreats(id, filters?) → ThreatItem[]`
- `getInteractions(id, trustBoundaryOnly?) → InteractionSummary[]`
- `getMitigations(id, priorityMax?) → MitigationItem[]`
- `deleteAnalysis(id) → void`
- `getRagStatus() → RAGStatusResponse`

---

## `pages/ComponentAnalysis.tsx` Layout

```
┌──────────────────────────────────────────────────────────┐
│  Header                                                   │
├──────────────────────────────────────────────────────────┤
│  ⚡ Component-Wise Threat Analysis                        │
│  RAG status badge (green / amber / grey)                 │
├──────────────────┬───────────────────────────────────────┤
│  AI Config panel │  Analysis Config + File Upload        │
│  (server/model/  │  (domain, compliance, submit btn)     │
│   api key)       │                                       │
└──────────────────┴───────────────────────────────────────┘
```

**While running:** progress bar (driven by job polling `progress %`) + streaming phase label.

**Results section (tabs):**

```
[ Overview ] [ Components (N) ] [ Threats (N) ] [ Interactions (N) ] [ Mitigations ]
```

**Overview tab:**
- Summary stat cards: Total Components, Critical Threats, High Threats, Design Flaws, Security Controls
- By-risk-level bar chart (using shadcn progress bars)
- STRIDE category breakdown badges
- RAG context indicator

**Components tab:**
- Card grid (3-col on desktop): name, type badge, trust zone, threat count, flaw count, control count
- Click card → slide-over drawer with `ComponentDetailResponse`:
  - Assets section (type, sensitivity)
  - Attack Surfaces section (exposure, auth required)
  - Threats mini-table (risk badge, STRIDE, CWE/MITRE links)
  - Design Flaws list (severity badge, recommendation)
  - Security Controls list (type, implementation status)

**Threats tab:**
- Filterable table: risk level dropdown, STRIDE category dropdown, component filter text
- Columns: Risk badge, Title, STRIDE, Affected Components, CWE, MITRE ATT&CK, Attack Vector
- Row click → expandable detail (description + impact + likelihood)

**Interactions tab:**
- Table: Source → Target, Protocol, Encryption (✓/✗), Trust Boundary Crossed (⚠ if true), Threat Count
- Expandable row showing interaction threats and design flaws

**Mitigations tab:**
- Prioritised list (P1 → P5) with effort badge (Low/Medium/High)
- Each item: threat-linked title, description, residual risk badge

**Past Analyses panel (below results):**
- `GET /` list table with status, date, totals, delete button

---

## RAG Status Badge

Shown at the top of the page. Calls `GET /rag/status` on mount.

- 🟢 **RAG Active** — Qdrant up, KB indexed
- 🟡 **RAG Warming** — Qdrant up, KB empty (bootstrap running)
- 🔴 **RAG Offline** — Qdrant unavailable (analysis still works, fallback mode)

---

## Routing & Navigation

- Route: `/component-analysis`
- Header nav entry after "🛡 Threat Modeler": `⚡ Component Analysis`

---

## Implementation Order

1. `lib/threat-analysis-api.ts` — typed API client
2. `pages/ComponentAnalysis.tsx` — full page (config + results tabs + history)
3. `App.tsx` — add route
4. `Header.tsx` — add nav link
