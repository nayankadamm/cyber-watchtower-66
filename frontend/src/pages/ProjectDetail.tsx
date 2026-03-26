import { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import {
  ArrowLeft,
  Trash2,
  Upload,
  RefreshCw,
  FileText,
  Database,
  Shield,
  TestTube,
  Radar,
  Pencil,
  Check,
  X,
  Loader2,
} from "lucide-react";
import Header from "@/components/Header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  getProject,
  updateProject,
  deleteProject,
  uploadProjectDocuments,
  deleteProjectDocument,
  reingestProjectDocument,
  getProjectRAGStatus,
  approveAnalysis,
  unapproveAnalysis,
  approveTcReport,
  unapproveTcReport,
  type ProjectDetail as ProjectDetailType,
  type ProjectDocument,
  type ProjectRAGStatus,
} from "@/lib/projects-api";
import { API_BASE_URL } from "@/lib/api";
import { useProjectContext } from "@/contexts/ProjectContext";

// ---------------------------------------------------------------------------
// Types for analyses, TCs, scans
// ---------------------------------------------------------------------------

interface AnalysisItem {
  id: string;
  status: string;
  project_id: number | null;
  approved: boolean;
  domain: string | null;
  total_components: number;
  total_threats: number;
  created_at: string | null;
}

interface TCItem {
  id: number;
  source_label: string;
  total_tests: number;
  status: string;
  project_id: number | null;
  approved: boolean;
  created_at: string;
}

interface ScanItem {
  id: number;
  target_url: string;
  scan_type: string;
  status: string;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function authHeaders(): Record<string, string> {
  return { Authorization: `Bearer ${localStorage.getItem("token")}` };
}

function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "--";
  return new Date(dateStr).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

const ProjectDetailPage = () => {
  const { projectId: pidParam } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { refreshProjects } = useProjectContext();
  const projectId = Number(pidParam);

  // Core data
  const [project, setProject] = useState<ProjectDetailType | null>(null);
  const [ragStatus, setRagStatus] = useState<ProjectRAGStatus | null>(null);
  const [loading, setLoading] = useState(true);

  // Editing
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [saving, setSaving] = useState(false);

  // Delete dialog
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [deleting, setDeleting] = useState(false);

  // Documents
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Analyses / TCs / Scans
  const [analyses, setAnalyses] = useState<AnalysisItem[]>([]);
  const [tcReports, setTcReports] = useState<TCItem[]>([]);
  const [scans, setScans] = useState<ScanItem[]>([]);
  const [analysesLoading, setAnalysesLoading] = useState(false);
  const [tcsLoading, setTcsLoading] = useState(false);
  const [scansLoading, setScansLoading] = useState(false);

  // Per-row loading states
  const [busyDocIds, setBusyDocIds] = useState<Set<number>>(new Set());
  const [busyAnalysisIds, setBusyAnalysisIds] = useState<Set<string>>(new Set());
  const [busyTcIds, setBusyTcIds] = useState<Set<number>>(new Set());

  // ---------------------------------------------------------------------------
  // Data fetching
  // ---------------------------------------------------------------------------

  const loadProject = useCallback(async () => {
    try {
      const data = await getProject(projectId);
      setProject(data);
      setEditName(data.name);
      setEditDescription(data.description ?? "");
    } catch (err: any) {
      toast.error(`Failed to load project: ${err.message}`);
    }
  }, [projectId]);

  const loadRAGStatus = useCallback(async () => {
    try {
      const status = await getProjectRAGStatus(projectId);
      setRagStatus(status);
    } catch {
      // non-critical
    }
  }, [projectId]);

  const loadAnalyses = useCallback(async () => {
    setAnalysesLoading(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/threat-analysis/?project_id=${projectId}`,
        { headers: authHeaders() }
      );
      if (res.ok) setAnalyses(await res.json());
    } catch {
      // ignore
    } finally {
      setAnalysesLoading(false);
    }
  }, [projectId]);

  const loadTcReports = useCallback(async () => {
    setTcsLoading(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/reports/test-cases?project_id=${projectId}`,
        { headers: authHeaders() }
      );
      if (res.ok) setTcReports(await res.json());
    } catch {
      // ignore
    } finally {
      setTcsLoading(false);
    }
  }, [projectId]);

  const loadScans = useCallback(async () => {
    setScansLoading(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/scans?project_id=${projectId}&my_scans=true`,
        { headers: authHeaders() }
      );
      if (res.ok) {
        const data = await res.json();
        setScans(Array.isArray(data) ? data : data.scans ?? []);
      }
    } catch {
      // ignore
    } finally {
      setScansLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    if (!projectId || isNaN(projectId)) {
      navigate("/projects");
      return;
    }
    setLoading(true);
    Promise.all([loadProject(), loadRAGStatus(), loadAnalyses(), loadTcReports(), loadScans()])
      .finally(() => setLoading(false));
  }, [projectId, navigate, loadProject, loadRAGStatus, loadAnalyses, loadTcReports, loadScans]);

  // ---------------------------------------------------------------------------
  // Mutations
  // ---------------------------------------------------------------------------

  const handleSave = async () => {
    if (!editName.trim()) {
      toast.error("Project name cannot be empty");
      return;
    }
    setSaving(true);
    try {
      await updateProject(projectId, {
        name: editName.trim(),
        description: editDescription.trim() || undefined,
      });
      await loadProject();
      await refreshProjects();
      setEditing(false);
      toast.success("Project updated");
    } catch (err: any) {
      toast.error(`Update failed: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await deleteProject(projectId);
      await refreshProjects();
      toast.success("Project deleted");
      navigate("/projects");
    } catch (err: any) {
      toast.error(`Delete failed: ${err.message}`);
    } finally {
      setDeleting(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setUploading(true);
    try {
      await uploadProjectDocuments(projectId, Array.from(files));
      await loadProject();
      await loadRAGStatus();
      toast.success(`Uploaded ${files.length} document(s)`);
    } catch (err: any) {
      toast.error(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteDoc = async (docId: number) => {
    setBusyDocIds((s) => new Set(s).add(docId));
    try {
      await deleteProjectDocument(projectId, docId);
      await loadProject();
      await loadRAGStatus();
      toast.success("Document deleted");
    } catch (err: any) {
      toast.error(`Delete failed: ${err.message}`);
    } finally {
      setBusyDocIds((s) => {
        const next = new Set(s);
        next.delete(docId);
        return next;
      });
    }
  };

  const handleReingest = async (docId: number) => {
    setBusyDocIds((s) => new Set(s).add(docId));
    try {
      await reingestProjectDocument(projectId, docId);
      await loadProject();
      await loadRAGStatus();
      toast.success("Document re-ingested");
    } catch (err: any) {
      toast.error(`Re-ingest failed: ${err.message}`);
    } finally {
      setBusyDocIds((s) => {
        const next = new Set(s);
        next.delete(docId);
        return next;
      });
    }
  };

  const handleToggleAnalysis = async (item: AnalysisItem) => {
    setBusyAnalysisIds((s) => new Set(s).add(item.id));
    try {
      if (item.approved) {
        await unapproveAnalysis(projectId, item.id);
      } else {
        await approveAnalysis(projectId, item.id);
      }
      await Promise.all([loadAnalyses(), loadProject(), loadRAGStatus()]);
      toast.success(item.approved ? "Analysis unapproved" : "Analysis approved");
    } catch (err: any) {
      toast.error(`Failed: ${err.message}`);
    } finally {
      setBusyAnalysisIds((s) => {
        const next = new Set(s);
        next.delete(item.id);
        return next;
      });
    }
  };

  const handleToggleTc = async (item: TCItem) => {
    setBusyTcIds((s) => new Set(s).add(item.id));
    try {
      if (item.approved) {
        await unapproveTcReport(projectId, item.id);
      } else {
        await approveTcReport(projectId, item.id);
      }
      await Promise.all([loadTcReports(), loadProject(), loadRAGStatus()]);
      toast.success(item.approved ? "TC report unapproved" : "TC report approved");
    } catch (err: any) {
      toast.error(`Failed: ${err.message}`);
    } finally {
      setBusyTcIds((s) => {
        const next = new Set(s);
        next.delete(item.id);
        return next;
      });
    }
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  if (loading || !project) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <main className="container mx-auto px-4 py-8">
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        {/* Back + Delete */}
        <div className="flex items-center justify-between">
          <Button variant="ghost" size="sm" onClick={() => navigate("/projects")}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Projects
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={() => setShowDeleteDialog(true)}
          >
            <Trash2 className="mr-2 h-4 w-4" />
            Delete Project
          </Button>
        </div>

        {/* Tabs */}
        <Tabs defaultValue="overview">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="documents">Documents</TabsTrigger>
            <TabsTrigger value="analyses">Analyses</TabsTrigger>
            <TabsTrigger value="testcases">Test Cases</TabsTrigger>
            <TabsTrigger value="scans">Scans</TabsTrigger>
          </TabsList>

          {/* ───────── Overview ───────── */}
          <TabsContent value="overview" className="space-y-6">
            <Card>
              <CardHeader className="flex flex-row items-start justify-between">
                <div>
                  <CardTitle className="text-2xl">
                    {editing ? "Edit Project" : project.name}
                  </CardTitle>
                  <CardDescription>
                    Created {formatDate(project.created_at)}
                  </CardDescription>
                </div>
                {!editing && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditName(project.name);
                      setEditDescription(project.description ?? "");
                      setEditing(true);
                    }}
                  >
                    <Pencil className="mr-2 h-4 w-4" />
                    Edit
                  </Button>
                )}
              </CardHeader>
              <CardContent className="space-y-4">
                {editing ? (
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="proj-name">Name</Label>
                      <Input
                        id="proj-name"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="proj-desc">Description</Label>
                      <Textarea
                        id="proj-desc"
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        rows={3}
                      />
                    </div>
                    <div className="flex gap-2">
                      <Button onClick={handleSave} disabled={saving} size="sm">
                        {saving ? (
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        ) : (
                          <Check className="mr-2 h-4 w-4" />
                        )}
                        Save
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setEditing(false)}
                        disabled={saving}
                      >
                        <X className="mr-2 h-4 w-4" />
                        Cancel
                      </Button>
                    </div>
                  </>
                ) : (
                  <p className="text-muted-foreground">
                    {project.description || "No description."}
                  </p>
                )}
              </CardContent>
            </Card>

            {/* Resource counts */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Card>
                <CardContent className="pt-6 flex items-center gap-3">
                  <Shield className="h-5 w-5 text-blue-500" />
                  <div>
                    <p className="text-2xl font-bold">{project.analysis_count}</p>
                    <p className="text-sm text-muted-foreground">Analyses</p>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="pt-6 flex items-center gap-3">
                  <TestTube className="h-5 w-5 text-green-500" />
                  <div>
                    <p className="text-2xl font-bold">{project.tc_report_count}</p>
                    <p className="text-sm text-muted-foreground">Test Cases</p>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="pt-6 flex items-center gap-3">
                  <Radar className="h-5 w-5 text-orange-500" />
                  <div>
                    <p className="text-2xl font-bold">{project.scan_count}</p>
                    <p className="text-sm text-muted-foreground">Scans</p>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="pt-6 flex items-center gap-3">
                  <FileText className="h-5 w-5 text-purple-500" />
                  <div>
                    <p className="text-2xl font-bold">{project.document_count}</p>
                    <p className="text-sm text-muted-foreground">Documents</p>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* RAG status */}
            {ragStatus && (
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Database className="h-5 w-5" />
                    RAG Knowledge Base Status
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-sm">
                    <div>
                      <p className="text-muted-foreground">Total Documents</p>
                      <p className="text-lg font-semibold">{ragStatus.total_documents}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Ingested</p>
                      <p className="text-lg font-semibold">{ragStatus.ingested_documents}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Total Chunks</p>
                      <p className="text-lg font-semibold">{ragStatus.total_chunks}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Approved Analyses</p>
                      <p className="text-lg font-semibold">{ragStatus.approved_analyses}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Approved TCs</p>
                      <p className="text-lg font-semibold">{ragStatus.approved_tcs}</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* ───────── Documents ───────── */}
          <TabsContent value="documents" className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Project Documents</h3>
              <div>
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept=".json,.md,.pdf,.docx"
                  className="hidden"
                  onChange={handleUpload}
                />
                <Button
                  size="sm"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploading}
                >
                  {uploading ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <Upload className="mr-2 h-4 w-4" />
                  )}
                  Upload Documents
                </Button>
              </div>
            </div>

            {project.documents.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-muted-foreground">
                  No documents yet. Upload files or approve analyses / TC reports to add them.
                </CardContent>
              </Card>
            ) : (
              <Card>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Label</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Filename</TableHead>
                      <TableHead>Ingested</TableHead>
                      <TableHead>Chunks</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {project.documents.map((doc) => (
                      <TableRow key={doc.id}>
                        <TableCell className="font-medium">{doc.label}</TableCell>
                        <TableCell>
                          <Badge variant="outline">{doc.doc_type}</Badge>
                        </TableCell>
                        <TableCell className="text-muted-foreground text-sm">
                          {doc.filename ?? "--"}
                        </TableCell>
                        <TableCell>
                          <Badge variant={doc.ingested ? "default" : "secondary"}>
                            {doc.ingested ? "Yes" : "No"}
                          </Badge>
                        </TableCell>
                        <TableCell>{doc.chunk_count}</TableCell>
                        <TableCell className="text-sm">{formatDate(doc.created_at)}</TableCell>
                        <TableCell className="text-right space-x-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={busyDocIds.has(doc.id)}
                            onClick={() => handleReingest(doc.id)}
                            title="Re-ingest"
                          >
                            {busyDocIds.has(doc.id) ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <RefreshCw className="h-4 w-4" />
                            )}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={busyDocIds.has(doc.id)}
                            onClick={() => handleDeleteDoc(doc.id)}
                            title="Delete document"
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            )}
          </TabsContent>

          {/* ───────── Analyses ───────── */}
          <TabsContent value="analyses" className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Threat Analyses</h3>
              <Button variant="outline" size="sm" onClick={loadAnalyses} disabled={analysesLoading}>
                <RefreshCw className={`mr-2 h-4 w-4 ${analysesLoading ? "animate-spin" : ""}`} />
                Refresh
              </Button>
            </div>

            {analyses.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-muted-foreground">
                  {analysesLoading ? "Loading analyses..." : "No analyses found for this project."}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Domain</TableHead>
                      <TableHead>Components</TableHead>
                      <TableHead>Threats</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead className="text-right">Approved</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {analyses.map((a) => (
                      <TableRow key={a.id}>
                        <TableCell className="font-mono text-xs">
                          {a.id.slice(0, 8)}...
                        </TableCell>
                        <TableCell>{a.domain ?? "--"}</TableCell>
                        <TableCell>{a.total_components}</TableCell>
                        <TableCell>{a.total_threats}</TableCell>
                        <TableCell>
                          <Badge
                            variant={a.status === "complete" ? "default" : "secondary"}
                          >
                            {a.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-sm">{formatDate(a.created_at)}</TableCell>
                        <TableCell className="text-right">
                          <Button
                            variant={a.approved ? "default" : "outline"}
                            size="sm"
                            disabled={busyAnalysisIds.has(a.id)}
                            onClick={() => handleToggleAnalysis(a)}
                          >
                            {busyAnalysisIds.has(a.id) ? (
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : null}
                            {a.approved ? "Approved" : "Approve"}
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            )}
          </TabsContent>

          {/* ───────── Test Cases ───────── */}
          <TabsContent value="testcases" className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Test Case Reports</h3>
              <Button variant="outline" size="sm" onClick={loadTcReports} disabled={tcsLoading}>
                <RefreshCw className={`mr-2 h-4 w-4 ${tcsLoading ? "animate-spin" : ""}`} />
                Refresh
              </Button>
            </div>

            {tcReports.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-muted-foreground">
                  {tcsLoading ? "Loading test case reports..." : "No test case reports found for this project."}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Source</TableHead>
                      <TableHead>Tests</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead className="text-right">Approved</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {tcReports.map((tc) => (
                      <TableRow key={tc.id}>
                        <TableCell className="font-mono">{tc.id}</TableCell>
                        <TableCell>{tc.source_label}</TableCell>
                        <TableCell>{tc.total_tests}</TableCell>
                        <TableCell>
                          <Badge
                            variant={tc.status === "complete" ? "default" : "secondary"}
                          >
                            {tc.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-sm">{formatDate(tc.created_at)}</TableCell>
                        <TableCell className="text-right">
                          <Button
                            variant={tc.approved ? "default" : "outline"}
                            size="sm"
                            disabled={busyTcIds.has(tc.id)}
                            onClick={() => handleToggleTc(tc)}
                          >
                            {busyTcIds.has(tc.id) ? (
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : null}
                            {tc.approved ? "Approved" : "Approve"}
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            )}
          </TabsContent>

          {/* ───────── Scans ───────── */}
          <TabsContent value="scans" className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Scans</h3>
              <Button variant="outline" size="sm" onClick={loadScans} disabled={scansLoading}>
                <RefreshCw className={`mr-2 h-4 w-4 ${scansLoading ? "animate-spin" : ""}`} />
                Refresh
              </Button>
            </div>

            {scans.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-muted-foreground">
                  {scansLoading ? "Loading scans..." : "No scans found for this project."}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Target</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Created</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {scans.map((scan) => (
                      <TableRow key={scan.id}>
                        <TableCell className="font-mono">{scan.id}</TableCell>
                        <TableCell>{scan.target_url}</TableCell>
                        <TableCell>
                          <Badge variant="outline">{scan.scan_type}</Badge>
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              scan.status === "completed"
                                ? "default"
                                : scan.status === "failed"
                                ? "destructive"
                                : "secondary"
                            }
                          >
                            {scan.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-sm">{formatDate(scan.created_at)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            )}
          </TabsContent>
        </Tabs>

        {/* Delete Confirmation Dialog */}
        <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Delete Project</DialogTitle>
              <DialogDescription>
                Are you sure you want to delete "{project.name}"? This will remove all
                associated documents and cannot be undone.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button
                variant="ghost"
                onClick={() => setShowDeleteDialog(false)}
                disabled={deleting}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                onClick={handleDelete}
                disabled={deleting}
              >
                {deleting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Delete
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </main>
    </div>
  );
};

export default ProjectDetailPage;
