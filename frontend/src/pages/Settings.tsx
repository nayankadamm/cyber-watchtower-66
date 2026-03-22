import { Settings as SettingsIcon, Shield, Database, Bell, User, Mail, Calendar, Key, Brain, Sparkles, RotateCcw, Cpu, BookOpen } from "lucide-react";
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
  type LLMGenerationConfig,
  type RAGConfig,
  type AgentConfig,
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

  useEffect(() => {
    loadUserProfile();
  }, []);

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
          <div className="lg:col-span-2 space-y-6">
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
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Full Name</Label>
                          <div className="flex items-center gap-2">
                            <User className="h-4 w-4 text-muted-foreground" />
                            <p className="font-medium">{userProfile.full_name || "Not set"}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Email Address</Label>
                          <div className="flex items-center gap-2">
                            <Mail className="h-4 w-4 text-muted-foreground" />
                            <p className="font-medium">{userProfile.email}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Member Since</Label>
                          <div className="flex items-center gap-2">
                            <Calendar className="h-4 w-4 text-muted-foreground" />
                            <p className="font-medium">{formatDate(userProfile.created_at)}</p>
                          </div>
                        </div>

                        <div className="space-y-1">
                          <Label className="text-muted-foreground text-xs">Account Status</Label>
                          <div className="flex items-center gap-2">
                            <Shield className="h-4 w-4 text-green-500" />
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
          </div>

          <div className="space-y-6">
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
        </div>
      </main>
    </div>
  );
};

export default Settings;