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

export function getThreatReports(): ThreatReport[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    return JSON.parse(raw) as ThreatReport[];
  } catch {
    return [];
  }
}

export function saveThreatReport(report: Omit<ThreatReport, "id">): ThreatReport {
  const reports = getThreatReports();
  const newReport: ThreatReport = { ...report, id: crypto.randomUUID() };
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

export function saveTestCaseReport(report: Omit<TestCaseReport, "id">): TestCaseReport {
  const reports = getTestCaseReports();
  const newReport: TestCaseReport = { ...report, id: crypto.randomUUID() };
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
