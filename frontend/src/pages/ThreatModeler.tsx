import Header from "@/components/Header";
import { useProjectContext } from "@/contexts/ProjectContext";
import { API_BASE_URL } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useState, useEffect, useCallback, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { Upload, Shield, Brain, FileText, Loader2, CheckCircle2, AlertCircle, Download, Info, ChevronDown, Sparkles, ExternalLink, Zap } from "lucide-react";
import { toast } from "sonner";
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import MermaidDiagram from "@/components/MermaidDiagram";
import {
  downloadMarkdown,
  downloadPDF,
  downloadSVG,
  downloadDrawIO,
  downloadThreatDragonJSON,
  extractMermaidFromMarkdown,
} from "@/lib/export-utils";
import { createThreatReport, updateThreatReport, getThreatReports } from "@/lib/threat-reports";
import { getLLMConfig, getRAGConfig, getAgentConfig } from "@/lib/ai-settings";
import {
  runAnalysis as runComponentAnalysis,
  getAnalysis,
  getThreats,
  getInteractions,
  getMitigations,
  pollJob as pollComponentJob,
  type ThreatAnalysisRequest,
  type ThreatAnalysisResponse,
  type ThreatItem,
  type InteractionSummary,
  type MitigationItem,
} from "@/lib/threat-analysis-api";
import { generateMarkdownFromAnalysis } from "@/lib/component-wise-utils";
import ComponentWiseResults from "@/components/threat-analysis/ComponentWiseResults";

type ServerType = "ollama" | "lmstudio" | "huggingface" | "copilot" | "openai" | "anthropic" | "gemini" | "azure" | "openrouter";

const CLOUD_PROVIDERS: ServerType[] = ["copilot", "openai", "anthropic", "gemini", "azure", "openrouter"];

function getApiKeyPlaceholder(type: ServerType): string {
  switch (type) {
    case "copilot": return "ghp_xxxx... (GitHub PAT with models:read)";
    case "openai": return "sk-...";
    case "anthropic": return "sk-ant-...";
    case "gemini": return "AIza...";
    case "azure": return "<Azure API key>";
    case "openrouter": return "sk-or-...";
    default: return "";
  }
}

function getApiKeyHint(type: ServerType): string {
  switch (type) {
    case "copilot": return "GitHub Personal Access Token with 'models:read' permission. Falls back to GITHUB_TOKEN env var if empty.";
    case "openai": return "Your OpenAI API key from platform.openai.com";
    case "anthropic": return "Your Anthropic API key from console.anthropic.com";
    case "gemini": return "Your Google AI Studio API key from aistudio.google.com";
    case "azure": return "Your Azure OpenAI API key. Set the server URL to your Azure endpoint above.";
    case "openrouter": return "Your OpenRouter API key from openrouter.ai";
    default: return "";
  }
}

const ThreatModeler = () => {
  const { activeProjectId, activeProject } = useProjectContext();
  const [serverType, setServerType] = useState<ServerType>(
    () => (localStorage.getItem("cw_server_type") as ServerType) ?? "lmstudio"
  );
  const [serverUrl, setServerUrl] = useState(() => {
    const savedType = (localStorage.getItem("cw_server_type") as ServerType) ?? "lmstudio";
    const INIT_DEFAULTS: Record<string, string> = { ollama: "http://localhost:11434", lmstudio: "http://localhost:1234", huggingface: "http://localhost:8080" };
    return localStorage.getItem(`cw_server_url_${savedType}`) ?? INIT_DEFAULTS[savedType] ?? "";
  });
  const [models, setModels] = useState<any[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<any>(null);
  const [validation, setValidation] = useState<any>(null);
  const [analysisMode, setAnalysisMode] = useState("comprehensive");
  const [framework, setFramework] = useState("stride");
  const [domain, setDomain] = useState("general");
  const [compliance, setCompliance] = useState<string[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [isAnalyzingAgent, setIsAnalyzingAgent] = useState(false);
  const [currentPhase, setCurrentPhase] = useState("");
  const resultRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  // ── Component-wise analysis state ──────────────────────────────────────────
  const [cwAnalysis, setCwAnalysis] = useState<ThreatAnalysisResponse | null>(null);
  const [cwThreats, setCwThreats] = useState<ThreatItem[]>([]);
  const [cwInteractions, setCwInteractions] = useState<InteractionSummary[]>([]);
  const [cwMitigations, setCwMitigations] = useState<MitigationItem[]>([]);
  const [cwProgress, setCwProgress] = useState(0);
  const [isRunningCw, setIsRunningCw] = useState(false);
  const cwPollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const domains = [
    { value: "general", label: "General Purpose" },
    { value: "finance", label: "Financial Services" },
    { value: "healthcare", label: "Healthcare & Medical" },
    { value: "ecommerce", label: "E-Commerce & Retail" },
    { value: "government", label: "Government & Public Sector" },
    { value: "education", label: "Education" },
    { value: "manufacturing", label: "Manufacturing & Industrial" },
    { value: "technology", label: "Technology & SaaS" },
    { value: "energy", label: "Energy & Utilities" },
    { value: "cloud", label: "Cloud Infrastructure" },
    { value: "mobile", label: "Mobile Applications" },
    { value: "api", label: "API Services" },
    { value: "blockchain", label: "Blockchain & Crypto" },
    { value: "gaming", label: "Gaming" },
    { value: "automotive", label: "Automotive & Mobility" },
    { value: "industrial", label: "Industrial Control Systems" },
    { value: "embedded", label: "Embedded Systems" },
    { value: "iot", label: "IoT & Edge" },
    { value: "robotics", label: "Robotics & Automation" },
    { value: "aerospace", label: "Aerospace & Avionics" },
  ];

  const complianceFrameworks = [
    { value: "pci-dss", label: "PCI-DSS" },
    { value: "hipaa", label: "HIPAA" },
    { value: "gdpr", label: "GDPR" },
    { value: "soc2", label: "SOC 2" },
    { value: "iso27001", label: "ISO 27001" },
    { value: "nist", label: "NIST" },
    { value: "owasp", label: "OWASP" },
    { value: "fedramp", label: "FedRAMP" },
    { value: "ccpa", label: "CCPA" },
    { value: "sox", label: "SOX" },
    { value: "fisma", label: "FISMA" },
    { value: "iso21434", label: "ISO 21434 (Automotive)" },
    { value: "iso26262", label: "ISO 26262 (Functional Safety)" },
    { value: "unr155", label: "UN R155 (Vehicle Cyber)" },
    { value: "iec62443", label: "IEC 62443 (Industrial)" },
    { value: "iso22301", label: "ISO 22301 (Business Continuity)" },
  ];

  const threatFrameworks = [
    { value: "stride", label: "STRIDE", desc: "Spoofing, Tampering, Repudiation, Info Disclosure, DoS, Elevation of Privilege" },
    { value: "pasta", label: "PASTA", desc: "Process for Attack Simulation & Threat Analysis (7-stage)" },
    { value: "dread", label: "DREAD", desc: "Quantitative scoring: Damage, Reproducibility, Exploitability, Affected, Discoverability" },
    { value: "linddun", label: "LINDDUN", desc: "Privacy-focused: Linkability, Identifiability, Non-repudiation, Detectability, Disclosure, Unawareness, Non-compliance" },
    { value: "octave", label: "OCTAVE", desc: "Operationally Critical Threat, Asset, and Vulnerability Evaluation" },
    { value: "mitre-attack", label: "MITRE ATT&CK", desc: "Tactics, Techniques & Procedures mapped to ATT&CK Enterprise" },
    { value: "kill-chain", label: "Cyber Kill Chain", desc: "Lockheed Martin 7-phase intrusion campaign analysis" },
    { value: "trike", label: "TRIKE", desc: "Risk-acceptance model: actor/asset permission matrix with threat enumeration" },
    { value: "vast", label: "VAST", desc: "Visual, Agile & Simple: Application + Operational threat models for DevSecOps" },
  ];

  const analysisModes = [
    { value: "basic", label: "Basic Analysis", desc: "Threat analysis with mitigations (uses selected framework)" },
    { value: "comprehensive", label: "Comprehensive", desc: framework === "stride" ? "Full analysis + threat matrix + architecture diagram" : "Full analysis + architecture diagram" },
    ...(framework === "stride" ? [
      { value: "component_wise", label: "Component-Wise", desc: "Per-component STRIDE table (SDL-style: each asset gets S/T/R/I/D/E analysis)" },
      { value: "matrix", label: "Matrix Only", desc: "STRIDE threat matrix table (categories vs components)" },
    ] : []),
    { value: "diagram", label: "Diagram Only", desc: "SDL architecture diagram" },
  ];

  // Fetch available models when server type changes
  useEffect(() => {
    fetchModels();
  }, [serverType]);

  // Update server URL when type changes — restore last-used URL for that type
  useEffect(() => {
    const LOCAL_PROVIDERS = ["lmstudio", "ollama", "azure"];
    const DEFAULTS: Record<string, string> = {
      lmstudio: "http://localhost:1234",
      ollama: "http://localhost:11434",
      azure: "",
    };
    if (LOCAL_PROVIDERS.includes(serverType)) {
      const saved = localStorage.getItem(`cw_server_url_${serverType}`);
      setServerUrl(saved ?? DEFAULTS[serverType] ?? "");
    } else {
      setServerUrl(""); // Cloud providers don't need a URL
    }
  }, [serverType]);

  // Persist the URL whenever the user edits it
  useEffect(() => {
    const LOCAL_PROVIDERS = ["lmstudio", "ollama", "azure"];
    if (LOCAL_PROVIDERS.includes(serverType) && serverUrl) {
      localStorage.setItem(`cw_server_url_${serverType}`, serverUrl);
    }
  }, [serverUrl, serverType]);

  // Hardcoded model lists for local/cloud providers
  const huggingfaceModels = [
    { id: "llama-3.2-1b", name: "Llama 3.2 1B", size: "~2GB" },
    { id: "llama-3.2-3b", name: "Llama 3.2 3B", size: "~6GB" },
    { id: "tinyllama", name: "TinyLlama 1.1B", size: "~2GB" },
    { id: "phi-2", name: "Microsoft Phi-2", size: "~3GB" },
    { id: "gemma-2b", name: "Google Gemma 2B", size: "~5GB" },
  ];

  const copilotModels = [
    { id: "openai/gpt-4o", name: "GPT-4o", size: "Cloud" },
    { id: "openai/gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
    { id: "meta/Meta-Llama-3.1-405B-Instruct", name: "Llama 3.1 405B Instruct", size: "Cloud" },
    { id: "mistral-ai/Mistral-Large-2", name: "Mistral Large 2", size: "Cloud" },
    { id: "deepseek/DeepSeek-R1", name: "DeepSeek R1", size: "Cloud" },
  ];

  const openaiModels = [
    { id: "gpt-4o", name: "GPT-4o", size: "Cloud" },
    { id: "gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
    { id: "gpt-4-turbo", name: "GPT-4 Turbo", size: "Cloud" },
    { id: "o3-mini", name: "o3-mini", size: "Cloud" },
    { id: "o1", name: "o1", size: "Cloud" },
    { id: "gpt-3.5-turbo", name: "GPT-3.5 Turbo", size: "Cloud" },
  ];

  const anthropicModels = [
    { id: "claude-opus-4-5-20251101", name: "Claude Opus 4.5", size: "Cloud" },
    { id: "claude-sonnet-4-5-20251101", name: "Claude Sonnet 4.5", size: "Cloud" },
    { id: "claude-haiku-4-5-20251001", name: "Claude Haiku 4.5", size: "Cloud" },
    { id: "claude-3-5-sonnet-20241022", name: "Claude 3.5 Sonnet", size: "Cloud" },
  ];

  const geminiModels = [
    { id: "gemini-2.0-flash", name: "Gemini 2.0 Flash", size: "Cloud" },
    { id: "gemini-1.5-pro", name: "Gemini 1.5 Pro", size: "Cloud" },
    { id: "gemini-1.5-flash", name: "Gemini 1.5 Flash", size: "Cloud" },
  ];

  const azureModels = [
    { id: "gpt-4o", name: "GPT-4o (deployment name)", size: "Cloud" },
    { id: "gpt-4-turbo", name: "GPT-4 Turbo (deployment name)", size: "Cloud" },
    { id: "gpt-35-turbo", name: "GPT-3.5 Turbo (deployment name)", size: "Cloud" },
  ];

  const openrouterModels = [
    { id: "openai/gpt-4o", name: "OpenAI GPT-4o", size: "Cloud" },
    { id: "anthropic/claude-3.5-sonnet", name: "Anthropic Claude 3.5 Sonnet", size: "Cloud" },
    { id: "google/gemini-2.0-flash", name: "Google Gemini 2.0 Flash", size: "Cloud" },
    { id: "meta-llama/llama-3.1-405b-instruct", name: "Meta Llama 3.1 405B", size: "Cloud" },
    { id: "mistralai/mistral-large", name: "Mistral Large", size: "Cloud" },
    { id: "deepseek/deepseek-r1", name: "DeepSeek R1", size: "Cloud" },
  ];

  const fetchModels = async () => {
    setIsLoadingModels(true);
    try {
      const hardcoded: Record<string, typeof huggingfaceModels> = {
        huggingface: huggingfaceModels,
        copilot: copilotModels,
        openai: openaiModels,
        anthropic: anthropicModels,
        gemini: geminiModels,
        azure: azureModels,
        openrouter: openrouterModels,
      };

      if (hardcoded[serverType]) {
        const list = hardcoded[serverType];
        setModels(list);
        setSelectedModel(list[0].id);
        toast.success(`${serverType} models loaded`);
      } else {
        const urlParam = serverUrl ? `?server_url=${encodeURIComponent(serverUrl)}` : "";
        const response = await fetch(`${API_BASE_URL}/api/v1/ai/models/${serverType}${urlParam}`);
        if (response.ok) {
          const data = await response.json();
          setModels(data.models || []);
          if (data.models && data.models.length > 0) {
            setSelectedModel(data.models[0].id);
          }
        } else {
          toast.error(`Failed to fetch ${serverType} models. Is the service running?`);
        }
      }
    } catch (error) {
      toast.error(`Error connecting to ${serverType}: ${error}`);
    } finally {
      setIsLoadingModels(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      
      // Validate architecture file
      const formData = new FormData();
      formData.append("file", file);
      
      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/ai/validate-architecture`, {
          method: "POST",
          body: formData,
        });
        
        if (response.ok) {
          const data = await response.json();
          setValidation(data);
          
          if (data.score >= 70) {
            toast.success(`Architecture validated! Score: ${data.score}%`);
          } else {
            toast.warning(`Architecture needs improvement. Score: ${data.score}%`);
          }
        }
      } catch (error) {
        console.error("Validation error:", error);
      }
    }
  };

  const handleAnalyze = async () => {
    if (!activeProjectId) {
      toast.error("Please select a project before running an analysis");
      return;
    }
    if (!selectedFile || !selectedModel) {
      toast.error("Please select a file and model");
      return;
    }

    setIsAnalyzing(true);
    setIsStreaming(true);
    setAnalysisResult(null);
    setStreamingText("");
    setCurrentPhase("Initializing async job...");
    setValidation(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("service_type", serverType);
    formData.append("model", selectedModel);
    formData.append("analysis_mode", analysisMode);
    formData.append("framework", framework);
    formData.append("domain", domain);
    formData.append("compliance", compliance.join(","));
    formData.append("api_key", apiKey);
    formData.append("server_url", serverUrl);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/threat-model/async`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json();
        toast.error(`Analysis failed to start: ${error.detail}`);
        setIsAnalyzing(false);
        setIsStreaming(false);
        return;
      }

      const { job_id, status } = await response.json();
      setCurrentPhase(`Job spawned. Job ID: ${job_id}`);
      
      const fw = threatFrameworks.find((f) => f.value === framework);
      
      // Save original architecture file content for potential retries
      let architectureContent = "";
      try {
        architectureContent = await selectedFile.text();
      } catch (e) {
        console.error("Failed to read architecture file for retry data:", e);
      }

      // Save initial running report
      const initialReport = await createThreatReport({
        filename: selectedFile.name,
        framework,
        frameworkLabel: fw?.label ?? framework.toUpperCase(),
        analysisMode,
        domain,
        compliance,
        model: selectedModel,
        service: serverType,
        timestamp: new Date().toISOString(),
        content: "Generating your threat model in the background. You can navigate away and check the Reports tab later...",
        jobId: job_id,
        status: "running",
        sourceArchitecture: architectureContent,
        projectId: activeProjectId ?? undefined,
      });
      
      if (!initialReport) {
        toast.error("Failed to create threat report");
        setIsAnalyzing(false);
        setIsStreaming(false);
        return;
      }

      // Rapid polling mechanism for active streaming view
      const pollInterval = setInterval(async () => {
        try {
          const pollRes = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${job_id}`);
          if (!pollRes.ok) return;
          const jobData = await pollRes.json();
          
          if (jobData.status === "completed" && jobData.result) {
            clearInterval(pollInterval);
            setIsStreaming(false);
            setIsAnalyzing(false);
            setStreamingText("");
            setAnalysisResult({
              threat_model: jobData.result.threat_model,
              service_used: jobData.result.service_used,
              model_used: jobData.result.model_used,
              timestamp: jobData.result.timestamp,
            });
            setCurrentPhase("Completed!");
            
            // Update report with completed content
            await updateThreatReport(initialReport.id, {
              status: "completed",
              content: jobData.result.threat_model
            });
            toast.success("Threat analysis completed and saved to Reports!");
          } else if (jobData.status === "failed") {
            clearInterval(pollInterval);
            setIsStreaming(false);
            setIsAnalyzing(false);
            setCurrentPhase("Job Failed");
            
            await updateThreatReport(initialReport.id, {
              status: "failed",
              error: jobData.error
            });
            toast.error(`Job failed: ${jobData.error}`);
          } else {
            // Still running 
            if (jobData.partial_content) {
              setStreamingText(jobData.partial_content);
            }
            setCurrentPhase(jobData.message ? `${jobData.message} (${jobData.progress}%)` : `Running… (${jobData.progress}%)`);
          }
        } catch (err) {
          console.error("Poll error", err);
        }
      }, 1000);

    } catch (error) {
      toast.error(`Error: ${error}`);
      setIsAnalyzing(false);
      setIsStreaming(false);
    }
  };

  const handleAnalyzeWithAgent = async () => {
    if (!activeProjectId) {
      toast.error("Please select a project before running an analysis");
      return;
    }
    if (!selectedFile || !selectedModel) {
      toast.error("Please select a file and model");
      return;
    }

    setIsAnalyzingAgent(true);
    setIsStreaming(true);
    setAnalysisResult(null);
    setStreamingText("");
    setCurrentPhase("Starting agent (Reflexion loop)...");
    setValidation(null);

    let architectureContent = "";
    try {
      architectureContent = await selectedFile.text();
    } catch (e) {
      toast.error("Could not read the selected file.");
      setIsAnalyzingAgent(false);
      setIsStreaming(false);
      return;
    }

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/agent/threat-model`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          architecture: architectureContent,
          service_type: serverType,
          model: selectedModel,
          api_key: apiKey,
          server_url: serverUrl,
          framework,
          analysis_mode: analysisMode,
          domain,
          compliance: compliance.join(","),
          max_retries: getAgentConfig().maxRetries,
          temperature: getLLMConfig().temperature,
          max_tokens: getAgentConfig().agentMaxTokens,
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        toast.error(`Agent failed to start: ${error.detail}`);
        setIsAnalyzingAgent(false);
        setIsStreaming(false);
        return;
      }

      const { job_id } = await response.json();
      setCurrentPhase(`Agent job spawned. ID: ${job_id}`);

      const fw = threatFrameworks.find((f) => f.value === framework);

      const initialReport = await createThreatReport({
        filename: selectedFile.name,
        framework,
        frameworkLabel: fw?.label ?? framework.toUpperCase(),
        analysisMode,
        domain,
        compliance,
        model: selectedModel,
        service: serverType,
        timestamp: new Date().toISOString(),
        content: "[Agent] Generating threat model via Reflexion loop...",
        jobId: job_id,
        status: "running",
        sourceArchitecture: architectureContent,
        projectId: activeProjectId ?? undefined,
      });
      
      if (!initialReport) {
        toast.error("Failed to create threat report");
        setIsAnalyzingAgent(false);
        setIsStreaming(false);
        return;
      }

      const pollInterval = setInterval(async () => {
        try {
          const pollRes = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${job_id}`);
          if (!pollRes.ok) return;
          const jobData = await pollRes.json();

          if (jobData.status === "completed" && jobData.result) {
            clearInterval(pollInterval);
            setIsStreaming(false);
            setIsAnalyzingAgent(false);
            setStreamingText("");
            // Agent result is nested: result.result contains the Markdown string
            const threatModelText = jobData.result.result ?? jobData.result.threat_model ?? "";
            setAnalysisResult({
              threat_model: threatModelText,
              service_used: serverType,
              model_used: selectedModel,
              timestamp: jobData.result.timestamp,
            });
            setCurrentPhase(`Completed! (${jobData.result.retries ?? 0} repair retries)`);
            await updateThreatReport(initialReport.id, {
              status: "completed",
              content: threatModelText,
            });
            toast.success("Agent threat analysis completed and saved to Reports!");
          } else if (jobData.status === "failed") {
            clearInterval(pollInterval);
            setIsStreaming(false);
            setIsAnalyzingAgent(false);
            setCurrentPhase("Agent job failed");
            await updateThreatReport(initialReport.id, { status: "failed", error: jobData.error });
            toast.error(`Agent failed: ${jobData.error}`);
          } else {
            if (jobData.partial_content) setStreamingText(jobData.partial_content);
            setCurrentPhase(jobData.message ? `[Agent] ${jobData.message} (${jobData.progress ?? 0}%)` : `[Agent] Running… (${jobData.progress ?? 0}%)`);
          }
        } catch (err) {
          console.error("Poll error", err);
        }
      }, 1500);
    } catch (error) {
      toast.error(`Error: ${error}`);
      setIsAnalyzingAgent(false);
      setIsStreaming(false);
    }
  };

  // ── Component-wise analysis (inline LangGraph pipeline) ────────────────────
  const handleComponentWiseAnalysis = async () => {
    if (!activeProjectId) {
      toast.error("Please select a project before running an analysis");
      return;
    }
    if (!selectedFile || !selectedModel) {
      toast.error("Please select a file and model");
      return;
    }

    let architectureContent = "";
    try {
      architectureContent = await selectedFile.text();
    } catch {
      toast.error("Could not read the selected file");
      return;
    }

    const req: ThreatAnalysisRequest = {
      architecture_text: architectureContent,
      project_id: activeProjectId ?? undefined,
      domain,
      compliance,
      backend: serverType as any,
      model: selectedModel,
      api_key: apiKey || undefined,
      ollama_url: serverType === "ollama" ? serverUrl : undefined,
      lmstudio_url: serverType === "lmstudio" ? serverUrl : undefined,
      enable_rag: getRAGConfig().enableRag,
      temperature: getLLMConfig().temperature,
      max_tokens: getLLMConfig().maxTokens,
      top_p: getLLMConfig().topP,
      repeat_penalty: getLLMConfig().repeatPenalty,
    };

    setIsRunningCw(true);
    setCwProgress(0);
    setCurrentPhase("Starting component-wise analysis…");
    setCwAnalysis(null);
    setCwThreats([]);
    setCwInteractions([]);
    setCwMitigations([]);
    setAnalysisResult(null);
    setStreamingText("");
    setValidation(null);

    try {
      const job = await runComponentAnalysis(req);
      setCurrentPhase(`Job created: ${job.job_id}`);
      toast.info("Component-wise analysis started — polling for results…");

      // Save initial running report
      const fw = threatFrameworks.find((f) => f.value === framework);
      const initialReport = await createThreatReport({
        filename: selectedFile.name,
        framework,
        frameworkLabel: fw?.label ?? "STRIDE",
        analysisMode: "component_wise",
        domain,
        compliance,
        model: selectedModel,
        service: serverType,
        timestamp: new Date().toISOString(),
        content: "[Component-Wise] Generating structured STRIDE analysis via LangGraph pipeline...",
        jobId: job.job_id,
        status: "running",
        sourceArchitecture: architectureContent,
        analysisId: job.analysis_id,
        projectId: activeProjectId ?? undefined,
      });

      cwPollRef.current = setInterval(async () => {
        try {
          const status = await pollComponentJob(job.job_id);
          setCwProgress(status.progress ?? 0);
          setCurrentPhase(
            status.status === "running"
              ? status.message
                ? `${status.message} (${status.progress ?? 0}%)`
                : `Running… ${status.progress ?? 0}%`
              : status.status === "completed"
              ? "Completed!"
              : "Failed"
          );

          if (status.status === "completed") {
            if (cwPollRef.current) clearInterval(cwPollRef.current);
            cwPollRef.current = null;
            setIsRunningCw(false);
            toast.success("Component-wise analysis complete!");

            // Fetch structured results
            try {
              const [analysis, threatsList, interactionsList, mitigationsList] = await Promise.all([
                getAnalysis(job.analysis_id, true),   // full=true for report_json
                getThreats(job.analysis_id, { limit: 200 }),
                getInteractions(job.analysis_id),
                getMitigations(job.analysis_id),
              ]);
              setCwAnalysis(analysis);
              setCwThreats(threatsList);
              setCwInteractions(interactionsList);
              setCwMitigations(mitigationsList);

              // Generate markdown and save to reports (pass report_json for richer detail)
              const markdown = generateMarkdownFromAnalysis(
                analysis, threatsList, interactionsList, mitigationsList,
                analysis.report_json as Record<string, unknown> | undefined,
              );
              if (initialReport) {
                await updateThreatReport(initialReport.id, {
                  status: "completed",
                  content: markdown,
                });
              }
            } catch (e: any) {
              toast.error(`Failed to load results: ${e.message}`);
            }
          } else if (status.status === "failed") {
            if (cwPollRef.current) clearInterval(cwPollRef.current);
            cwPollRef.current = null;
            setIsRunningCw(false);
            if (initialReport) {
              await updateThreatReport(initialReport.id, {
                status: "failed",
                error: status.error,
              });
            }
            toast.error(`Analysis failed: ${status.error}`);
          }
        } catch {
          /* ignore transient poll errors */
        }
      }, 1500);
    } catch (e: any) {
      toast.error(`Failed to start: ${e.message}`);
      setIsRunningCw(false);
    }
  };

  // Cleanup component-wise poll on unmount
  useEffect(() => {
    return () => {
      if (cwPollRef.current) clearInterval(cwPollRef.current);
    };
  }, []);

  // Custom ReactMarkdown components to render Mermaid diagrams and styled tables
  const markdownComponents = {
    code({ className, children, ...props }: any) {
      const match = /language-(\w+)/.exec(className || "");
      const lang = match?.[1];
      const codeString = String(children).replace(/\n$/, "");

      if (lang === "mermaid") {
        return (
          <MermaidDiagram
            chart={codeString}
            fixConfig={{ serviceType: serverType, model: selectedModel, apiKey, serverUrl }}
          />
        );
      }

      // For other code blocks, render as normal
      if (lang) {
        return (
          <pre className="bg-muted rounded-lg p-4 overflow-x-auto">
            <code className={className} {...props}>
              {children}
            </code>
          </pre>
        );
      }

      // Inline code
      return (
        <code className="bg-muted px-1.5 py-0.5 rounded text-sm" {...props}>
          {children}
        </code>
      );
    },
    // Table components for proper styling
    table({ children, ...props }: any) {
      return (
        <div className="overflow-x-auto my-4 rounded-lg border border-border">
          <table className="w-full text-sm border-collapse" {...props}>
            {children}
          </table>
        </div>
      );
    },
    thead({ children, ...props }: any) {
      return (
        <thead className="bg-muted/70 border-b border-border" {...props}>
          {children}
        </thead>
      );
    },
    th({ children, ...props }: any) {
      return (
        <th className="px-3 py-2 text-left font-semibold text-foreground" {...props}>
          {children}
        </th>
      );
    },
    td({ children, ...props }: any) {
      return (
        <td className="px-3 py-2 border-t border-border" {...props}>
          {children}
        </td>
      );
    },
    tr({ children, ...props }: any) {
      return (
        <tr className="hover:bg-muted/40 transition-colors" {...props}>
          {children}
        </tr>
      );
    },
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        <div className="space-y-2">
          <div className="flex items-center gap-3">
            <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
              <Shield className="h-10 w-10 text-primary" />
              AI Threat Modeler
            </h1>
            {activeProject && (
              <Badge variant="outline" className="text-xs">
                Project: {activeProject.name}
              </Badge>
            )}
          </div>
          <p className="text-muted-foreground text-lg">
            Universal STRIDE-based threat analysis with Ollama & LMStudio • Domain-specific analysis • Compliance frameworks
          </p>
        </div>

        {/* Info Banner */}
        <Alert>
          <Info className="h-4 w-4" />
          <AlertDescription>
            <strong>Features:</strong> Professional STRIDE analysis • Threat matrices • Architecture diagrams • 
            Domain-specific insights • Compliance validation • Multiple file formats (MD, YAML, VSDX, DrawIO)
          </AlertDescription>
        </Alert>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Configuration Panel */}
          <Card className="lg:col-span-1">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-5 w-5" />
                AI Configuration
              </CardTitle>
              <CardDescription>Configure AI service and model</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Server Type Selection */}
              <div className="space-y-2">
                <Label>🖥️ AI Server Type</Label>
                <Select value={serverType} onValueChange={(value: any) => { setServerType(value); localStorage.setItem("cw_server_type", value); }}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select AI server type" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ollama">🦙 Ollama</SelectItem>
                    <SelectItem value="lmstudio">🖥️ LMStudio</SelectItem>
                    <SelectItem value="huggingface">🤗 Hugging Face (Local)</SelectItem>
                    <SelectItem value="copilot">🤖 Copilot SDK (GitHub)</SelectItem>
                    <SelectItem value="openai">🤖 OpenAI</SelectItem>
                    <SelectItem value="anthropic">🟣 Anthropic</SelectItem>
                    <SelectItem value="gemini">💎 Google Gemini</SelectItem>
                    <SelectItem value="azure">☁️ Azure OpenAI</SelectItem>
                    <SelectItem value="openrouter">🔀 OpenRouter</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {/* Server URL - only for Ollama, LMStudio, Azure */}
              {(serverType === "ollama" || serverType === "lmstudio" || serverType === "azure") && (
                <div className="space-y-2">
                  <Label>{serverType === "azure" ? "Azure Endpoint URL" : "Server URL"}</Label>
                  <Input
                    value={serverUrl}
                    onChange={(e) => setServerUrl(e.target.value)}
                    placeholder={
                      serverType === "ollama" ? "http://localhost:11434" :
                      serverType === "lmstudio" ? "http://localhost:1234" :
                      "https://<resource>.openai.azure.com"
                    }
                  />
                </div>
              )}

              {/* API Key - for cloud providers */}
              {CLOUD_PROVIDERS.includes(serverType) && (
                <div className="space-y-2">
                  <Label>🔑 API Key</Label>
                  <Input
                    type="password"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder={getApiKeyPlaceholder(serverType)}
                  />
                  <p className="text-xs text-muted-foreground">{getApiKeyHint(serverType)}</p>
                </div>
              )}

              {/* Model Selection */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>🤖 AI Model</Label>
                  <Button 
                    variant="ghost" 
                    size="sm" 
                    onClick={fetchModels}
                    disabled={isLoadingModels}
                  >
                    {isLoadingModels ? <Loader2 className="h-4 w-4 animate-spin" /> : "🔄 Refresh"}
                  </Button>
                </div>
                <Select value={selectedModel} onValueChange={setSelectedModel} disabled={models.length === 0}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select model..." />
                  </SelectTrigger>
                  <SelectContent>
                    {models.map((model) => (
                      <SelectItem key={model.id} value={model.id}>
                        {model.name} {model.size && `(${model.size})`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {models.length === 0 && (
                  <p className="text-sm text-muted-foreground">
                    No models available. Make sure {serverType} is running.
                  </p>
                )}
              </div>

              {models.length > 0 && (
                <Alert>
                  <CheckCircle2 className="h-4 w-4" />
                  <AlertDescription>
                    {models.length} model{models.length > 1 ? 's' : ''} available
                  </AlertDescription>
                </Alert>
              )}
            </CardContent>
          </Card>

          {/* Analysis Panel */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Threat Analysis
              </CardTitle>
              <CardDescription>Upload architecture and configure analysis parameters</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <Tabs defaultValue="upload" className="w-full">
                <TabsList className="grid w-full grid-cols-3">
                  <TabsTrigger value="upload">📁 Upload</TabsTrigger>
                  <TabsTrigger value="config">⚙️ Configuration</TabsTrigger>
                  <TabsTrigger value="advanced">🎯 Advanced</TabsTrigger>
                </TabsList>

                <TabsContent value="upload" className="space-y-4">
                  {/* File Upload */}
                  <div className="space-y-2">
                    <Label htmlFor="architecture-file">Architecture File</Label>
                    <div className="flex items-center gap-3">
                      <Input
                        id="architecture-file"
                        type="file"
                        accept=".md,.txt,.yaml,.yml,.vsdx,.drawio,.xml"
                        onChange={handleFileChange}
                        className="cursor-pointer"
                      />
                      {selectedFile && (
                        <Button variant="ghost" size="icon" onClick={() => setSelectedFile(null)}>
                          ✕
                        </Button>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Supported: MD, TXT, YAML, VSDX, DrawIO, XML
                    </p>
                  </div>

                  {/* Validation Results */}
                  {validation && (
                    <Alert className={validation.score >= 70 ? "border-green-500" : "border-yellow-500"}>
                      <AlertCircle className="h-4 w-4" />
                      <AlertDescription>
                        <div className="space-y-2">
                          <p className="font-semibold">
                            Completeness Score: {validation.score}%
                          </p>
                          {validation.found_sections?.length > 0 && (
                            <div>
                              <p className="text-sm font-medium">Found Sections:</p>
                              <div className="flex flex-wrap gap-1 mt-1">
                                {validation.found_sections.map((section: string) => (
                                  <Badge key={section} variant="secondary" className="text-xs">
                                    ✓ {section}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          )}
                          {validation.missing_sections?.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-yellow-600 dark:text-yellow-400">Missing Sections:</p>
                              <div className="flex flex-wrap gap-1 mt-1">
                                {validation.missing_sections.map((section: string) => (
                                  <Badge key={section} variant="outline" className="text-xs">
                                    ⚠ {section}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      </AlertDescription>
                    </Alert>
                  )}
                </TabsContent>

                <TabsContent value="config" className="space-y-4">
                  {/* Threat Modeling Framework */}
                  <div className="space-y-2">
                    <Label>🧠 Threat Modeling Framework</Label>
                    <Select value={framework} onValueChange={(v) => { setFramework(v); if (v !== "stride" && (analysisMode === "matrix" || analysisMode === "component_wise")) setAnalysisMode("basic"); }}>
                      <SelectTrigger>
                        <SelectValue placeholder="Select framework" />
                      </SelectTrigger>
                      <SelectContent>
                        {threatFrameworks.map((fw) => (
                          <SelectItem key={fw.value} value={fw.value}>
                            <div className="flex flex-col">
                              <span>{fw.label}</span>
                              <span className="text-xs text-muted-foreground">{fw.desc}</span>
                            </div>
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  {/* Analysis Mode */}
                  <div className="space-y-2">
                    <Label>📊 Analysis Mode</Label>
                    <Select value={analysisMode} onValueChange={setAnalysisMode}>
                      <SelectTrigger>
                        <SelectValue placeholder="Select analysis mode" />
                      </SelectTrigger>
                      <SelectContent>
                        {analysisModes.map((mode) => (
                          <SelectItem key={mode.value} value={mode.value}>
                            <div className="flex flex-col">
                              <span>{mode.label}</span>
                              <span className="text-xs text-muted-foreground">{mode.desc}</span>
                            </div>
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  {/* Domain Selection */}
                  <div className="space-y-2">
                    <Label>🏢 Application Domain</Label>
                    <Select value={domain} onValueChange={setDomain}>
                      <SelectTrigger>
                        <SelectValue placeholder="Select domain" />
                      </SelectTrigger>
                      <SelectContent>
                        {domains.map((d) => (
                          <SelectItem key={d.value} value={d.value}>
                            {d.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <p className="text-xs text-muted-foreground">
                      Domain-specific threat patterns and recommendations
                    </p>
                  </div>
                </TabsContent>

                <TabsContent value="advanced" className="space-y-4">
                  {/* Compliance Frameworks */}
                  <div className="space-y-2">
                    <Label>🔒 Compliance Frameworks</Label>
                    <div className="grid grid-cols-2 gap-2 max-h-48 overflow-y-auto p-2 border rounded-lg">
                      {complianceFrameworks.map((framework) => (
                        <div key={framework.value} className="flex items-center space-x-2">
                          <Checkbox
                            id={framework.value}
                            checked={compliance.includes(framework.value)}
                            onCheckedChange={(checked) => {
                              if (checked) {
                                setCompliance([...compliance, framework.value]);
                              } else {
                                setCompliance(compliance.filter(f => f !== framework.value));
                              }
                            }}
                          />
                          <label
                            htmlFor={framework.value}
                            className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70 cursor-pointer"
                          >
                            {framework.label}
                          </label>
                        </div>
                      ))}
                    </div>
                    {compliance.length > 0 && (
                      <p className="text-xs text-muted-foreground">
                        Selected: {compliance.map(c => complianceFrameworks.find(f => f.value === c)?.label ?? c).join(", ")}
                      </p>
                    )}
                  </div>
                </TabsContent>
              </Tabs>

              {/* Analyze Buttons — stacked vertically */}
              <div className="flex flex-col gap-2 mt-2">
                {analysisMode === "component_wise" ? (
                  <>
                    <div className="rounded-md border border-blue-200 bg-blue-50 dark:bg-blue-950/30 dark:border-blue-800 px-4 py-3 text-sm text-blue-800 dark:text-blue-300">
                      <strong>Component-Wise</strong> analysis runs the LangGraph pipeline with structured per-component STRIDE results, RAG enrichment, and a normalised database view. Results are saved to Reports automatically.
                    </div>
                    <Button
                      className="w-full"
                      size="lg"
                      onClick={handleComponentWiseAnalysis}
                      disabled={!activeProjectId || !selectedFile || !selectedModel || isRunningCw}
                    >
                      {isRunningCw ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Analyzing… {cwProgress}%
                        </>
                      ) : (
                        <>
                          <Zap className="mr-2 h-4 w-4" />
                          Run Component-Wise Analysis
                        </>
                      )}
                    </Button>
                    {isRunningCw && (
                      <div className="space-y-1">
                        <Progress value={cwProgress} className="h-2" />
                        <p className="text-xs text-muted-foreground flex items-center gap-1">
                          <Loader2 className="h-3 w-3 animate-spin" />
                          {currentPhase}
                        </p>
                      </div>
                    )}
                  </>
                ) : (
                  <>
                    <Button
                      onClick={handleAnalyze}
                      disabled={!activeProjectId || !selectedFile || !selectedModel || isAnalyzing || isAnalyzingAgent}
                      className="w-full"
                      size="lg"
                    >
                      {isAnalyzing ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Analyzing with {selectedModel}...
                        </>
                      ) : (
                        <>
                          <Upload className="mr-2 h-4 w-4" />
                          Run Threat Analysis
                        </>
                      )}
                    </Button>

                    <Button
                      onClick={handleAnalyzeWithAgent}
                      disabled={!activeProjectId || !selectedFile || !selectedModel || isAnalyzing || isAnalyzingAgent}
                      className="w-full"
                      size="lg"
                      variant="secondary"
                      title="Uses a Reflexion loop: generate → validate STRIDE sections → repair → retry (up to 3×)"
                    >
                      {isAnalyzingAgent ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Agent Running...
                        </>
                      ) : (
                        <>
                          <Sparkles className="mr-2 h-4 w-4" />
                          Analyze with Agent
                        </>
                      )}
                    </Button>
                  </>
                )}
              </div>

              {/* Streaming / Phase Indicator */}
              {isStreaming && currentPhase && (
                <div className="flex items-center gap-2 mt-4 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>{currentPhase}</span>
                </div>
              )}

              {/* Analysis Results (streaming or final) */}
              {(streamingText || analysisResult) && (
                <div className="space-y-3 mt-6">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-semibold">
                      {isStreaming ? "\uD83D\uDD04 Streaming Analysis..." : "\uD83D\uDEE1\uFE0F Analysis Results"}
                    </h3>
                    <div className="flex items-center gap-2">
                      {analysisResult && (
                        <>
                          <Badge variant="outline">
                            {analysisResult.service_used}
                          </Badge>
                          <Badge variant="secondary">
                            {analysisResult.model_used}
                          </Badge>
                          <DropdownMenu>
                            <DropdownMenuTrigger asChild>
                              <Button variant="outline" size="sm">
                                <Download className="h-4 w-4 mr-1" />
                                Download
                                <ChevronDown className="h-3 w-3 ml-1" />
                              </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end" className="w-56">
                              <DropdownMenuLabel>Report Formats</DropdownMenuLabel>
                              <DropdownMenuItem
                                onClick={() => {
                                  downloadMarkdown(analysisResult.threat_model);
                                  toast.success("Markdown report downloaded!");
                                }}
                              >
                                📝 Markdown (.md)
                              </DropdownMenuItem>
                              <DropdownMenuItem
                                onClick={async () => {
                                  try {
                                    toast.info("Generating PDF...");
                                    await downloadPDF(resultRef.current, "Threat Analysis Report");
                                    toast.success("PDF report downloaded!");
                                  } catch (err) {
                                    toast.error("PDF export failed: " + (err as Error).message);
                                  }
                                }}
                              >
                                📄 PDF Report (.pdf)
                              </DropdownMenuItem>

                              {/* Diagram-specific formats — shown when diagram content exists */}
                              {(analysisMode === "diagram" ||
                                analysisMode === "comprehensive" ||
                                extractMermaidFromMarkdown(analysisResult.threat_model)) && (
                                <>
                                  <DropdownMenuSeparator />
                                  <DropdownMenuLabel>Diagram Formats</DropdownMenuLabel>
                                  <DropdownMenuItem
                                    onClick={() => {
                                      try {
                                        downloadSVG(resultRef.current);
                                        toast.success("SVG diagram downloaded!");
                                      } catch (err) {
                                        toast.error("SVG export failed: " + (err as Error).message);
                                      }
                                    }}
                                  >
                                    🖼️ SVG Image (.svg)
                                  </DropdownMenuItem>
                                  <DropdownMenuItem
                                    onClick={() => {
                                      try {
                                        const mermaidCode = extractMermaidFromMarkdown(
                                          analysisResult.threat_model
                                        );
                                        if (!mermaidCode) {
                                          toast.error("No diagram found in the analysis");
                                          return;
                                        }
                                        downloadDrawIO(mermaidCode);
                                        toast.success("DrawIO file downloaded!");
                                      } catch (err) {
                                        toast.error("DrawIO export failed: " + (err as Error).message);
                                      }
                                    }}
                                  >
                                    📐 Draw.io (.drawio)
                                  </DropdownMenuItem>
                                </>
                              )}

                              <DropdownMenuSeparator />
                              <DropdownMenuLabel>Threat Model Exchange</DropdownMenuLabel>
                              <DropdownMenuItem
                                onClick={() => {
                                  try {
                                    const mermaidCode = extractMermaidFromMarkdown(
                                      analysisResult.threat_model
                                    );
                                    downloadThreatDragonJSON(
                                      analysisResult.threat_model,
                                      mermaidCode ?? undefined
                                    );
                                    toast.success("OWASP Threat Dragon JSON downloaded!");
                                  } catch (err) {
                                    toast.error("Threat Dragon export failed: " + (err as Error).message);
                                  }
                                }}
                              >
                                🐉 OWASP Threat Dragon (.json)
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </>
                      )}
                    </div>
                  </div>
                  <Card>
                    <CardContent className="pt-6">
                      {/* Agent progress log — shown while the agent is running */}
                      {isAnalyzingAgent && streamingText && (
                        <pre className="text-xs text-muted-foreground bg-muted/50 rounded-lg p-3 mb-4 whitespace-pre-wrap overflow-x-auto max-h-40 overflow-y-auto">
                          {streamingText.trim()}
                        </pre>
                      )}
                      <div
                        ref={resultRef}
                        className="prose prose-sm max-w-none prose-invert max-h-[70vh] overflow-y-auto"
                      >
                        <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                          {analysisResult?.threat_model || (!isAnalyzingAgent ? streamingText : "")}
                        </ReactMarkdown>
                        {isStreaming && (
                          <span className="inline-block w-2 h-5 bg-primary animate-pulse ml-1" />
                        )}
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* ── Component-Wise Structured Results ──────────────────────────── */}
        {cwAnalysis && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Zap className="h-5 w-5 text-primary" />
                Component-Wise STRIDE Results
              </h3>
              <div className="flex items-center gap-2">
                <Badge variant="outline">{serverType}</Badge>
                <Badge variant="secondary">{selectedModel}</Badge>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="outline" size="sm">
                      <Download className="h-4 w-4 mr-1" />
                      Export
                      <ChevronDown className="h-3 w-3 ml-1" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" className="w-56">
                    <DropdownMenuLabel>Report Formats</DropdownMenuLabel>
                    <DropdownMenuItem
                      onClick={() => {
                        const markdown = generateMarkdownFromAnalysis(cwAnalysis, cwThreats, cwInteractions, cwMitigations);
                        downloadMarkdown(markdown);
                        toast.success("Markdown report downloaded!");
                      }}
                    >
                      📝 Markdown (.md)
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      onClick={async () => {
                        try {
                          toast.info("Generating PDF…");
                          const markdown = generateMarkdownFromAnalysis(cwAnalysis, cwThreats, cwInteractions, cwMitigations);
                          // Create a temporary element to render markdown for PDF
                          const tempDiv = document.createElement("div");
                          tempDiv.innerHTML = `<div class="prose prose-sm max-w-none">${markdown.replace(/\n/g, "<br/>")}</div>`;
                          document.body.appendChild(tempDiv);
                          await downloadPDF(tempDiv, "Component-Wise Threat Analysis");
                          document.body.removeChild(tempDiv);
                          toast.success("PDF report downloaded!");
                        } catch (err) {
                          toast.error("PDF export failed: " + (err as Error).message);
                        }
                      }}
                    >
                      📄 PDF Report (.pdf)
                    </DropdownMenuItem>
                    <DropdownMenuSeparator />
                    <DropdownMenuLabel>Structured Data</DropdownMenuLabel>
                    <DropdownMenuItem
                      onClick={() => {
                        const data = {
                          analysis: cwAnalysis,
                          threats: cwThreats,
                          interactions: cwInteractions,
                          mitigations: cwMitigations,
                        };
                        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = url;
                        a.download = "component-wise-analysis.json";
                        a.click();
                        URL.revokeObjectURL(url);
                        toast.success("JSON data downloaded!");
                      }}
                    >
                      💾 JSON Data (.json)
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            </div>
            <ComponentWiseResults
              analysis={cwAnalysis}
              threats={cwThreats}
              interactions={cwInteractions}
              mitigations={cwMitigations}
            />
          </div>
        )}
      </main>
    </div>
  );
};

export default ThreatModeler;
