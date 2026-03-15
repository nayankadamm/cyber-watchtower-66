export interface ThreatReport {
  id: string;
  filename: string;
  framework: string;
  frameworkLabel: string;
  analysisMode: string;
  domain: string;
  compliance: string[];
  model: string;
  service: string;
  timestamp: string;
  content: string;
  jobId?: string;
  status?: "running" | "completed" | "failed";
  error?: string;
  sourceArchitecture?: string;
}

export interface TestCaseReport {
  id: string;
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
  rawOutput?: string;  // raw first-attempt LLM output — stored for manual repair & re-upload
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
  /** Legacy plain-string precondition */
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
  /** Legacy v1 fields — kept for backward compat */
  steps?: string[];
  expected_result?: string;
  tools?: string[];
}

export interface TestCaseSummary {
  total_tests: number;
  by_risk: Record<string, number>;
  coverage?: string[];
}

const STORAGE_KEY = "cyber_watchtower_threat_reports";
const TC_STORAGE_KEY = "cyber_watchtower_tc_reports";

/** Generate a UUID v4 string with broad compatibility (works without HTTPS / secure context). */
function generateUUID(): string {
  // Prefer native randomUUID when available (secure contexts)
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // Fallback: use crypto.getRandomValues (works in all modern browsers, even over HTTP)
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    return "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => {
      const n = Number(c);
      return (n ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (n / 4)))).toString(16);
    });
  }
  // Last resort: Math.random-based (not cryptographically secure but functional)
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}

export function getThreatReports(): ThreatReport[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    return JSON.parse(raw) as ThreatReport[];
  } catch {
    return [];
  }
}

export function saveThreatReport(report: Partial<ThreatReport> & Omit<ThreatReport, "id">): ThreatReport {
  const reports = getThreatReports();
  // Check if we are updating an existing report (e.g., job completion)
  if (report.id) {
    const index = reports.findIndex((r) => r.id === report.id);
    if (index !== -1) {
      reports[index] = { ...reports[index], ...report } as ThreatReport;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(reports));
      return reports[index];
    }
  }
  const newReport: ThreatReport = { ...report, id: report.id || generateUUID() } as ThreatReport;
  // Most recent first
  reports.unshift(newReport);
  // Cap at 50 stored reports
  const capped = reports.slice(0, 50);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(capped));
  return newReport;
}

export function deleteThreatReport(id: string): void {
  const reports = getThreatReports().filter((r) => r.id !== id);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(reports));
}

export function clearThreatReports(): void {
  localStorage.removeItem(STORAGE_KEY);
}

// ── Test Case Reports ──────────────────────────────────────────────────────

export function getTestCaseReports(): TestCaseReport[] {
  try {
    const raw = localStorage.getItem(TC_STORAGE_KEY);
    if (!raw) return [];
    return JSON.parse(raw) as TestCaseReport[];
  } catch {
    return [];
  }
}

export function saveTestCaseReport(report: Partial<TestCaseReport> & Omit<TestCaseReport, "id">): TestCaseReport {
  const reports = getTestCaseReports();
  if (report.id) {
    const index = reports.findIndex((r) => r.id === report.id);
    if (index !== -1) {
      reports[index] = { ...reports[index], ...report } as TestCaseReport;
      localStorage.setItem(TC_STORAGE_KEY, JSON.stringify(reports));
      return reports[index];
    }
  }
  const newReport: TestCaseReport = { ...report, id: report.id || generateUUID() } as TestCaseReport;
  reports.unshift(newReport);
  const capped = reports.slice(0, 50);
  localStorage.setItem(TC_STORAGE_KEY, JSON.stringify(capped));
  return newReport;
}

export function deleteTestCaseReport(id: string): void {
  const reports = getTestCaseReports().filter((r) => r.id !== id);
  localStorage.setItem(TC_STORAGE_KEY, JSON.stringify(reports));
}

export function clearTestCaseReports(): void {
  localStorage.removeItem(TC_STORAGE_KEY);
}
