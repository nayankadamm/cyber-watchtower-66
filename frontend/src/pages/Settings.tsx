import { Settings as SettingsIcon, Shield, Database, Bell, User, Mail, Calendar, Key, Brain, Sparkles, RotateCcw, Cpu, BookOpen, Layers, Plus, Trash2, Upload, ChevronDown, ChevronRight, FolderOpen, FileText, X } from "lucide-react";
import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Slider } from "@/components/ui/slider";
import { Badge } from "@/components/ui/badge";
import { useState, useEffect } from "react";
import { toast } from "sonner";
import { usersAPI } from "@/lib/api";
import {
  getLLMConfig, saveLLMConfig, LLM_DEFAULTS,
  getRAGConfig, saveRAGConfig, RAG_DEFAULTS,
  getAgentConfig, saveAgentConfig, AGENT_DEFAULTS,
  resetAllAIConfig,
  getPipelineConfig, savePipelineConfig, resetPipelineConfig, PIPELINE_DEFAULTS,
  getRagSources, toggleRagSource, reingestRagSources,
  createRagSource, deleteRagSource, getRagSourceFiles,
  uploadRagSourceFile, deleteRagSourceFile,
  type LLMGenerationConfig,
  type RAGConfig,
  type AgentConfig,
  type PipelineConfig,
  type RAGSource,
  type RAGSourceFile,
} from "@/lib/ai-settings";

const Settings = () => {
  const [userProfile, setUserProfile] = useState({
    email: "",
    full_name: "",
    created_at: ""
  });
  const [isEditingProfile, setIsEditingProfile] = useState(false);
  const [profileForm, setProfileForm] = useState({
    full_name: "",
    email: ""
  });

  // AI Configuration state
  const [llmConfig, setLlmConfig] = useState<LLMGenerationConfig>(getLLMConfig());
  const [ragConfig, setRagConfig] = useState<RAGConfig>(getRAGConfig());
  const [agentConfig, setAgentConfig] = useState<AgentConfig>(getAgentConfig());
  const [pipelineConfig, setPipelineConfig] = useState<PipelineConfig>({ ...PIPELINE_DEFAULTS });
  const [pipelineSaving, setPipelineSaving] = useState(false);
  const [ragSources, setRagSources] = useState<RAGSource[]>([]);
  const [ragSourcesLoading, setRagSourcesLoading] = useState(false);
  const [ragReingesting, setRagReingesting] = useState(false);

  // Custom source creation
  const [showAddSource, setShowAddSource] = useState(false);
  const [newSourceLabel, setNewSourceLabel] = useState("");
  const [newSourceDesc, setNewSourceDesc] = useState("");
  const [addingSource, setAddingSource] = useState(false);

  // Folder source file management
  const [expandedSourceId, setExpandedSourceId] = useState<string | null>(null);
  const [sourceFiles, setSourceFiles] = useState<RAGSourceFile[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    loadUserProfile();
    getPipelineConfig().then(setPipelineConfig);
    getRagSources().then(setRagSources);
  }, []);

  const handlePipelineSave = async (updates: Partial<PipelineConfig>) => {
    setPipelineSaving(true);
    try {
      const saved = await savePipelineConfig(updates);
      setPipelineConfig(saved);
      toast.success("Pipeline config saved");
    } catch (err: any) {
      toast.error(`Save failed: ${err.message}`);
    } finally {
      setPipelineSaving(false);
    }
  };

  const handlePipelineReset = async () => {
    try {
      const reset = await resetPipelineConfig();
      setPipelineConfig(reset);
      toast.success("Pipeline config reset to defaults");
    } catch (err: any) {
      toast.error(`Reset failed: ${err.message}`);
    }
  };

  const handleRagSourceToggle = async (sourceId: string, enabled: boolean) => {
    setRagSourcesLoading(true);
    // Optimistically update the UI
    setRagSources(prev => prev.map(s => s.id === sourceId ? { ...s, enabled } : s));
    const updated = await toggleRagSource(sourceId, enabled);
    if (updated) {
      setRagSources(prev => prev.map(s => s.id === sourceId ? updated : s));
      toast.success(enabled ? `${updated.label} enabled — ingestion queued` : `${updated.label} disabled — removal queued`);
    } else {
      toast.error("Failed to update source");
      // Revert optimistic update
      setRagSources(prev => prev.map(s => s.id === sourceId ? { ...s, enabled: !enabled } : s));
    }
    setRagSourcesLoading(false);
  };

  const handleRagReingest = async () => {
    setRagReingesting(true);
    try {
      await reingestRagSources();
      toast.success("Re-ingestion queued for all enabled sources");
      // Reload source statuses after a short delay
      setTimeout(() => getRagSources().then(setRagSources), 2000);
    } catch (err: any) {
      toast.error(`Re-ingest failed: ${err.message}`);
    } finally {
      setRagReingesting(false);
    }
  };

  const handleAddSource = async () => {
    if (!newSourceLabel.trim()) return;
    setAddingSource(true);
    try {
      const source = await createRagSource(newSourceLabel.trim(), newSourceDesc.trim());
      setRagSources(prev => [...prev, source]);
      setShowAddSource(false);
      setNewSourceLabel("");
      setNewSourceDesc("");
      toast.success(`"${source.label}" created — upload files to get started`);
    } catch (err: any) {
      toast.error(`Failed to create source: ${err.message}`);
    } finally {
      setAddingSource(false);
    }
  };

  const handleDeleteSource = async (sourceId: string, label: string) => {
    try {
      await deleteRagSource(sourceId);
      setRagSources(prev => prev.filter(s => s.id !== sourceId));
      if (expandedSourceId === sourceId) setExpandedSourceId(null);
      toast.success(`"${label}" deleted`);
    } catch (err: any) {
      toast.error(`Delete failed: ${err.message}`);
    }
  };

  const handleToggleExpand = async (sourceId: string) => {
    if (expandedSourceId === sourceId) {
      setExpandedSourceId(null);
      return;
    }
    setExpandedSourceId(sourceId);
    setFilesLoading(true);
    try {
      const files = await getRagSourceFiles(sourceId);
      setSourceFiles(files);
    } catch {
      setSourceFiles([]);
    } finally {
      setFilesLoading(false);
    }
  };

  const handleFileUpload = async (sourceId: string, files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    try {
      for (const file of Array.from(files)) {
        await uploadRagSourceFile(sourceId, file);
      }
      toast.success(`${files.length} file(s) uploaded`);
      // Refresh file list
      const updated = await getRagSourceFiles(sourceId);
      setSourceFiles(updated);
      // Mark source as not ingested in UI
      setRagSources(prev => prev.map(s => s.id === sourceId ? { ...s, ingested: false } : s));
    } catch (err: any) {
      toast.error(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteFile = async (sourceId: string, filename: string) => {
    try {
      await deleteRagSourceFile(sourceId, filename);
      setSourceFiles(prev => prev.filter(f => f.name !== filename));
      setRagSources(prev => prev.map(s => s.id === sourceId ? { ...s, ingested: false } : s));
      toast.success(`"${filename}" deleted`);
    } catch (err: any) {
      toast.error(`Delete failed: ${err.message}`);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const loadUserProfile = async () => {
    try {
      const user = localStorage.getItem("user");
      if (user) {
        const userData = JSON.parse(user);
        setUserProfile(userData);
        setProfileForm({
          full_name: userData.full_name || "",
          email: userData.email || ""
        });
      }

      // Fetch latest profile from API
      const profile = await usersAPI.getProfile();
      setUserProfile(profile);
      setProfileForm({
        full_name: profile.full_name || "",
        email: profile.email || ""
      });
    } catch (error) {
      console.error("Error loading profile:", error);
    }
  };

  const handleUpdateProfile = async () => {
    try {
      await usersAPI.updateProfile(profileForm);
      
      // Update local storage
      const updatedUser = { ...userProfile, ...profileForm };
      localStorage.setItem("user", JSON.stringify(updatedUser));
      setUserProfile(updatedUser);
      
      toast.success("Profile updated successfully");
      setIsEditingProfile(false);
    } catch (error: any) {
      toast.error(error.message || "Failed to update profile");
    }
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return "N/A";
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
  };
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight">Settings</h1>
          <p className="text-muted-foreground text-lg">Manage your security scanning preferences</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Profile Section */}
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <User className="h-5 w-5 text-primary" />
                  Profile Information
                </CardTitle>
                <CardDescription>Manage your account details</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-4">
                  <div className="flex items-center gap-4">
                    <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center">
                      <User className="h-8 w-8 text-primary" />
                    </div>
                    <div className="flex-1">
                      <h3 className="font-semibold text-lg">{userProfile.full_name || "User"}</h3>
                      <p className="text-sm text-muted-foreground">{userProfile.email}</p>
                    </div>
                  </div>

                  <Separator />

                  {isEditingProfile ? (
                    <>
                      <div className="space-y-2">
                        <Label htmlFor="full_name">
                          <User className="h-4 w-4 inline mr-2" />
                          Full Name
                        </Label>
                        <Input
                          id="full_name"
                          value={profileForm.full_name}
                          onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
                          className="bg-input/50"
                        />
                      </div>

                      <div className="space-y-2">
                        <Label htmlFor="email">
                          <Mail className="h-4 w-4 inline mr-2" />
                          Email Address
                        </Label>
                        <Input
                          id="email"
                          type="email"
                          value={profileForm.email}
                          onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                          className="bg-input/50"
                        />
                      </div>

                      <div className="flex gap-2">
                        <Button onClick={handleUpdateProfile} className="glow-primary">
                          Save Changes
                        </Button>
                        <Button
                          variant="outline"
                          onClick={() => {
                            setIsEditingProfile(false);
                            setProfileForm({
                              full_name: userProfile.full_name || "",
                              email: userProfile.email || ""
                            });
                          }}
                        >
                          Cancel
                        </Button>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="grid grid-cols-1 gap-4">
                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Full Name</Label>
                          <div className="flex items-center gap-2">
                            <User className="h-4 w-4 text-muted-foreground shrink-0" />
                            <p className="font-medium truncate">{userProfile.full_name || "Not set"}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Email Address</Label>
                          <div className="flex items-center gap-2">
                            <Mail className="h-4 w-4 text-muted-foreground shrink-0" />
                            <p className="font-medium truncate">{userProfile.email}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Member Since</Label>
                          <div className="flex items-center gap-2">
                            <Calendar className="h-4 w-4 text-muted-foreground shrink-0" />
                            <p className="font-medium">{formatDate(userProfile.created_at)}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Account Status</Label>
                          <div className="flex items-center gap-2">
                            <Shield className="h-4 w-4 text-green-500 shrink-0" />
                            <p className="font-medium text-green-500">Active</p>
                          </div>
                        </div>
                      </div>

                      <Button onClick={() => setIsEditingProfile(true)} variant="outline">
                        Edit Profile
                      </Button>
                    </>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Shield className="h-5 w-5 text-primary" />
                  Scan Configuration
                </CardTitle>
                <CardDescription>Default settings for security scans</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <Label htmlFor="timeout">Scan Timeout (minutes)</Label>
                  <Input id="timeout" type="number" defaultValue="60" className="bg-input/50" />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="threads">Concurrent Threads</Label>
                  <Input id="threads" type="number" defaultValue="10" className="bg-input/50" />
                </div>

                <Separator />

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Enable SQL Injection Tests</Label>
                    <p className="text-sm text-muted-foreground">Use SQLMap for database testing</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Enable XSS Detection</Label>
                    <p className="text-sm text-muted-foreground">Scan for cross-site scripting</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Port Scanning</Label>
                    <p className="text-sm text-muted-foreground">Use Nmap for network analysis</p>
                  </div>
                  <Switch defaultChecked />
                </div>
              </CardContent>
            </Card>

            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Bell className="h-5 w-5 text-primary" />
                  Notifications
                </CardTitle>
                <CardDescription>Configure alert preferences</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Email Notifications</Label>
                    <p className="text-sm text-muted-foreground">Get notified via email</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Critical Alerts Only</Label>
                    <p className="text-sm text-muted-foreground">Only critical vulnerabilities</p>
                  </div>
                  <Switch />
                </div>
              </CardContent>
            </Card>

            {/* ── AI / LLM Configuration ───────────────────────────────── */}
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Brain className="h-5 w-5 text-primary" />
                  AI / LLM Configuration
                </CardTitle>
                <CardDescription>Default generation parameters for all AI-powered features</CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                {/* Temperature */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Temperature</Label>
                    <Badge variant="outline" className="font-mono text-xs">{llmConfig.temperature.toFixed(2)}</Badge>
                  </div>
                  <Slider
                    value={[llmConfig.temperature]}
                    onValueChange={([v]) => {
                      const updated = { ...llmConfig, temperature: v };
                      setLlmConfig(updated);
                      saveLLMConfig(updated);
                    }}
                    min={0} max={2} step={0.05}
                    className="w-full"
                  />
                  <p className="text-xs text-muted-foreground">
                    0 = deterministic, 2 = creative. Lower values for consistent threat analysis.
                  </p>
                </div>

                {/* Max Tokens */}
                <div className="space-y-2">
                  <Label className="text-sm">Max Output Tokens</Label>
                  <Input
                    type="number"
                    value={llmConfig.maxTokens}
                    onChange={(e) => {
                      const v = Math.max(128, Math.min(32768, Number(e.target.value) || 4096));
                      const updated = { ...llmConfig, maxTokens: v };
                      setLlmConfig(updated);
                      saveLLMConfig(updated);
                    }}
                    className="bg-input/50"
                    min={128} max={32768}
                  />
                  <p className="text-xs text-muted-foreground">
                    Max tokens in LLM response (128–32768). Default: 4096.
                  </p>
                </div>

                {/* Top-P */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Top-P (Nucleus Sampling)</Label>
                    <Badge variant="outline" className="font-mono text-xs">{llmConfig.topP.toFixed(2)}</Badge>
                  </div>
                  <Slider
                    value={[llmConfig.topP]}
                    onValueChange={([v]) => {
                      const updated = { ...llmConfig, topP: v };
                      setLlmConfig(updated);
                      saveLLMConfig(updated);
                    }}
                    min={0} max={1} step={0.05}
                    className="w-full"
                  />
                  <p className="text-xs text-muted-foreground">
                    Controls diversity. 1.0 = consider all tokens, 0.1 = only top 10% probability mass.
                  </p>
                </div>

                {/* Repeat Penalty */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Repeat Penalty</Label>
                    <Badge variant="outline" className="font-mono text-xs">{llmConfig.repeatPenalty.toFixed(2)}</Badge>
                  </div>
                  <Slider
                    value={[llmConfig.repeatPenalty]}
                    onValueChange={([v]) => {
                      const updated = { ...llmConfig, repeatPenalty: v };
                      setLlmConfig(updated);
                      saveLLMConfig(updated);
                    }}
                    min={0} max={3} step={0.1}
                    className="w-full"
                  />
                  <p className="text-xs text-muted-foreground">
                    Penalises repeated text. 1.0 = no penalty, higher = less repetition.
                  </p>
                </div>

                <Separator />

                {/* Agent-specific overrides */}
                <div className="space-y-3">
                  <Label className="text-sm font-semibold flex items-center gap-2">
                    <Sparkles className="h-4 w-4" />
                    Agent (Reflexion Loop) Settings
                  </Label>

                  <div className="space-y-2">
                    <Label className="text-xs text-muted-foreground">Agent Max Output Tokens</Label>
                    <Input
                      type="number"
                      value={agentConfig.agentMaxTokens}
                      onChange={(e) => {
                        const v = Math.max(128, Math.min(32768, Number(e.target.value) || 8000));
                        const updated = { ...agentConfig, agentMaxTokens: v };
                        setAgentConfig(updated);
                        saveAgentConfig(updated);
                      }}
                      className="bg-input/50"
                      min={128} max={32768}
                    />
                  </div>

                  <div className="space-y-2">
                    <Label className="text-xs text-muted-foreground">Max Retries</Label>
                    <Input
                      type="number"
                      value={agentConfig.maxRetries}
                      onChange={(e) => {
                        const v = Math.max(1, Math.min(10, Number(e.target.value) || 3));
                        const updated = { ...agentConfig, maxRetries: v };
                        setAgentConfig(updated);
                        saveAgentConfig(updated);
                      }}
                      className="bg-input/50"
                      min={1} max={10}
                    />
                    <p className="text-xs text-muted-foreground">
                      How many times the Agent retries if output validation fails (1–10).
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* ── RAG Configuration ────────────────────────────────────── */}
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <BookOpen className="h-5 w-5 text-primary" />
                  RAG Configuration
                </CardTitle>
                <CardDescription>Retrieval-Augmented Generation settings for knowledge enrichment</CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Enable RAG by Default</Label>
                    <p className="text-sm text-muted-foreground">Enrich analysis with security knowledge base</p>
                  </div>
                  <Switch
                    checked={ragConfig.enableRag}
                    onCheckedChange={(v) => {
                      const updated = { ...ragConfig, enableRag: v };
                      setRagConfig(updated);
                      saveRAGConfig(updated);
                    }}
                  />
                </div>

                <div className="space-y-2">
                  <Label className="text-sm">Top-K Results per Query</Label>
                  <Input
                    type="number"
                    value={ragConfig.topK}
                    onChange={(e) => {
                      const v = Math.max(1, Math.min(20, Number(e.target.value) || 5));
                      const updated = { ...ragConfig, topK: v };
                      setRagConfig(updated);
                      saveRAGConfig(updated);
                    }}
                    className="bg-input/50"
                    min={1} max={20}
                  />
                  <p className="text-xs text-muted-foreground">
                    Number of relevant documents retrieved per query (1–20). More = richer context but slower.
                  </p>
                </div>

                <div className="space-y-2">
                  <Label className="text-sm">Max Context Characters</Label>
                  <Input
                    type="number"
                    value={ragConfig.maxContextChars}
                    onChange={(e) => {
                      const v = Math.max(500, Math.min(10000, Number(e.target.value) || 3000));
                      const updated = { ...ragConfig, maxContextChars: v };
                      setRagConfig(updated);
                      saveRAGConfig(updated);
                    }}
                    className="bg-input/50"
                    min={500} max={10000}
                  />
                  <p className="text-xs text-muted-foreground">
                    Max characters of RAG context injected into prompts (500–10000). Higher uses more of the model's context window.
                  </p>
                </div>

                {/* ── Knowledge Sources ── */}
                <Separator />
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <Label className="text-sm font-medium">Knowledge Sources</Label>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        Enable or disable compliance frameworks ingested into the RAG knowledge base.
                        Changes trigger background Qdrant ingestion / deletion.
                      </p>
                    </div>
                    <div className="flex items-center gap-2 ml-4 shrink-0">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setShowAddSource(true)}
                      >
                        <Plus className="h-3.5 w-3.5 mr-1.5" />
                        Add Source
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={ragReingesting}
                        onClick={handleRagReingest}
                      >
                        <RotateCcw className={`h-3.5 w-3.5 mr-1.5 ${ragReingesting ? "animate-spin" : ""}`} />
                        {ragReingesting ? "Queuing…" : "Re-ingest All"}
                      </Button>
                    </div>
                  </div>

                  {/* Add Custom Source Form */}
                  {showAddSource && (
                    <div className="rounded-lg border border-primary/30 bg-muted/30 p-3 space-y-3">
                      <div className="flex items-center justify-between">
                        <Label className="text-sm font-medium">New Custom Source</Label>
                        <Button variant="ghost" size="sm" onClick={() => setShowAddSource(false)} className="h-6 w-6 p-0">
                          <X className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                      <Input
                        placeholder="Source name (e.g. Internal Policy Docs)"
                        value={newSourceLabel}
                        onChange={(e) => setNewSourceLabel(e.target.value)}
                        className="bg-input/50 text-sm h-8"
                      />
                      <Input
                        placeholder="Description (optional)"
                        value={newSourceDesc}
                        onChange={(e) => setNewSourceDesc(e.target.value)}
                        className="bg-input/50 text-sm h-8"
                      />
                      <Button
                        size="sm"
                        disabled={!newSourceLabel.trim() || addingSource}
                        onClick={handleAddSource}
                        className="w-full"
                      >
                        <FolderOpen className="h-3.5 w-3.5 mr-1.5" />
                        {addingSource ? "Creating…" : "Create Folder Source"}
                      </Button>
                    </div>
                  )}

                  {ragSources.length === 0 ? (
                    <p className="text-xs text-muted-foreground italic">Loading sources…</p>
                  ) : (
                    <div className="space-y-2">
                      {ragSources.map((src) => (
                        <div key={src.id} className="rounded-lg border border-border/40 bg-muted/20">
                          <div className="flex items-center justify-between p-3">
                            <div className="min-w-0 flex-1 mr-3">
                              <div className="flex items-center gap-2">
                                {src.type === "folder" && (
                                  <button
                                    onClick={() => handleToggleExpand(src.id)}
                                    className="text-muted-foreground hover:text-foreground shrink-0"
                                  >
                                    {expandedSourceId === src.id
                                      ? <ChevronDown className="h-3.5 w-3.5" />
                                      : <ChevronRight className="h-3.5 w-3.5" />}
                                  </button>
                                )}
                                <span className="text-sm font-medium leading-none">{src.label}</span>
                                {src.type === "folder" && (
                                  <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-4">folder</Badge>
                                )}
                                {src.ingested && (
                                  <Badge variant="secondary" className="text-[10px] px-1.5 py-0 h-4">ingested</Badge>
                                )}
                              </div>
                              <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{src.description}</p>
                            </div>
                            <div className="flex items-center gap-2">
                              {!src.builtin && (
                                <button
                                  onClick={() => handleDeleteSource(src.id, src.label)}
                                  className="text-muted-foreground hover:text-destructive shrink-0"
                                  title="Delete source"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              )}
                              <Switch
                                checked={src.enabled}
                                disabled={ragSourcesLoading}
                                onCheckedChange={(v) => handleRagSourceToggle(src.id, v)}
                              />
                            </div>
                          </div>

                          {/* Expandable file management for folder sources */}
                          {src.type === "folder" && expandedSourceId === src.id && (
                            <div className="border-t border-border/40 p-3 space-y-2">
                              {filesLoading ? (
                                <p className="text-xs text-muted-foreground italic">Loading files…</p>
                              ) : sourceFiles.length === 0 ? (
                                <p className="text-xs text-muted-foreground italic">No files yet — upload documents below.</p>
                              ) : (
                                <div className="space-y-1">
                                  {sourceFiles.map((f) => (
                                    <div key={f.name} className="flex items-center justify-between text-xs py-1 px-2 rounded bg-background/50">
                                      <div className="flex items-center gap-1.5 min-w-0">
                                        <FileText className="h-3 w-3 text-muted-foreground shrink-0" />
                                        <span className="truncate">{f.name}</span>
                                        <span className="text-muted-foreground shrink-0">({formatFileSize(f.size_bytes)})</span>
                                      </div>
                                      <button
                                        onClick={() => handleDeleteFile(src.id, f.name)}
                                        className="text-muted-foreground hover:text-destructive shrink-0 ml-2"
                                      >
                                        <Trash2 className="h-3 w-3" />
                                      </button>
                                    </div>
                                  ))}
                                </div>
                              )}
                              <div className="flex items-center gap-2 pt-1">
                                <label className="flex-1">
                                  <input
                                    type="file"
                                    multiple
                                    accept=".md,.pdf,.docx,.json"
                                    className="hidden"
                                    onChange={(e) => handleFileUpload(src.id, e.target.files)}
                                    disabled={uploading}
                                  />
                                  <div className="flex items-center justify-center gap-1.5 text-xs border border-dashed border-border rounded-md py-2 px-3 cursor-pointer hover:bg-muted/40 transition-colors">
                                    <Upload className="h-3 w-3" />
                                    {uploading ? "Uploading…" : "Upload files (.md, .pdf, .docx, .json)"}
                                  </div>
                                </label>
                                <Button
                                  variant="outline"
                                  size="sm"
                                  className="h-8 text-xs shrink-0"
                                  disabled={ragReingesting}
                                  onClick={() => {
                                    reingestRagSources([src.id]);
                                    toast.success(`Re-ingestion queued for "${src.label}"`);
                                    setTimeout(() => getRagSources().then(setRagSources), 2000);
                                  }}
                                >
                                  <RotateCcw className="h-3 w-3 mr-1" />
                                  Ingest
                                </Button>
                              </div>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* ── TC Pipeline Configuration ────────────────────────── */}
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-5 w-5 text-primary" />
                  TC Pipeline Configuration
                </CardTitle>
                <CardDescription>
                  Server-side tuning for the LangGraph test-case generation pipeline.
                  Changes take effect on the next job run — no restart needed.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">

                {/* Parse chunk size */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Parse Chunk Size (chars)</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.parse_chunk_max_chars.toLocaleString()}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.parse_chunk_max_chars]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, parse_chunk_max_chars: v }))}
                    onPointerUp={() => handlePipelineSave({ parse_chunk_max_chars: pipelineConfig.parse_chunk_max_chars })}
                    min={4000} max={20000} step={1000}
                  />
                  <p className="text-xs text-muted-foreground">Max characters per parse chunk. Lower = less KV pressure per call. Smaller models prefer ≤8K.</p>
                </div>

                {/* Single-chunk threshold */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Single-chunk Threshold (chars)</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.parse_single_chunk_limit.toLocaleString()}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.parse_single_chunk_limit]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, parse_single_chunk_limit: v }))}
                    onPointerUp={() => handlePipelineSave({ parse_single_chunk_limit: pipelineConfig.parse_single_chunk_limit })}
                    min={4000} max={32000} step={1000}
                  />
                  <p className="text-xs text-muted-foreground">Inputs below this size are parsed in one call. Above it the chunked multi-pass parser kicks in.</p>
                </div>

                {/* Parse output tokens */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Parse Call Max Tokens</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.parse_max_output_tokens}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.parse_max_output_tokens]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, parse_max_output_tokens: v }))}
                    onPointerUp={() => handlePipelineSave({ parse_max_output_tokens: pipelineConfig.parse_max_output_tokens })}
                    min={512} max={8192} step={256}
                  />
                  <p className="text-xs text-muted-foreground">Max JSON output tokens for each component/threat extraction call.</p>
                </div>

                {/* TC generation tokens */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">TC Generation Max Tokens</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.tc_max_tokens}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.tc_max_tokens]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, tc_max_tokens: v }))}
                    onPointerUp={() => handlePipelineSave({ tc_max_tokens: pipelineConfig.tc_max_tokens })}
                    min={512} max={8192} step={256}
                  />
                  <p className="text-xs text-muted-foreground">Max output tokens per per-component test-case generation call.</p>
                </div>

                {/* Parallel workers */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Parallel Workers</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.max_parallel_workers}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.max_parallel_workers]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, max_parallel_workers: v }))}
                    onPointerUp={() => handlePipelineSave({ max_parallel_workers: pipelineConfig.max_parallel_workers })}
                    min={1} max={8} step={1}
                  />
                  <p className="text-xs text-muted-foreground">
                    Simultaneous LLM calls in the fan-out node.
                    <span className="text-amber-500 ml-1">Lower (1–2) reduces KV cache pressure on the model server.</span>
                  </p>
                </div>

                {/* Gap-fill iterations */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Max Gap-fill Iterations</Label>
                    <Badge variant="outline" className="font-mono text-xs">{pipelineConfig.max_gap_fill_iterations}</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.max_gap_fill_iterations]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, max_gap_fill_iterations: v }))}
                    onPointerUp={() => handlePipelineSave({ max_gap_fill_iterations: pipelineConfig.max_gap_fill_iterations })}
                    min={0} max={5} step={1}
                  />
                  <p className="text-xs text-muted-foreground">Max times the coverage→gap-fill loop retries. 0 = no gap fill (faster, lower coverage).</p>
                </div>

                {/* Default coverage threshold */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <Label className="text-sm">Default Coverage Threshold</Label>
                    <Badge variant="outline" className="font-mono text-xs">{Math.round(pipelineConfig.default_coverage_threshold * 100)}%</Badge>
                  </div>
                  <Slider
                    value={[pipelineConfig.default_coverage_threshold]}
                    onValueChange={([v]) => setPipelineConfig(p => ({ ...p, default_coverage_threshold: v }))}
                    onPointerUp={() => handlePipelineSave({ default_coverage_threshold: pipelineConfig.default_coverage_threshold })}
                    min={0.5} max={1.0} step={0.05}
                  />
                  <p className="text-xs text-muted-foreground">Default min % of threats that must have test cases. Can be overridden per-run via the slider on the Test Cases page.</p>
                </div>

                <Separator />

                <Button
                  variant="outline"
                  size="sm"
                  className="w-full"
                  disabled={pipelineSaving}
                  onClick={handlePipelineReset}
                >
                  <RotateCcw className="h-3.5 w-3.5 mr-2" />
                  Reset Pipeline Config to Defaults
                </Button>
              </CardContent>
            </Card>

            {/* ── Tools Status ─────────────────────────────────────────── */}
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Database className="h-5 w-5 text-primary" />
                  Tools Status
                </CardTitle>
                <CardDescription>Integrated security tools</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {[
                  { name: "SQLMap", status: "Active" },
                  { name: "Nmap", status: "Active" },
                  { name: "OWASP ZAP", status: "Active" },
                  { name: "Metasploit", status: "Active" },
                ].map((tool) => (
                  <div key={tool.name} className="flex items-center justify-between">
                    <span className="text-sm font-medium">{tool.name}</span>
                    <span className="text-xs text-secondary">{tool.status}</span>
                  </div>
                ))}
              </CardContent>
            </Card>

            <div className="space-y-2">
              <Button
                variant="outline"
                className="w-full"
                onClick={() => {
                  resetAllAIConfig();
                  setLlmConfig(getLLMConfig());
                  setRagConfig(getRAGConfig());
                  setAgentConfig(getAgentConfig());
                  toast.success("AI configuration reset to defaults");
                }}
              >
                <RotateCcw className="h-4 w-4 mr-2" />
                Reset AI Config to Defaults
              </Button>
            </div>
        </div>
      </main>
    </div>
  );
};

export default Settings;