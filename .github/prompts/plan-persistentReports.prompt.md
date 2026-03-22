# Plan: Make Reports Persistent (localStorage → PostgreSQL)

## Decisions
- Storage: PostgreSQL (existing DB)
- Frontend cache: Remove localStorage entirely — API only (single source of truth)

---

## Backend

### Step 1 — `backend/app/models/report.py`
Create two new SQLAlchemy models following the pattern in `backend/app/models/scan.py`.

**`ThreatReportModel`** → table `threat_reports`:
- `id` (Integer, PK, autoincrement)
- `user_id` (Integer, FK → users.id, CASCADE delete)
- `filename` (String)
- `framework` (String)
- `framework_label` (String)
- `analysis_mode` (String)
- `domain` (String, nullable)
- `compliance` (JSON) — list of strings
- `model` (String)
- `service` (String)
- `timestamp` (String)
- `content` (Text)
- `job_id` (String, nullable)
- `status` (String) — "running" | "completed" | "failed"
- `error` (Text, nullable)
- `source_architecture` (Text, nullable)
- `created_at` (DateTime, server_default=func.now())

**`TCReportModel`** → table `tc_reports`:
- `id` (Integer, PK, autoincrement)
- `user_id` (Integer, FK → users.id, CASCADE delete)
- `source_label` (String)
- `model` (String)
- `service` (String)
- `timestamp` (String)
- `total_tests` (Integer)
- `by_risk` (JSON) — dict: Record<string, number>
- `coverage` (JSON) — list of strings
- `test_cases` (JSON) — array of test case objects
- `summary` (JSON, nullable)
- `meta` (JSON, nullable)
- `content` (Text)
- `job_id` (String, nullable)
- `status` (String) — "running" | "completed" | "failed"
- `error` (Text, nullable)
- `raw_output` (Text, nullable)
- `created_at` (DateTime, server_default=func.now())

---

### Step 2 — `backend/app/schemas/report.py`
Create Pydantic schemas using the pattern from `backend/app/schemas/scan.py`.

For **ThreatReport**:
- `ThreatReportCreate` — all required fields (no id/user_id/created_at)
- `ThreatReportUpdate` — all fields Optional (for PATCH upsert)
- `ThreatReportResponse` — full fields + `id`, `user_id`, `created_at`; `model_config = {"from_attributes": True}`

For **TCReport**:
- `TCReportCreate`, `TCReportUpdate`, `TCReportResponse` — same pattern

---

### Step 3 — Update `backend/alembic/env.py`
Add imports for new models so autogenerate works:
```python
from app.models.report import ThreatReportModel, TCReportModel
```

---

### Step 4 — Generate Alembic migration
```bash
alembic revision --autogenerate -m "add_threat_reports_and_tc_reports_tables"
```
Verify generated file has:
- `down_revision = "b0000000_merge_migrations"` (current HEAD)
- Correct `CREATE TABLE` statements for both tables
- FK constraints to `users.id`

---

### Step 5 — `backend/app/api/v1/endpoints/reports.py`
10 routes, all with `Depends(get_current_user)` + `Depends(get_db)` + ownership checks:

**Threat Model Reports:**
- `GET    /threat-models`        → list all for current user (ordered by created_at DESC)
- `POST   /threat-models`        → create new ThreatReport
- `GET    /threat-models/{id}`   → get single (ownership check)
- `PATCH  /threat-models/{id}`   → partial update (for polling updates: status/content/error)
- `DELETE /threat-models/{id}`   → delete (ownership check)
- `DELETE /threat-models`        → clear all for current user

**Test Case Reports:**
- `GET    /test-cases`           → list all for current user
- `POST   /test-cases`           → create new TCReport
- `PATCH  /test-cases/{id}`      → partial update
- `DELETE /test-cases/{id}`      → delete
- `DELETE /test-cases`           → clear all

---

### Step 6 — Register in `backend/app/main.py`
```python
from app.api.v1.endpoints import reports
app.include_router(reports.router, prefix="/api/v1/reports", tags=["Reports"])
```

---

## Frontend

### Step 7 — Rewrite `frontend/src/lib/threat-reports.ts`
Replace all localStorage functions with async API calls using the existing `API_BASE_URL` + Bearer token pattern from `api.ts`.

**Replace localStorage functions with:**
- `getThreatReports(): Promise<ThreatReport[]>` → `GET /api/v1/reports/threat-models`
- `createThreatReport(report): Promise<ThreatReport>` → `POST /api/v1/reports/threat-models`
- `updateThreatReport(id, patch): Promise<ThreatReport>` → `PATCH /api/v1/reports/threat-models/{id}`
- `deleteThreatReport(id): Promise<void>` → `DELETE /api/v1/reports/threat-models/{id}`
- `clearThreatReports(): Promise<void>` → `DELETE /api/v1/reports/threat-models`

- `getTestCaseReports(): Promise<TestCaseReport[]>` → `GET /api/v1/reports/test-cases`
- `createTestCaseReport(report): Promise<TestCaseReport>` → `POST /api/v1/reports/test-cases`
- `updateTestCaseReport(id, patch): Promise<TestCaseReport>` → `PATCH /api/v1/reports/test-cases/{id}`
- `deleteTestCaseReport(id): Promise<void>` → `DELETE /api/v1/reports/test-cases/{id}`
- `clearTestCaseReports(): Promise<void>` → `DELETE /api/v1/reports/test-cases`

**Remove entirely:**
- Old synchronous `saveThreatReport()` / `saveTestCaseReport()` (upsert-by-id localStorage pattern)
- localStorage keys `cyber_watchtower_threat_reports`, `cyber_watchtower_tc_reports`
- 50-item cap logic

---

### Step 8 — Update `frontend/src/pages/ThreatModeler.tsx`
Replace all `saveThreatReport(...)` calls with async split pattern:

| Current call site | New action |
|---|---|
| Line 355 (job start) | `const r = await createThreatReport({...stub, status: "running"})` — store `r.id` |
| Line 392 (poll success) | `await updateThreatReport(r.id, {status: "completed", content: ...})` |
| Line 404 (poll failure) | `await updateThreatReport(r.id, {status: "failed", error: ...})` |
| Lines 485, 521, 532 (agent variants) | Same create/update pattern |

---

### Step 9 — Update `frontend/src/pages/Reports.tsx`
- Convert `useEffect` to async: `useEffect(() => { getThreatReports().then(setReports) ... }, [])`
- Replace direct localStorage delete/clear calls with async `deleteThreatReport(id)` / `clearThreatReports()`
- Update retry-poll to call `updateThreatReport(id, ...)` on completion

Key affected areas: lines 141, 150, 739, 749, 793

---

### Step 10 — Update `frontend/src/pages/TestCases.tsx`
Same async pattern as ThreatModeler for all test case report calls:

| Current call site | New action |
|---|---|
| Line 351 (job start) | `const r = await createTestCaseReport({...stub})` — store `r.id` |
| Line 486 (poll success) | `await updateTestCaseReport(r.id, {status: "completed", ...})` |
| Line 504 (poll fail) | `await updateTestCaseReport(r.id, {status: "failed", error: ...})` |
| Lines 581, 660, 682 (agent) | Same create/update pattern |
| Line 755 (manual upload) | `await createTestCaseReport({...parsed})` |

---

### Step 11 — Update `frontend/src/components/AIStats.tsx`
Convert `getThreatReports()` and `getTestCaseReports()` calls to async in `useEffect`:
```typescript
useEffect(() => {
  Promise.all([getThreatReports(), getTestCaseReports()])
    .then(([tm, tc]) => { /* set stats */ })
}, [])
```

---

## Reference: Existing Patterns

**SQLAlchemy model pattern** (from `backend/app/models/scan.py`):
- Integer PKs, `user_id` FK with `ondelete="CASCADE"`
- `DateTime` with `server_default=func.now()`

**Pydantic schema pattern**:
- `model_config = {"from_attributes": True}` on Response classes
- Optional fields on Update schema

**Router pattern** (from `backend/app/api/v1/endpoints/scans.py`):
- `Depends(get_current_user)` + `Depends(get_db)` on every route
- Ownership check: `if report.user_id != current_user.id: raise HTTPException(403)`
- 404 on missing: `if not report: raise HTTPException(404)`

**Frontend API call pattern** (from `frontend/src/lib/api.ts`):
```typescript
const token = localStorage.getItem("token")
const res = await fetch(`${API_BASE_URL}/api/v1/reports/...`, {
  headers: { Authorization: `Bearer ${token}` }
})
if (res.status === 401) { window.location.href = "/login"; return }
```

**Alembic HEAD**: `b0000000_merge_migrations`

**DB URL**: `postgresql://postgres:postgres@localhost:5432/cyber_watchtower`
