/**
 * projects-api.ts
 *
 * Typed fetch wrappers for the project management backend endpoints.
 * Base: /api/v1/projects/
 */

import { API_BASE_URL } from "./api";

// ─────────────────────────────────────────────────────────────────────────────
// Auth helper
// ─────────────────────────────────────────────────────────────────────────────

function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem("token") || "";
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  };
}

function getAuthHeadersMultipart(): Record<string, string> {
  const token = localStorage.getItem("token") || "";
  return {
    Authorization: `Bearer ${token}`,
  };
}

async function checkResponse(res: Response): Promise<void> {
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {}
    throw new Error(detail);
  }
}

const BASE = `${API_BASE_URL}/api/v1/projects`;

// ─────────────────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────────────────

export interface Project {
  id: number;
  user_id: number;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface ProjectDocument {
  id: number;
  project_id: number;
  doc_type: string;
  label: string;
  filename: string | null;
  source_id: string | null;
  ingested: boolean;
  chunk_count: number;
  created_at: string;
}

export interface ProjectDetail extends Project {
  document_count: number;
  analysis_count: number;
  tc_report_count: number;
  scan_count: number;
  documents: ProjectDocument[];
}

export interface ProjectListResponse {
  projects: Project[];
  total: number;
}

export interface ProjectRAGStatus {
  project_id: number;
  project_name: string;
  total_documents: number;
  ingested_documents: number;
  total_chunks: number;
  approved_analyses: number;
  approved_tcs: number;
}

// ─────────────────────────────────────────────────────────────────────────────
// Project CRUD
// ─────────────────────────────────────────────────────────────────────────────

export async function listProjects(): Promise<ProjectListResponse> {
  const res = await fetch(`${BASE}/`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

export async function createProject(name: string, description?: string): Promise<Project> {
  const res = await fetch(`${BASE}/`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify({ name, description: description || null }),
  });
  await checkResponse(res);
  return res.json();
}

export async function getProject(projectId: number): Promise<ProjectDetail> {
  const res = await fetch(`${BASE}/${projectId}`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

export async function updateProject(
  projectId: number,
  data: { name?: string; description?: string }
): Promise<Project> {
  const res = await fetch(`${BASE}/${projectId}`, {
    method: "PATCH",
    headers: getAuthHeaders(),
    body: JSON.stringify(data),
  });
  await checkResponse(res);
  return res.json();
}

export async function deleteProject(projectId: number): Promise<void> {
  const res = await fetch(`${BASE}/${projectId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
}

// ─────────────────────────────────────────────────────────────────────────────
// Document management
// ─────────────────────────────────────────────────────────────────────────────

export async function listProjectDocuments(projectId: number): Promise<ProjectDocument[]> {
  const res = await fetch(`${BASE}/${projectId}/documents`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}

export async function uploadProjectDocuments(
  projectId: number,
  files: File[]
): Promise<ProjectDocument[]> {
  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));
  const res = await fetch(`${BASE}/${projectId}/documents/upload`, {
    method: "POST",
    headers: getAuthHeadersMultipart(),
    body: formData,
  });
  await checkResponse(res);
  return res.json();
}

export async function deleteProjectDocument(projectId: number, docId: number): Promise<void> {
  const res = await fetch(`${BASE}/${projectId}/documents/${docId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
}

export async function reingestProjectDocument(
  projectId: number,
  docId: number
): Promise<ProjectDocument> {
  const res = await fetch(`${BASE}/${projectId}/documents/${docId}/reingest`, {
    method: "POST",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

// ─────────────────────────────────────────────────────────────────────────────
// Approval workflow
// ─────────────────────────────────────────────────────────────────────────────

export async function approveAnalysis(
  projectId: number,
  analysisId: string
): Promise<ProjectDocument> {
  const res = await fetch(`${BASE}/${projectId}/approve/analysis/${analysisId}`, {
    method: "POST",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

export async function unapproveAnalysis(projectId: number, analysisId: string): Promise<void> {
  const res = await fetch(`${BASE}/${projectId}/approve/analysis/${analysisId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
}

export async function approveTcReport(
  projectId: number,
  reportId: number
): Promise<ProjectDocument> {
  const res = await fetch(`${BASE}/${projectId}/approve/tc/${reportId}`, {
    method: "POST",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
  return res.json();
}

export async function unapproveTcReport(projectId: number, reportId: number): Promise<void> {
  const res = await fetch(`${BASE}/${projectId}/approve/tc/${reportId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  await checkResponse(res);
}

// ─────────────────────────────────────────────────────────────────────────────
// RAG status
// ─────────────────────────────────────────────────────────────────────────────

export async function getProjectRAGStatus(projectId: number): Promise<ProjectRAGStatus> {
  const res = await fetch(`${BASE}/${projectId}/rag/status`, { headers: getAuthHeaders() });
  await checkResponse(res);
  return res.json();
}
