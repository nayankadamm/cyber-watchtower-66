import { useState, useEffect, useRef } from "react";
import { useProjectContext } from "@/contexts/ProjectContext";
import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Progress } from "@/components/ui/progress";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TestTube, Loader2, Download, AlertCircle, CheckCircle, Info, RefreshCw, Brain, Clipboard, FileUp, History, FileText, X, Sparkles, Upload } from "lucide-react";
import { toast } from "sonner";
import { getThreatReports, createTestCaseReport, updateTestCaseReport, getTestCaseReports, deleteTestCaseReport, type ThreatReport, type TestCaseReport as TCReport } from "@/lib/threat-reports";
import { API_BASE_URL } from "@/lib/api";
import { getLLMConfig, getAgentConfig } from "@/lib/ai-settings";

interface TestCaseTool {
  name: string;
  docker_image?: string;
  command?: string[];
}

interface TestCaseExecution {
  mode: "automated" | "manual";
  tool?: TestCaseTool;
  instructions?: string[];
  checklist?: string[];
}

interface TestCasePrecondition {
  type: string;
  url?: string;
  expected_status?: number;
}

interface TestCaseAssertion {
  type: string;
  operator?: string;
  expected?: unknown;
  value?: string;
  path?: string;
  fail_if_found?: boolean;
}

interface TestCase {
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
  /** v1 legacy */
  steps?: string[];
  expected_result?: string;
  tools?: string[];
}

interface TestCaseSummary {
  total_tests: number;
  by_risk: Record<string, number>;
  coverage?: string[];
}

interface Model {
  id: string;
  name: string;
  size?: string;
}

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
    case "copilot": return "GitHub Personal Access Token with 'models:read' permission.";
    case "openai": return "Your OpenAI API key from platform.openai.com";
    case "anthropic": return "Your Anthropic API key from console.anthropic.com";
    case "gemini": return "Your Google AI Studio API key from aistudio.google.com";
    case "azure": return "Your Azure OpenAI API key. Set the endpoint URL above.";
    case "openrouter": return "Your OpenRouter API key from openrouter.ai";
    default: return "";
  }
}

const TestCases = () => {
  const { activeProjectId } = useProjectContext();
  const [threatModel, setThreatModel] = useState("");
  const [inputTab, setInputTab] = useState("reports");
  const [savedReports, setSavedReports] = useState<ThreatReport[]>([]);
  const [selectedReport, setSelectedReport] = useState<ThreatReport | null>(null);
  const [inputFile, setInputFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const tcRawUploadRef = useRef<HTMLInputElement>(null);
  const [serverType, setServerType] = useState<ServerType>(
    () => (localStorage.getItem("cw_server_type") as ServerType) ?? "lmstudio"
  );
  const [serverUrl, setServerUrl] = useState(() => {
    const savedType = (localStorage.getItem("cw_server_type") as ServerType) ?? "lmstudio";
    const INIT_DEFAULTS: Record<string, string> = { ollama: "http://localhost:11434", lmstudio: "http://localhost:1234", huggingface: "http://localhost:8080" };
    return localStorage.getItem(`cw_server_url_${savedType}`) ?? INIT_DEFAULTS[savedType] ?? "";
  });
  const [apiKey, setApiKey] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [models, setModels] = useState<Model[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isGeneratingAgent, setIsGeneratingAgent] = useState(false);
  const [tcProgress, setTcProgress] = useState(0);
  const [tcAgentProgress, setTcAgentProgress] = useState(0);
  const [coverageThreshold, setCoverageThreshold] = useState(100); // % of threats that must have test cases
  const [rawOutput, setRawOutput] = useState<string>("");         // first-attempt LLM output from agent run
  const [tcReports, setTcReports] = useState<TCReport[]>([]);    // saved TC generation history
  const [isSubmittingFixed, setIsSubmittingFixed] = useState(false);
  const [currentPhase, setCurrentPhase] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [summary, setSummary] = useState<TestCaseSummary | null>(null);

  // Hugging Face models (available locally)
  const huggingfaceModels: Model[] = [
    { id: "meta-llama/Llama-3.2-1B-Instruct", name: "Llama 3.2 1B Instruct", size: "~2.5GB" },
    { id: "meta-llama/Llama-3.2-3B-Instruct", name: "Llama 3.2 3B Instruct", size: "~6GB" },
    { id: "TinyLlama/TinyLlama-1.1B-Chat-v1.0", name: "TinyLlama 1.1B Chat", size: "~2GB" },
    { id: "microsoft/phi-2", name: "Microsoft Phi-2", size: "~5GB" },
    { id: "google/gemma-2b-it", name: "Google Gemma 2B Instruct", size: "~5GB" },
  ];

  // Update server URL when server type changes — restore last-used URL for that type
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
      setServerUrl("");
    }
    setSelectedModel("");
    setModels([]);
  }, [serverType]);

  // Persist the URL whenever the user edits it
  useEffect(() => {
    const LOCAL_PROVIDERS = ["lmstudio", "ollama", "azure"];
    if (LOCAL_PROVIDERS.includes(serverType) && serverUrl) {
      localStorage.setItem(`cw_server_url_${serverType}`, serverUrl);
    }
  }, [serverUrl, serverType]);

  // Auto-fetch models whenever server type changes (mirrors ThreatModeler behaviour)
  useEffect(() => {
    fetchModels();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverType]);

  // Hardcoded cloud/local model lists
  const copilotModels: Model[] = [
    { id: "openai/gpt-4o", name: "GPT-4o", size: "Cloud" },
    { id: "openai/gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
    { id: "meta/Meta-Llama-3.1-405B-Instruct", name: "Llama 3.1 405B Instruct", size: "Cloud" },
    { id: "mistral-ai/Mistral-Large-2", name: "Mistral Large 2", size: "Cloud" },
    { id: "deepseek/DeepSeek-R1", name: "DeepSeek R1", size: "Cloud" },
  ];

  const openaiModels: Model[] = [
    { id: "gpt-4o", name: "GPT-4o", size: "Cloud" },
    { id: "gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
    { id: "gpt-4-turbo", name: "GPT-4 Turbo", size: "Cloud" },
    { id: "o3-mini", name: "o3-mini", size: "Cloud" },
    { id: "o1", name: "o1", size: "Cloud" },
    { id: "gpt-3.5-turbo", name: "GPT-3.5 Turbo", size: "Cloud" },
  ];

  const anthropicModels: Model[] = [
    { id: "claude-opus-4-5-20251101", name: "Claude Opus 4.5", size: "Cloud" },
    { id: "claude-sonnet-4-5-20251101", name: "Claude Sonnet 4.5", size: "Cloud" },
    { id: "claude-haiku-4-5-20251001", name: "Claude Haiku 4.5", size: "Cloud" },
    { id: "claude-3-5-sonnet-20241022", name: "Claude 3.5 Sonnet", size: "Cloud" },
  ];

  const geminiModels: Model[] = [
    { id: "gemini-2.0-flash", name: "Gemini 2.0 Flash", size: "Cloud" },
    { id: "gemini-1.5-pro", name: "Gemini 1.5 Pro", size: "Cloud" },
    { id: "gemini-1.5-flash", name: "Gemini 1.5 Flash", size: "Cloud" },
  ];

  const azureModels: Model[] = [
    { id: "gpt-4o", name: "GPT-4o (deployment name)", size: "Cloud" },
    { id: "gpt-4-turbo", name: "GPT-4 Turbo (deployment name)", size: "Cloud" },
    { id: "gpt-35-turbo", name: "GPT-3.5 Turbo (deployment name)", size: "Cloud" },
  ];

  const openrouterModels: Model[] = [
    { id: "openai/gpt-4o", name: "OpenAI GPT-4o", size: "Cloud" },
    { id: "anthropic/claude-3.5-sonnet", name: "Anthropic Claude 3.5 Sonnet", size: "Cloud" },
    { id: "google/gemini-2.0-flash", name: "Google Gemini 2.0 Flash", size: "Cloud" },
    { id: "meta-llama/llama-3.1-405b-instruct", name: "Meta Llama 3.1 405B", size: "Cloud" },
    { id: "mistralai/mistral-large", name: "Mistral Large", size: "Cloud" },
    { id: "deepseek/deepseek-r1", name: "DeepSeek R1", size: "Cloud" },
  ];

  // Fetch available models
  const fetchModels = async () => {
    const hardcoded: Partial<Record<ServerType, Model[]>> = {
      huggingface: huggingfaceModels,
      copilot: copilotModels,
      openai: openaiModels,
      anthropic: anthropicModels,
      gemini: geminiModels,
      azure: azureModels,
      openrouter: openrouterModels,
    };

    if (hardcoded[serverType]) {
      const list = hardcoded[serverType]!;
      setModels(list);
      if (list.length > 0) setSelectedModel(list[0].id);
      return;
    }

    setIsLoadingModels(true);
    try {
      const urlParam = serverUrl ? `?server_url=${encodeURIComponent(serverUrl)}` : "";
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/models/${serverType}${urlParam}`);
      if (response.ok) {
        const data = await response.json();
        setModels(data.models || []);
        if (data.models?.length > 0) {
          setSelectedModel(data.models[0].id);
        }
      } else {
        toast.error(`Failed to fetch models from ${serverType}`);
      }
    } catch (error) {
      toast.error(`Cannot connect to ${serverType}. Is it running?`);
    } finally {
      setIsLoadingModels(false);
    }
  };

  // Load saved threat model reports and TC reports on mount
  useEffect(() => {
    const load = async () => {
      try {
        const [threats, saved] = await Promise.all([getThreatReports(activeProjectId ?? undefined), getTestCaseReports(activeProjectId ?? undefined)]);
        setSavedReports(threats);
        setTcReports(saved);
        // Restore rawOutput from the most recent completed agent TC report
        // so the "Raw JSON" download button survives a page refresh.
        const latestWithRaw = saved.find((r) => r.status === "completed" && r.rawOutput);
        if (latestWithRaw?.rawOutput) setRawOutput(latestWithRaw.rawOutput);
      } catch (err) {
        console.error("Failed to load reports:", err);
        toast.error("Failed to load saved reports");
      }
    };
    load();
  }, [activeProjectId]);

  const handleSelectReport = (report: ThreatReport) => {
    setSelectedReport(report);
    setThreatModel(report.content);
    toast.success(`Loaded: ${report.filename} (${report.frameworkLabel})`);
  };

  const handleFileLoad = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      setInputFile(file);
      setThreatModel(text);
      toast.success(`Loaded file: ${file.name}`);
    } catch {
      toast.error("Failed to read file");
    }
  };

  const clearInput = () => {
    setThreatModel("");
    setSelectedReport(null);
    setInputFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleGenerate = async () => {
    if (!activeProjectId) {
      toast.error("Please select a project before generating test cases");
      return;
    }
    if (!threatModel.trim()) {
      toast.error("Please provide a threat model to generate test cases from");
      return;
    }

    if (!selectedModel) {
      toast.error("Please select an AI model");
      return;
    }

    setIsGenerating(true);
    setTcProgress(0);
    setCurrentPhase("Initializing async job...");
    setTestCases([]);
    setSummary(null);
    setStreamingText("");

    const formData = new FormData();
    // Re-use logic: if a file is selected, use it. Else convert text to a Blob and upload.
    if (inputFile) {
      formData.append("file", inputFile);
    } else {
      const blob = new Blob([threatModel], { type: "text/plain" });
      const file = new File([blob], "threat_model.txt", { type: "text/plain" });
      formData.append("file", file);
    }
    formData.append("service_type", serverType);
    if (selectedModel) formData.append("model", selectedModel);
    if (apiKey) formData.append("api_key", apiKey);
    if (serverUrl) formData.append("server_url", serverUrl);
    formData.append("temperature", String(getLLMConfig().temperature));
    formData.append("max_tokens", String(getLLMConfig().maxTokens));

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/test-cases/async`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const err = await response.json();
          detail = err.detail ?? detail;
        } catch { /* non-JSON body */ }
        toast.error(`Analysis failed to start: ${detail}`);
        setIsGenerating(false);
        setCurrentPhase("");
        return;
      }

      const { job_id, status } = await response.json();
      setCurrentPhase(`Job spawned. Job ID: ${job_id}`);

      const srcLabel = selectedReport
        ? `${selectedReport.filename} (${selectedReport.frameworkLabel})`
        : inputFile
        ? inputFile.name
        : "Free Text";

      // Save initial running report
      const initialReport = await createTestCaseReport({
        sourceLabel: srcLabel,
        model: selectedModel,
        service: serverType,
        timestamp: new Date().toISOString(),
        totalTests: 0,
        byRisk: {},
        coverage: [],
        testCases: [],
        summary: null,
        content: "Generating test cases in the background. You can navigate away and check the Reports tab later...",
        jobId: job_id,
        status: "running",
        projectId: activeProjectId ?? undefined,
      });
      
      if (!initialReport) {
        toast.error("Failed to create test case report");
        setIsGenerating(false);
        return;
      }

      // Polling mechanism
      const pollInterval = setInterval(async () => {
        try {
          const pollRes = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${job_id}`);
          if (!pollRes.ok) return;
          const jobData = await pollRes.json();
          
          if (jobData.partial_content) {
            setStreamingText(jobData.partial_content);
          }
          
          if (jobData.status === "completed" && jobData.result) {
            clearInterval(pollInterval);
            setIsGenerating(false);
            setTcProgress(100);
            setCurrentPhase("Completed!");
            
            const resultData = jobData.result;
            const cases = resultData.test_cases || [];
            
            const sum: TestCaseSummary | null = resultData.summary ?? (
              cases.length
                ? {
                    total_tests: cases.length,
                    by_risk: cases.reduce((acc: Record<string, number>, tc: any) => {
                      const r = tc.risk_level || "Unknown";
                      acc[r] = (acc[r] || 0) + 1;
                      return acc;
                    }, {}),
                    coverage: [],
                  }
                : null
            );
            
            setTestCases(cases);
            setSummary(sum);

            // Generate content
            let md = "# Security & Penetration Test Cases\\n\\n";
            md += `**Generated on:** ${new Date().toISOString()}\\n\\n`;
            if (sum) {
              md += "## Summary\\n";
              md += `- Total Test Cases: ${sum.total_tests}\\n`;
              if (sum.by_risk) {
                md += "- By Risk Level:\\n";
                Object.entries(sum.by_risk).forEach(([level, count]) => {
                  md += `  - ${level}: ${count}\\n`;
                });
              }
              if (sum.coverage?.length) {
                md += `- Coverage: ${sum.coverage.join(", ")}\\n`;
              }
              md += "\\n";
            }

            if (cases.length === 0) {
              toast.warning("The model returned 0 test cases.");
            } else {
              md += "## Test Cases\\n\\n";
              cases.forEach((tc: any) => {
                md += `### ${tc.id}: ${tc.title}\\n`;
                md += `- **Risk Level**: ${tc.risk_level}\\n`;
                if (tc.category) md += `- **Category**: ${tc.category}\\n`;
                if (tc.threat_id && tc.threat_id !== "N/A") md += `- **Threat ID**: ${tc.threat_id}\\n`;
                if (tc.objective) md += `- **Objective**: ${tc.objective}\\n\\n`;

                if (tc.preconditions?.length) {
                  md += "**Preconditions**:\\n";
                  tc.preconditions.forEach((p: any) => {
                    md += typeof p === "string"
                      ? `- ${p}\\n`
                      : `- [${p.type}] ${p.url ?? ""} → ${p.expected_status ?? ""}\\n`;
                  });
                  md += "\\n";
                }

                if (tc.execution) {
                  md += `**Execution Mode**: ${tc.execution.mode}\\n`;
                  if (tc.execution.tool) {
                    md += `**Tool**: ${tc.execution.tool.name}`;
                    if (tc.execution.tool.docker_image) md += ` (${tc.execution.tool.docker_image})`;
                    md += "\\n";
                    if (tc.execution.tool.command?.length)
                      md += `\`\`\`\\n${tc.execution.tool.command.join(" ")}\\n\`\`\`\\n`;
                  }
                  if (tc.execution.instructions?.length) {
                    md += "**Instructions**:\\n";
                    tc.execution.instructions.forEach((s: string, i: number) => (md += `${i + 1}. ${s}\\n`));
                  }
                  if (tc.execution.checklist?.length) {
                    md += "**Checklist**:\\n";
                    tc.execution.checklist.forEach((s: string) => (md += `- [ ] ${s}\\n`));
                  }
                  md += "\\n";
                }

                if (tc.assertions?.length) {
                  md += "**Assertions**:\\n";
                  tc.assertions.forEach((a: any) => {
                    let line = `- [${a.type}]`;
                    if (a.operator) line += ` ${a.operator}`;
                    if (a.expected !== undefined) line += ` ${JSON.stringify(a.expected)}`;
                    if (a.value !== undefined) line += ` contains "${a.value}"`;
                    md += line + "\\n";
                  });
                  md += "\\n";
                }

                if (!tc.execution && tc.steps?.length) {
                  md += "**Test Steps**:\\n";
                  tc.steps.forEach((step: string) => (md += `${step}\\n`));
                  md += `\\n**Expected Result**: ${tc.expected_result ?? ""}\\n`;
                  if (tc.tools?.length) md += `\\n**Tools**: ${tc.tools.join(", ")}\\n`;
                }

                if (tc.references?.length) md += `\\n**References**: ${tc.references.join(", ")}\\n`;
                md += "\\n---\\n\\n";
              });
            }

            // Update Report
            await updateTestCaseReport(initialReport.id, {
              status: "completed",
              totalTests: sum?.total_tests ?? cases.length,
              byRisk: sum?.by_risk ?? {},
              coverage: sum?.coverage ?? [],
              testCases: cases,
              summary: sum,
              content: md,
            });

            toast.success(`Generated ${cases.length} test cases and saved to Reports!`);

          } else if (jobData.status === "failed") {
            clearInterval(pollInterval);
            setIsGenerating(false);
            setTcProgress(0);
            setCurrentPhase("Job Failed");
            
            await updateTestCaseReport(initialReport.id, {
              status: "failed",
              error: jobData.error
            });
            toast.error(`Job failed: ${jobData.error}`);
          } else {
            setCurrentPhase(jobData.message ? `${jobData.message} (${jobData.progress}%)` : `Running… (${jobData.progress}%)`);
          }
        } catch (err) {
          console.error("Poll error", err);
        }
      }, 1000);

    } catch (error) {
      toast.error(`Network error: ${error}`);
      setIsGenerating(false);
      setCurrentPhase("");
    }
  };

  const handleGenerateWithAgent = async () => {
    if (!activeProjectId) {
      toast.error("Please select a project before generating test cases");
      return;
    }
    if (!threatModel.trim()) {
      toast.error("Please provide a threat model to generate test cases from");
      return;
    }
    if (!selectedModel) {
      toast.error("Please select an AI model");
      return;
    }

    setIsGeneratingAgent(true);
    setTcAgentProgress(0);
    setCurrentPhase("[Agent] Initialising Reflexion loop…");
    setTestCases([]);
    setSummary(null);
    setStreamingText("");

    const formData = new FormData();
    if (inputFile) {
      formData.append("file", inputFile);
    } else {
      const blob = new Blob([threatModel], { type: "text/plain" });
      const file = new File([blob], "threat_model.txt", { type: "text/plain" });
      formData.append("file", file);
    }
    formData.append("service_type", serverType);
    if (selectedModel) formData.append("model", selectedModel);
    if (apiKey) formData.append("api_key", apiKey);
    if (serverUrl) formData.append("server_url", serverUrl);
    formData.append("temperature", String(getLLMConfig().temperature));
    formData.append("max_tokens", String(getAgentConfig().agentMaxTokens));
    formData.append("coverage_threshold", String(coverageThreshold / 100));
    if (activeProjectId) formData.append("project_id", String(activeProjectId));

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/agent/test-cases`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const err = await response.json();
          detail = err.detail ?? detail;
        } catch { /* non-JSON body */ }
        toast.error(`Agent failed to start: ${detail}`);
        setIsGeneratingAgent(false);
        setCurrentPhase("");
        return;
      }

      const { job_id } = await response.json();
      setCurrentPhase(`[Agent] Job spawned: ${job_id}`);

      const srcLabel = selectedReport
        ? `${selectedReport.filename} (${selectedReport.frameworkLabel})`
        : inputFile
        ? inputFile.name
        : "Free Text";

      const initialReport = await createTestCaseReport({
        sourceLabel: srcLabel,
        model: selectedModel,
        service: serverType,
        timestamp: new Date().toISOString(),
        totalTests: 0,
        byRisk: {},
        coverage: [],
        testCases: [],
        summary: null,
        content: "Agent generating test cases with reflexion loop...",
        jobId: job_id,
        status: "running",
        projectId: activeProjectId ?? undefined,
      });
      
      if (!initialReport) {
        toast.error("Failed to create test case report");
        setIsGeneratingAgent(false);
        return;
      }

      const pollInterval = setInterval(async () => {
        try {
          // Use the shared jobs endpoint — both agent and classic jobs live there
          const pollRes = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${job_id}`);
          if (!pollRes.ok) return;
          const jobData = await pollRes.json();

          if (jobData.partial_content) {
            setStreamingText(jobData.partial_content);
          }

          if (jobData.status === "completed" && jobData.result) {
            clearInterval(pollInterval);
            setIsGeneratingAgent(false);
            setTcAgentProgress(100);
            const retries: number = jobData.result.retries ?? 0;
            const covMeta = jobData.result.coverage ?? {};
            const covPct = covMeta.coverage_pct != null ? ` | ${covMeta.coverage_pct}% coverage` : "";
            setCurrentPhase(`[Agent] Completed!${covPct} (${retries} repair ${retries === 1 ? "retry" : "retries"})`);

            // Agent wraps the tc JSON inside an extra .result field
            const tcData = jobData.result.result ?? jobData.result;
            const cases = tcData.test_cases || [];

            const sum: TestCaseSummary | null = tcData.summary ?? (
              cases.length
                ? {
                    total_tests: cases.length,
                    by_risk: cases.reduce((acc: Record<string, number>, tc: any) => {
                      const r = tc.risk_level || "Unknown";
                      acc[r] = (acc[r] || 0) + 1;
                      return acc;
                    }, {}),
                    coverage: [],
                  }
                : null
            );

            setTestCases(cases);
            setSummary(sum);
            setRawOutput(jobData.result?.raw_output || "");

            let md = "# Security & Penetration Test Cases (Agent)\\n\\n";
            md += `**Generated on:** ${new Date().toISOString()}\\n`;
            md += `**Repair retries:** ${retries}\\n\\n`;
            if (sum) {
              md += "## Summary\\n";
              md += `- Total Test Cases: ${sum.total_tests}\\n`;
              if (sum.by_risk) {
                md += "- By Risk Level:\\n";
                Object.entries(sum.by_risk).forEach(([level, count]) => {
                  md += `  - ${level}: ${count}\\n`;
                });
              }
              md += "\\n";
            }
            if (cases.length > 0) {
              md += "## Test Cases\\n\\n";
              cases.forEach((tc: any) => {
                md += `### ${tc.id}: ${tc.title}\\n`;
                md += `- **Risk Level**: ${tc.risk_level}\\n`;
                if (tc.category) md += `- **Category**: ${tc.category}\\n`;
                if (tc.objective) md += `- **Objective**: ${tc.objective}\\n\\n`;
                md += "\\n---\\n\\n";
              });
            }

            await updateTestCaseReport(initialReport.id, {
              status: "completed",
              totalTests: sum?.total_tests ?? cases.length,
              byRisk: sum?.by_risk ?? {},
              coverage: sum?.coverage ?? [],
              testCases: cases,
              summary: sum,
              content: md,
            });

            const retryNote = retries > 0 ? ` (fixed in ${retries} ${retries === 1 ? "retry" : "retries"})` : "";
            if (cases.length === 0) {
              toast.warning("Agent returned 0 test cases.");
            } else {
              toast.success(`Agent generated ${cases.length} test cases${retryNote}`);
            }

          } else if (jobData.status === "failed") {
            clearInterval(pollInterval);
            setIsGeneratingAgent(false);
            setTcAgentProgress(0);
            setCurrentPhase("[Agent] Failed");
            await updateTestCaseReport(initialReport.id, { status: "failed", error: jobData.error });
            toast.error(`Agent job failed: ${jobData.error}`);
          } else {
            setTcAgentProgress(jobData.progress ?? 0);
            setCurrentPhase(jobData.message ? `[Agent] ${jobData.message} (${jobData.progress ?? 0}%)` : `[Agent] Running… (${jobData.progress ?? 0}%)`);
          }
        } catch (err) {
          console.error("Agent poll error", err);
        }
      }, 1500);

    } catch (error) {
      toast.error(`Network error: ${error}`);
      setIsGeneratingAgent(false);
      setCurrentPhase("");
    }
  };

  const handleDownloadJSON = () => {
    const data = { test_cases: testCases, summary };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `security-test-cases-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Downloaded JSON file!");
  };

  const handleDownloadRawJson = () => {
    if (!rawOutput) return;
    const blob = new Blob([rawOutput], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `raw_attempt_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast.info("Raw first-attempt JSON downloaded — edit and re-upload via TC History tab");
  };

  const handleSubmitFixedJson = async (fixedText: string) => {
    if (!fixedText.trim()) { toast.error("No JSON content to submit"); return; }
    setIsSubmittingFixed(true);
    setCurrentPhase("Validating fixed JSON...");
    setTestCases([]);
    setSummary(null);
    try {
      const resp = await fetch(`${API_BASE_URL}/api/v1/ai/agent/test-cases/from-fixed-json`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fixed_json: fixedText }),
      });
      const data = await resp.json();
      if (!resp.ok) { toast.error(data.detail || "Validation failed"); setCurrentPhase(""); return; }
      // The endpoint returns { result: <tc_json>, validation_errors: [...] }
      const inner = data.result;
      const cases: TestCase[] = (inner?.test_cases ?? []) as TestCase[];
      const sum: TestCaseSummary | null = inner?.summary ?? (
        cases.length ? {
          total_tests: cases.length,
          by_risk: cases.reduce((acc: Record<string, number>, tc) => {
            const r = tc.risk_level || "Unknown";
            acc[r] = (acc[r] || 0) + 1;
            return acc;
          }, {}),
          coverage: [],
        } : null
      );
      setTestCases(cases);
      setSummary(sum);
      setCurrentPhase("Fixed JSON loaded!");
      const warns = data.validation_errors?.length ?? 0;
      const saved = await createTestCaseReport({
        sourceLabel: "Fixed JSON (manual repair)",
        model: "manual",
        service: "human",
        timestamp: new Date().toISOString(),
        totalTests: cases.length,
        byRisk: sum?.by_risk ?? {},
        coverage: sum?.coverage ?? [],
        testCases: cases,
        summary: sum,
        content: fixedText,
        status: "completed",
        projectId: activeProjectId ?? undefined,
      });
      
      if (saved) {
        const updated = await getTestCaseReports(activeProjectId ?? undefined);
        setTcReports(updated);
      }
      if (warns > 0) {
        toast.warning(`Loaded ${cases.length} test cases with ${warns} validation warning(s)`);
      } else {
        toast.success(`Loaded ${cases.length} test cases from fixed JSON!`);
      }
    } catch (err) {
      toast.error(`Upload failed: ${err}`);
      setCurrentPhase("");
    } finally {
      setIsSubmittingFixed(false);
    }
  };

  const handleTcRawUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    e.target.value = "";  // allow re-selecting the same file
    await handleSubmitFixedJson(text);
  };

  const handleDownloadMarkdown = () => {
    let md = "# Security & Penetration Test Cases\n\n";
    md += `**Generated on:** ${new Date().toISOString()}\n\n`;

    if (summary) {
      md += "## Summary\n";
      md += `- Total Test Cases: ${summary.total_tests}\n`;
      if (summary.by_risk) {
        md += "- By Risk Level:\n";
        Object.entries(summary.by_risk).forEach(([level, count]) => {
          md += `  - ${level}: ${count}\n`;
        });
      }
      md += "\n";
    }

    md += "## Detailed Test Cases\n\n";
    testCases.forEach((tc) => {
      md += `### ${tc.id}: ${tc.title}\n`;
      md += `- **Risk Level**: ${tc.risk_level}\n`;
      if (tc.category) md += `- **Category**: ${tc.category}\n`;
      if (tc.threat_id && tc.threat_id !== "N/A") md += `- **Threat ID**: ${tc.threat_id}\n`;
      if (tc.objective) md += `- **Objective**: ${tc.objective}\n\n`;

      if (tc.preconditions?.length) {
        md += "**Preconditions**:\n";
        tc.preconditions.forEach((p) =>
          md += typeof p === "string"
            ? `- ${p}\n`
            : `- [${(p as any).type}] ${(p as any).url ?? ""} → ${(p as any).expected_status ?? ""}\n`
        );
        md += "\n";
      }

      if (tc.execution) {
        md += `**Execution Mode**: ${tc.execution.mode}\n`;
        if (tc.execution.tool) {
          md += `**Tool**: ${tc.execution.tool.name}`;
          if (tc.execution.tool.docker_image) md += ` (${tc.execution.tool.docker_image})`;
          md += "\n";
          if (tc.execution.tool.command?.length)
            md += `\`\`\`\n${tc.execution.tool.command.join(" ")}\n\`\`\`\n`;
        }
        if (tc.execution.instructions?.length) {
          md += "**Instructions**:\n";
          tc.execution.instructions.forEach((s, i) => (md += `${i + 1}. ${s}\n`));
        }
        if (tc.execution.checklist?.length) {
          md += "**Checklist**:\n";
          tc.execution.checklist.forEach((s) => (md += `- [ ] ${s}\n`));
        }
        md += "\n";
      }

      if (tc.assertions?.length) {
        md += "**Assertions**:\n";
        tc.assertions.forEach((a) => {
          let line = `- [${a.type}]`;
          if (a.operator) line += ` ${a.operator}`;
          if (a.expected !== undefined) line += ` ${JSON.stringify(a.expected)}`;
          if (a.value !== undefined) line += ` contains "${a.value}"`;
          md += line + "\n";
        });
        md += "\n";
      }

      // v1 legacy fallback
      if (!tc.execution && tc.steps?.length) {
        md += "**Test Steps**:\n";
        tc.steps.forEach((step) => (md += `${step}\n`));
        md += `\n**Expected Result**: ${tc.expected_result ?? ""}\n`;
        if (tc.tools?.length) md += `\n**Tools**: ${tc.tools.join(", ")}\n`;
      }

      if (tc.references?.length) {
        md += `\n**References**: ${tc.references.join(", ")}\n`;
      }
      md += "\n---\n\n";
    });

    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `security-test-cases-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Downloaded Markdown file!");
  };

  const getRiskBadgeVariant = (risk: string) => {
    switch (risk.toLowerCase()) {
      case "critical":
        return "destructive";
      case "high":
        return "destructive";
      case "medium":
        return "secondary";
      case "low":
        return "outline";
      default:
        return "secondary";
    }
  };

  const pasteFromClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText();
      setThreatModel(text);
      toast.success("Pasted from clipboard");
    } catch {
      toast.error("Failed to read from clipboard");
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
            <TestTube className="h-10 w-10 text-primary" />
            Security Test Cases
          </h1>
          <p className="text-muted-foreground text-lg">
            Generate penetration testing & security test cases from threat models using AI
          </p>
        </div>

        {/* Info Banner */}
        <Alert>
          <Info className="h-4 w-4" />
          <AlertDescription>
            <strong>Input modes:</strong> Choose a saved threat model from <strong>Reports</strong>, pick a <strong>local file</strong> (MD/TXT/YAML), or paste directly as <strong>free text</strong>. The AI will generate comprehensive security test cases with steps, tools, and references.
          </AlertDescription>
        </Alert>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Configuration & Input Panel */}
          <Card className="lg:col-span-1">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-5 w-5" />
                Configuration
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
                    {isLoadingModels ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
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
                  <p className="text-xs text-muted-foreground">Click refresh to load models</p>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Input + Results Panel */}
          <Card className="lg:col-span-2">
            <CardContent className="space-y-5 pt-6">

              {/* Threat Model Input — 3 modes */}
              <div className="space-y-2">
                <Label>📝 Threat Model Input</Label>

                <Tabs value={inputTab} onValueChange={(v) => { setInputTab(v); clearInput(); }} className="w-full">
                  <TabsList className="grid w-full grid-cols-4">
                    <TabsTrigger value="reports" className="text-xs">
                      <History className="h-3.5 w-3.5 mr-1" />
                      Reports
                    </TabsTrigger>
                    <TabsTrigger value="file" className="text-xs">
                      <FileUp className="h-3.5 w-3.5 mr-1" />
                      File
                    </TabsTrigger>
                    <TabsTrigger value="text" className="text-xs">
                      <FileText className="h-3.5 w-3.5 mr-1" />
                      Free Text
                    </TabsTrigger>
                    <TabsTrigger value="tc-history" className="text-xs">
                      <CheckCircle className="h-3.5 w-3.5 mr-1" />
                      TC History
                    </TabsTrigger>
                  </TabsList>

                  {/* Tab 1 — from saved Reports */}
                  <TabsContent value="reports" className="mt-2 space-y-2">
                    {savedReports.length === 0 ? (
                      <Alert>
                        <AlertCircle className="h-4 w-4" />
                        <AlertDescription className="text-xs">
                          No saved reports yet. Run a threat model analysis first — completed analyses are automatically saved to Reports.
                        </AlertDescription>
                      </Alert>
                    ) : (
                      <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1">
                        {savedReports.map((report) => (
                          <button
                            key={report.id}
                            type="button"
                            onClick={() => handleSelectReport(report)}
                            className={`w-full text-left rounded-lg border p-3 text-sm transition-colors hover:bg-muted/60 ${
                              selectedReport?.id === report.id
                                ? "border-primary bg-primary/10"
                                : "border-border bg-card"
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <p className="font-medium truncate flex-1">{report.filename}</p>
                              <span className="font-mono text-[10px] text-muted-foreground shrink-0">
                                #{String(report.id).replace(/-/g, "").slice(0, 6).toUpperCase()}
                              </span>
                              {selectedReport?.id === report.id && (
                                <CheckCircle className="h-4 w-4 text-primary shrink-0" />
                              )}
                            </div>
                            <div className="flex flex-wrap gap-1 mt-1">
                              <Badge variant="outline" className="text-[10px] px-1.5 py-0">{report.frameworkLabel}</Badge>
                              <Badge variant="secondary" className="text-[10px] px-1.5 py-0">{report.analysisMode}</Badge>
                              <span className="text-[10px] text-muted-foreground ml-auto">
                                {new Date(report.timestamp).toLocaleDateString()}
                              </span>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </TabsContent>

                  {/* Tab 2 — local file upload */}
                  <TabsContent value="file" className="mt-2 space-y-2">
                    <div
                      className="flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed border-border p-6 cursor-pointer hover:border-primary/50 hover:bg-muted/30 transition-colors"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <FileUp className="h-8 w-8 text-muted-foreground" />
                      <div className="text-center">
                        <p className="text-sm font-medium">Click to pick a file</p>
                        <p className="text-xs text-muted-foreground">MD, TXT, YAML, or any text file</p>
                      </div>
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept=".md,.txt,.yaml,.yml,.json"
                        className="hidden"
                        onChange={handleFileLoad}
                      />
                    </div>
                    {inputFile && (
                      <div className="flex items-center justify-between rounded-lg border border-primary/40 bg-primary/10 px-3 py-2 text-sm">
                        <div className="flex items-center gap-2 min-w-0">
                          <FileText className="h-4 w-4 text-primary shrink-0" />
                          <span className="truncate font-medium">{inputFile.name}</span>
                          <span className="text-xs text-muted-foreground shrink-0">
                            {(inputFile.size / 1024).toFixed(1)} KB
                          </span>
                        </div>
                        <Button variant="ghost" size="icon" className="h-6 w-6 shrink-0" onClick={clearInput}>
                          <X className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    )}
                  </TabsContent>

                  {/* Tab 3 — free text */}
                  <TabsContent value="text" className="mt-2 space-y-1">
                    <div className="flex justify-end">
                      <Button variant="ghost" size="sm" onClick={pasteFromClipboard}>
                        <Clipboard className="h-4 w-4 mr-1" />
                        Paste
                      </Button>
                    </div>
                    <Textarea
                      placeholder="Paste your threat model markdown here..."
                      value={threatModel}
                      onChange={(e) => setThreatModel(e.target.value)}
                      className="min-h-[240px] font-mono text-sm"
                    />
                    <p className="text-xs text-muted-foreground text-right">
                      {threatModel.length} characters
                    </p>
                  </TabsContent>

                  {/* Tab 4 — TC generation history + re-upload fixed JSON */}
                  <TabsContent value="tc-history" className="mt-2 space-y-2">
                    <input
                      ref={tcRawUploadRef}
                      type="file"
                      accept=".json"
                      className="hidden"
                      onChange={handleTcRawUpload}
                    />
                    {tcReports.length === 0 ? (
                      <Alert>
                        <AlertCircle className="h-4 w-4" />
                        <AlertDescription className="text-xs">
                          No saved TC reports yet. Use <strong>Generate with Agent</strong> to
                          create a report — agent results are saved here with a Raw JSON
                          download for manual repair and re-upload.
                        </AlertDescription>
                      </Alert>
                    ) : (
                      <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1">
                        {tcReports.map((report) => (
                          <div
                            key={report.id}
                            className="rounded-lg border bg-card p-3 text-sm space-y-2 hover:bg-muted/40 transition-colors"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div className="min-w-0 flex-1">
                                <p className="font-medium truncate">{report.sourceLabel}</p>
                                <p className="text-xs text-muted-foreground">
                                  {new Date(report.timestamp).toLocaleDateString()} &nbsp;&middot;&nbsp;
                                  {report.totalTests} test{report.totalTests !== 1 ? "s" : ""} &nbsp;&middot;&nbsp;
                                  {report.service}
                                </p>
                              </div>
                              <Badge
                                variant={
                                  report.status === "completed"
                                    ? "default"
                                    : report.status === "failed"
                                    ? "destructive"
                                    : "secondary"
                                }
                                className="shrink-0 text-[10px]"
                              >
                                {report.status ?? "unknown"}
                              </Badge>
                            </div>
                            {report.rawOutput ? (
                              <div className="flex flex-wrap gap-1.5">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="text-xs h-7 px-2"
                                  onClick={() => {
                                    const blob = new Blob([report.rawOutput!], { type: "application/json" });
                                    const url = URL.createObjectURL(blob);
                                    const a = document.createElement("a");
                                    a.href = url;
                                    a.download = `raw_attempt_${report.id.slice(0, 8)}.json`;
                                    a.click();
                                    URL.revokeObjectURL(url);
                                    toast.info("Raw JSON downloaded — edit and re-upload to fix schema errors");
                                  }}
                                >
                                  <Download className="h-3 w-3 mr-1" /> Raw JSON
                                </Button>
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  className="text-xs h-7 px-2"
                                  disabled={isSubmittingFixed}
                                  onClick={() => tcRawUploadRef.current?.click()}
                                  title="Upload your manually-fixed version of the raw JSON"
                                >
                                  <Upload className="h-3 w-3 mr-1" />
                                  {isSubmittingFixed ? "Uploading..." : "Re-upload Fixed"}
                                </Button>
                              </div>
                            ) : report.status === "completed" && (
                              <p className="text-[10px] text-muted-foreground italic">
                                Generated with classic method — no raw output saved.
                                Run <strong>Generate with Agent</strong> to get a repaireable copy.
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </TabsContent>
                </Tabs>

                {/* Loaded content indicator (for reports / file tabs) */}
                {threatModel && inputTab !== "text" && (
                  <div className="flex items-center justify-between rounded-lg border border-green-500/30 bg-green-500/10 px-3 py-2 text-xs">
                    <span className="text-green-600 dark:text-green-400 font-medium">
                      ✓ {threatModel.length.toLocaleString()} characters loaded
                    </span>
                    <Button variant="ghost" size="sm" className="h-5 text-xs px-2" onClick={clearInput}>
                      Clear
                    </Button>
                  </div>
                )}
              </div>

              {(isGenerating || isGeneratingAgent) && (
                <div className="space-y-1">
                  <Progress
                    value={isGeneratingAgent ? tcAgentProgress : tcProgress}
                    className="h-2"
                  />
                  <p className="text-xs text-muted-foreground flex items-center gap-1">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    {currentPhase}
                  </p>
                </div>
              )}
              {!isGenerating && !isGeneratingAgent && currentPhase && (
                <div className="text-sm font-medium text-muted-foreground bg-muted p-2 rounded text-center">
                  {currentPhase}
                </div>
              )}

              {isGenerating && streamingText && (
                <Card className="border-dashed border-primary bg-primary/5">
                  <CardContent className="pt-6">
                    <pre className="text-xs font-mono bg-muted/50 p-4 rounded-md overflow-hidden text-muted-foreground whitespace-pre-wrap max-h-96 overflow-y-auto">
                      {streamingText}
                      <span className="animate-pulse">_</span>
                    </pre>
                  </CardContent>
                </Card>
              )}

              {/* Coverage Threshold */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <label className="font-medium text-muted-foreground">
                    Coverage threshold
                    <span className="ml-1 text-[10px] text-muted-foreground/60">(agent gap-fill loop)</span>
                  </label>
                  <span className="font-mono font-semibold tabular-nums">{coverageThreshold}%</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={100}
                  step={5}
                  value={coverageThreshold}
                  onChange={(e) => setCoverageThreshold(Number(e.target.value))}
                  className="w-full h-1.5 accent-primary cursor-pointer"
                />
                <p className="text-[10px] text-muted-foreground">
                  Minimum % of identified threats that must have test cases before generation is considered complete.
                </p>
              </div>

              {/* Generate Buttons */}
              <div className="flex gap-3">
                <Button
                  onClick={handleGenerate}
                  disabled={!activeProjectId || !threatModel.trim() || !selectedModel || isGenerating || isGeneratingAgent}
                  className="flex-1"
                  size="lg"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Generating...
                    </>
                  ) : (
                    <>
                      <TestTube className="mr-2 h-4 w-4" />
                      Generate Test Cases
                    </>
                  )}
                </Button>

                <Button
                  onClick={handleGenerateWithAgent}
                  disabled={!activeProjectId || !threatModel.trim() || !selectedModel || isGenerating || isGeneratingAgent}
                  className="flex-1"
                  size="lg"
                  variant="secondary"
                  title="Reflexion agent: generate → validate test case format → auto-repair failures → retry (3 total attempts, up to 2 auto-repairs)"
                >
                  {isGeneratingAgent ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Agent Running...
                    </>
                  ) : (
                    <>
                      <Sparkles className="mr-2 h-4 w-4" />
                      Generate with Agent
                    </>
                  )}
                </Button>
              </div>

              {/* ── Output ─────────────────────────────────────────────────── */}
              <div className="border-t border-border pt-4">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="font-semibold flex items-center gap-2">
                      <CheckCircle className="h-5 w-5 text-primary" />
                      Generated Test Cases
                    </h3>
                    <p className="text-sm text-muted-foreground mt-0.5">
                      {testCases.length > 0
                        ? `${testCases.length} test cases generated`
                        : "Test cases will appear here after generation"}
                    </p>
                  </div>
                  {testCases.length > 0 && (
                    <div className="flex gap-2 flex-wrap">
                      {rawOutput && (
                        <Button variant="outline" size="sm" onClick={handleDownloadRawJson}
                          title="Download the raw first-attempt LLM output for manual repair">
                          <Download className="h-4 w-4 mr-1" />
                          Raw JSON
                        </Button>
                      )}
                      <Button variant="outline" size="sm" onClick={handleDownloadJSON}>
                        <Download className="h-4 w-4 mr-1" />
                        JSON
                      </Button>
                      <Button variant="outline" size="sm" onClick={handleDownloadMarkdown}>
                        <Download className="h-4 w-4 mr-1" />
                        Markdown
                      </Button>
                    </div>
                  )}
                </div>
              </div>

              {/* Summary */}
              {summary && (
                <div className="mb-6 p-4 bg-muted rounded-lg">
                  <h3 className="font-semibold mb-2">📊 Summary</h3>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div>
                      <p className="text-2xl font-bold">{summary.total_tests}</p>
                      <p className="text-sm text-muted-foreground">Total Tests</p>
                    </div>
                    {summary.by_risk && Object.entries(summary.by_risk).map(([level, count]) => (
                      <div key={level}>
                        <p className="text-2xl font-bold">{count}</p>
                        <p className="text-sm text-muted-foreground">{level}</p>
                      </div>
                    ))}
                  </div>
                  {summary.coverage && summary.coverage.length > 0 && (
                    <div className="mt-4">
                      <p className="text-sm font-medium mb-2">Coverage Areas:</p>
                      <div className="flex flex-wrap gap-2">
                        {summary.coverage.map((area) => (
                          <Badge key={area} variant="secondary">{area}</Badge>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Test Cases List */}
              {testCases.length > 0 ? (
                <Accordion type="multiple" className="space-y-2">
                  {testCases.map((tc, index) => (
                    <AccordionItem key={tc.id || index} value={tc.id || `tc-${index}`} className="border rounded-lg px-4">
                      <AccordionTrigger className="hover:no-underline">
                        <div className="flex items-center gap-3 text-left">
                          <Badge variant={getRiskBadgeVariant(tc.risk_level)}>
                            {tc.risk_level}
                          </Badge>
                          <span className="font-medium">{tc.id}: {tc.title}</span>
                          <Badge variant="outline" className="ml-auto mr-4">{tc.category}</Badge>
                        </div>
                      </AccordionTrigger>
                      <AccordionContent className="pt-4 pb-6">
                        <div className="space-y-4">
                          {tc.threat_id && tc.threat_id !== "N/A" && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Threat ID</p>
                              <p>{tc.threat_id}</p>
                            </div>
                          )}

                          <div>
                            <p className="text-sm font-medium text-muted-foreground">Objective</p>
                            <p>{tc.objective}</p>
                          </div>

                          {/* Execution block */}
                          {tc.execution && (
                            <div className="space-y-2">
                              <p className="text-sm font-medium text-muted-foreground">
                                Execution
                                <Badge variant={tc.execution.mode === "automated" ? "default" : "secondary"} className="ml-2 text-xs">
                                  {tc.execution.mode}
                                </Badge>
                              </p>
                              {tc.execution.mode === "automated" && tc.execution.tool && (
                                <div className="rounded-md border bg-muted/40 p-3 space-y-1.5">
                                  <div className="flex items-center gap-2">
                                    <Badge variant="outline" className="text-xs font-mono">{tc.execution.tool.name}</Badge>
                                    {tc.execution.tool.docker_image && (
                                      <span className="text-xs text-muted-foreground font-mono">{tc.execution.tool.docker_image}</span>
                                    )}
                                  </div>
                                  {tc.execution.tool.command && tc.execution.tool.command.length > 0 && (
                                    <pre className="text-xs bg-background rounded p-2 overflow-x-auto font-mono border">{tc.execution.tool.command.join(" ")}</pre>
                                  )}
                                </div>
                              )}
                              {tc.execution.mode === "manual" && tc.execution.instructions && (
                                <ol className="list-decimal list-inside space-y-1">
                                  {tc.execution.instructions.map((s, i) => (
                                    <li key={i} className="text-sm">{s}</li>
                                  ))}
                                </ol>
                              )}
                              {tc.execution.mode === "manual" && tc.execution.checklist && tc.execution.checklist.length > 0 && (
                                <div>
                                  <p className="text-xs font-medium text-muted-foreground mb-1">Checklist</p>
                                  <ul className="space-y-1">
                                    {tc.execution.checklist.map((item, i) => (
                                      <li key={i} className="text-sm flex items-start gap-2">
                                        <span className="mt-0.5 text-muted-foreground">☐</span>{item}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Preconditions */}
                          {tc.preconditions && tc.preconditions.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Preconditions</p>
                              <ul className="list-disc list-inside space-y-0.5">
                                {tc.preconditions.map((p, i) => (
                                  <li key={i} className="text-sm">
                                    {typeof p === "string" ? p : `[${p.type}] ${p.url ?? ""} → ${p.expected_status ?? ""}`}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Assertions */}
                          {tc.assertions && tc.assertions.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Assertions</p>
                              <div className="space-y-1">
                                {tc.assertions.map((a, i) => (
                                  <div key={i} className="flex flex-wrap items-center gap-1.5 text-xs font-mono bg-muted/40 rounded px-2 py-1">
                                    <Badge variant="outline" className="text-[10px]">{a.type}</Badge>
                                    {a.operator && <span className="text-muted-foreground">{a.operator}</span>}
                                    {a.expected !== undefined && <span className="font-semibold">{JSON.stringify(a.expected)}</span>}
                                    {a.value !== undefined && <span>contains: <span className="font-semibold">{a.value}</span></span>}
                                    {a.path !== undefined && <span>path: <span className="font-semibold">{a.path}</span></span>}
                                    {a.fail_if_found !== undefined && <span className="text-muted-foreground">fail_if_found={String(a.fail_if_found)}</span>}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Legacy v1: steps */}
                          {!tc.execution && tc.steps && tc.steps.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Test Steps</p>
                              <ol className="list-decimal list-inside space-y-1">
                                {tc.steps.map((step, i) => (
                                  <li key={i} className="text-sm">{step.replace(/^\d+\.\s*/, "")}</li>
                                ))}
                              </ol>
                            </div>
                          )}

                          {/* Legacy v1: expected_result */}
                          {!tc.execution && tc.expected_result && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Expected Result</p>
                              <p className="text-sm">{tc.expected_result}</p>
                            </div>
                          )}

                          {/* Legacy v1: tools */}
                          {!tc.execution && tc.tools && tc.tools.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Tools</p>
                              <div className="flex flex-wrap gap-2 mt-1">
                                {tc.tools.map((tool) => (
                                  <Badge key={tool} variant="outline">{tool}</Badge>
                                ))}
                              </div>
                            </div>
                          )}

                          {tc.references && tc.references.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">References</p>
                              <div className="flex flex-wrap gap-2 mt-1">
                                {tc.references.map((ref) => (
                                  <Badge key={ref} variant="secondary">{ref}</Badge>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      </AccordionContent>
                    </AccordionItem>
                  ))}
                </Accordion>
              ) : (
                <div className="text-center py-12 text-muted-foreground">
                  <TestTube className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <p>No test cases generated yet</p>
                  <p className="text-sm">Paste a threat model and click "Generate Test Cases"</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
};

export default TestCases;
