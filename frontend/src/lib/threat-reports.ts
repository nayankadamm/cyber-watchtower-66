import { API_BASE_URL } from "./api";

export interface ThreatReport {
  id: number;
  userId: number;
  projectId?: number;
  filename: string;
  framework: string;
  frameworkLabel: string;
  analysisMode: string;
  domain?: string;
  compliance: string[];
  model: string;
  service: string;
  timestamp: string;
  content: string;
  jobId?: string;
  status?: "running" | "completed" | "failed";
  error?: string;
  sourceArchitecture?: string;
  analysisId?: string;
  createdAt: string;
}

export interface TestCaseReport {
  id: number;
  userId: number;
  projectId?: number;
  sourceLabel: string;
  model: string;
  service: string;
  timestamp: string;
  totalTests: number;
  byRisk: Record<string, number>;
  coverage: string[];
  testCases: TestCase[];
  summary: TestCaseSummary | null;
  meta?: TestCaseMeta;
  content: string;
  jobId?: string;
  status?: "running" | "completed" | "failed";
  error?: string;
  rawOutput?: string;
  createdAt: string;
}

export interface TestCaseMeta {
  schema_version: string;
  execution?: {
    parallel?: boolean;
    timeout_per_test_seconds?: number;
    network?: string;
  };
}

export interface TestCaseTool {
  name: string;
  docker_image?: string;
  command?: string[];
}

export interface TestCaseExecution {
  mode: "automated" | "manual";
  tool?: TestCaseTool;
  instructions?: string[];
  checklist?: string[];
}

export interface TestCasePrecondition {
  type: string;
  url?: string;
  expected_status?: number;
  label?: string;
}

export interface TestCaseAssertion {
  type: string;
  operator?: string;
  expected?: unknown;
  value?: string;
  path?: string;
  fail_if_found?: boolean;
}

export interface TestCase {
  id: string;
  title: string;
  threat_id?: string;
  category: string;
  risk_level: string;
  objective: string;
  execution?: TestCaseExecution;
  preconditions?: (TestCasePrecondition | string)[];
  assertions?: TestCaseAssertion[];
  references?: string[];
  steps?: string[];
  expected_result?: string;
  tools?: string[];
}

export interface TestCaseSummary {
  total_tests: number;
  by_risk: Record<string, number>;
  coverage?: string[];
}

// ── API response transformers (snake_case → camelCase) ──────────────────────

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function toThreatReport(r: any): ThreatReport {
  return {
    id: r.id,
    userId: r.user_id,
    projectId: r.project_id ?? undefined,
    filename: r.filename,
    framework: r.framework,
    frameworkLabel: r.framework_label,
    analysisMode: r.analysis_mode,
    domain: r.domain,
    compliance: r.compliance ?? [],
    model: r.model,
    service: r.service,
    timestamp: r.timestamp,
    content: r.content,
    jobId: r.job_id,
    status: r.status,
    error: r.error,
    sourceArchitecture: r.source_architecture,
    analysisId: r.analysis_id,
    createdAt: r.created_at,
  };
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function toTestCaseReport(r: any): TestCaseReport {
  return {
    id: r.id,
    userId: r.user_id,
    projectId: r.project_id ?? undefined,
    sourceLabel: r.source_label,
    model: r.model,
    service: r.service,
    timestamp: r.timestamp,
    totalTests: r.total_tests,
    byRisk: r.by_risk ?? {},
    coverage: r.coverage ?? [],
    testCases: r.test_cases ?? [],
    summary: r.summary ?? null,
    meta: r.meta,
    content: r.content,
    jobId: r.job_id,
    status: r.status,
    error: r.error,
    rawOutput: r.raw_output,
    createdAt: r.created_at,
  };
}

/**
 * Get the Bearer token from localStorage
 */
function getAuthToken(): string {
  return localStorage.getItem("token") || "";
}

/**
 * Get all threat model reports for the current user
 */
export async function getThreatReports(projectId?: number): Promise<ThreatReport[]> {
  try {
    const token = getAuthToken();
    const q = new URLSearchParams();
    if (projectId) q.set("project_id", String(projectId));
    const qs = q.toString();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/threat-models${qs ? `?${qs}` : ""}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return [];
    }

    if (!res.ok) {
      console.error("Failed to fetch threat reports:", res.statusText);
      return [];
    }

    const data = await res.json();
    return (data as any[]).map(toThreatReport);
  } catch (error) {
    console.error("Error fetching threat reports:", error);
    return [];
  }
}

/**
 * Create a new threat model report
 */
export async function createThreatReport(
  report: Omit<ThreatReport, "id" | "userId" | "createdAt">
): Promise<ThreatReport | null> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/threat-models`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        filename: report.filename,
        framework: report.framework,
        framework_label: report.frameworkLabel,
        analysis_mode: report.analysisMode,
        domain: report.domain,
        compliance: report.compliance,
        model: report.model,
        service: report.service,
        timestamp: report.timestamp,
        content: report.content,
        job_id: report.jobId,
        status: report.status,
        error: report.error,
        source_architecture: report.sourceArchitecture,
        analysis_id: report.analysisId,
        project_id: report.projectId ?? null,
      }),
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return null;
    }

    if (!res.ok) {
      console.error("Failed to create threat report:", res.statusText);
      return null;
    }

    const data = await res.json();
    return toThreatReport(data);
  } catch (error) {
    console.error("Error creating threat report:", error);
    return null;
  }
}

/**
 * Update an existing threat model report (partial update)
 */
export async function updateThreatReport(
  id: number,
  updates: Partial<Omit<ThreatReport, "id" | "userId" | "createdAt">>
): Promise<ThreatReport | null> {
  try {
    const token = getAuthToken();
    
    const payload: Record<string, any> = {};
    if (updates.filename !== undefined) payload.filename = updates.filename;
    if (updates.framework !== undefined) payload.framework = updates.framework;
    if (updates.frameworkLabel !== undefined) payload.framework_label = updates.frameworkLabel;
    if (updates.analysisMode !== undefined) payload.analysis_mode = updates.analysisMode;
    if (updates.domain !== undefined) payload.domain = updates.domain;
    if (updates.compliance !== undefined) payload.compliance = updates.compliance;
    if (updates.model !== undefined) payload.model = updates.model;
    if (updates.service !== undefined) payload.service = updates.service;
    if (updates.timestamp !== undefined) payload.timestamp = updates.timestamp;
    if (updates.content !== undefined) payload.content = updates.content;
    if (updates.jobId !== undefined) payload.job_id = updates.jobId;
    if (updates.status !== undefined) payload.status = updates.status;
    if (updates.error !== undefined) payload.error = updates.error;
    if (updates.sourceArchitecture !== undefined) payload.source_architecture = updates.sourceArchitecture;
    if (updates.analysisId !== undefined) payload.analysis_id = updates.analysisId;

    const res = await fetch(`${API_BASE_URL}/api/v1/reports/threat-models/${id}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return null;
    }

    if (!res.ok) {
      console.error("Failed to update threat report:", res.statusText);
      return null;
    }

    const data = await res.json();
    return toThreatReport(data);
  } catch (error) {
    console.error("Error updating threat report:", error);
    return null;
  }
}

/**
 * Delete a specific threat model report
 */
export async function deleteThreatReport(id: number): Promise<boolean> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/threat-models/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return false;
    }

    return res.ok;
  } catch (error) {
    console.error("Error deleting threat report:", error);
    return false;
  }
}

/**
 * Delete all threat model reports for the current user
 */
export async function clearThreatReports(): Promise<boolean> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/threat-models`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return false;
    }

    return res.ok;
  } catch (error) {
    console.error("Error clearing threat reports:", error);
    return false;
  }
}

// ── Test Case Reports ──────────────────────────────────────────────────────

/**
 * Get all test case reports for the current user
 */
export async function getTestCaseReports(projectId?: number): Promise<TestCaseReport[]> {
  try {
    const token = getAuthToken();
    const q = new URLSearchParams();
    if (projectId) q.set("project_id", String(projectId));
    const qs = q.toString();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/test-cases${qs ? `?${qs}` : ""}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return [];
    }

    if (!res.ok) {
      console.error("Failed to fetch test case reports:", res.statusText);
      return [];
    }

    const data = await res.json();
    return (data as any[]).map(toTestCaseReport);
  } catch (error) {
    console.error("Error fetching test case reports:", error);
    return [];
  }
}

/**
 * Create a new test case report
 */
export async function createTestCaseReport(
  report: Omit<TestCaseReport, "id" | "userId" | "createdAt">
): Promise<TestCaseReport | null> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/test-cases`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        source_label: report.sourceLabel,
        model: report.model,
        service: report.service,
        timestamp: report.timestamp,
        total_tests: report.totalTests,
        by_risk: report.byRisk,
        coverage: report.coverage,
        test_cases: report.testCases,
        summary: report.summary,
        meta: report.meta,
        content: report.content,
        job_id: report.jobId,
        status: report.status,
        error: report.error,
        raw_output: report.rawOutput,
        project_id: report.projectId ?? null,
      }),
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return null;
    }

    if (!res.ok) {
      console.error("Failed to create test case report:", res.statusText);
      return null;
    }

    const data = await res.json();
    return toTestCaseReport(data);
  } catch (error) {
    console.error("Error creating test case report:", error);
    return null;
  }
}

/**
 * Update an existing test case report (partial update)
 */
export async function updateTestCaseReport(
  id: number,
  updates: Partial<Omit<TestCaseReport, "id" | "userId" | "createdAt">>
): Promise<TestCaseReport | null> {
  try {
    const token = getAuthToken();
    
    const payload: Record<string, any> = {};
    if (updates.sourceLabel !== undefined) payload.source_label = updates.sourceLabel;
    if (updates.model !== undefined) payload.model = updates.model;
    if (updates.service !== undefined) payload.service = updates.service;
    if (updates.timestamp !== undefined) payload.timestamp = updates.timestamp;
    if (updates.totalTests !== undefined) payload.total_tests = updates.totalTests;
    if (updates.byRisk !== undefined) payload.by_risk = updates.byRisk;
    if (updates.coverage !== undefined) payload.coverage = updates.coverage;
    if (updates.testCases !== undefined) payload.test_cases = updates.testCases;
    if (updates.summary !== undefined) payload.summary = updates.summary;
    if (updates.meta !== undefined) payload.meta = updates.meta;
    if (updates.content !== undefined) payload.content = updates.content;
    if (updates.jobId !== undefined) payload.job_id = updates.jobId;
    if (updates.status !== undefined) payload.status = updates.status;
    if (updates.error !== undefined) payload.error = updates.error;
    if (updates.rawOutput !== undefined) payload.raw_output = updates.rawOutput;

    const res = await fetch(`${API_BASE_URL}/api/v1/reports/test-cases/${id}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return null;
    }

    if (!res.ok) {
      console.error("Failed to update test case report:", res.statusText);
      return null;
    }

    const data = await res.json();
    return toTestCaseReport(data);
  } catch (error) {
    console.error("Error updating test case report:", error);
    return null;
  }
}

/**
 * Delete a specific test case report
 */
export async function deleteTestCaseReport(id: number): Promise<boolean> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/test-cases/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return false;
    }

    return res.ok;
  } catch (error) {
    console.error("Error deleting test case report:", error);
    return false;
  }
}

/**
 * Delete all test case reports for the current user
 */
export async function clearTestCaseReports(): Promise<boolean> {
  try {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/test-cases`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (res.status === 401) {
      window.location.href = "/login";
      return false;
    }

    return res.ok;
  } catch (error) {
    console.error("Error clearing test case reports:", error);
    return false;
  }
}

// Legacy compatibility: Old function names that map to create/update
export async function saveThreatReport(
  report: Omit<ThreatReport, "id" | "userId" | "createdAt">
): Promise<ThreatReport | null> {
  if ("id" in (report as any) && (report as any).id) {
    return updateThreatReport((report as any).id, report);
  }
  return createThreatReport(report);
}

export async function saveTestCaseReport(
  report: Omit<TestCaseReport, "id" | "userId" | "createdAt">
): Promise<TestCaseReport | null> {
  if ("id" in (report as any) && (report as any).id) {
    return updateTestCaseReport((report as any).id, report);
  }
  return createTestCaseReport(report);
}
