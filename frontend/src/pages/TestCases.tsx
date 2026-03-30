import { useState, useEffect, useRef } from "react";
import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { TestTube, Loader2, Download, AlertCircle, CheckCircle, Info, RefreshCw, Brain, Clipboard, FileUp, History, FileText, X, Play, CheckSquare, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { getThreatReports, saveTestCaseReport, type ThreatReport } from "@/lib/threat-reports";
import { API_BASE_URL, testsAPI } from "@/lib/api";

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

interface TestExecutionResult {
  status: "PENDING" | "PROGRESS" | "SUCCESS" | "FAILURE";
  result?: {
    passed: boolean;
    output: string;
    execution_time_ms: number;
  };
  error?: string;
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
  const [threatModel, setThreatModel] = useState("");
  const [inputTab, setInputTab] = useState("reports");
  const [savedReports, setSavedReports] = useState<ThreatReport[]>([]);
  const [selectedReport, setSelectedReport] = useState<ThreatReport | null>(null);
  const [inputFile, setInputFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [serverType, setServerType] = useState<ServerType>("ollama");
  const [serverUrl, setServerUrl] = useState("http://localhost:11434");
  const [apiKey, setApiKey] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [models, setModels] = useState<Model[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [summary, setSummary] = useState<TestCaseSummary | null>(null);

  // Test Execution State
  const [executingTestId, setExecutingTestId] = useState<string | null>(null);
  const [currentTestCase, setCurrentTestCase] = useState<TestCase | null>(null);
  const [showVariablesModal, setShowVariablesModal] = useState(false);
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [requiredVariables, setRequiredVariables] = useState<string[]>([]);
  const [executionTaskId, setExecutionTaskId] = useState<string | null>(null);
  const [executionResult, setExecutionResult] = useState<TestExecutionResult | null>(null);
  const [isExecuting, setIsExecuting] = useState(false);
  const executionPollRef = useRef<NodeJS.Timeout | null>(null);
  const [executionResults, setExecutionResults] = useState<Record<string, TestExecutionResult>>({})

  // Hugging Face models (available locally)
  const huggingfaceModels: Model[] = [
    { id: "meta-llama/Llama-3.2-1B-Instruct", name: "Llama 3.2 1B Instruct", size: "~2.5GB" },
    { id: "meta-llama/Llama-3.2-3B-Instruct", name: "Llama 3.2 3B Instruct", size: "~6GB" },
    { id: "TinyLlama/TinyLlama-1.1B-Chat-v1.0", name: "TinyLlama 1.1B Chat", size: "~2GB" },
    { id: "microsoft/phi-2", name: "Microsoft Phi-2", size: "~5GB" },
    { id: "google/gemma-2b-it", name: "Google Gemma 2B Instruct", size: "~5GB" },
  ];

  // Update server URL when server type changes
  useEffect(() => {
    if (serverType === "ollama") {
      setServerUrl("http://localhost:11434");
    } else if (serverType === "lmstudio") {
      setServerUrl("http://localhost:1234");
    } else if (serverType === "azure") {
      setServerUrl(""); // User provides Azure endpoint
    } else {
      setServerUrl("");
    }
    setSelectedModel("");
    setModels([]);
  }, [serverType]);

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
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/models/${serverType}`);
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

  // Load saved threat model reports on mount
  useEffect(() => {
    setSavedReports(getThreatReports());
  }, []);

  // Load imported test cases from API on mount
  useEffect(() => {
    const loadImportedTestCases = async () => {
      try {
        const data = await testsAPI.getTestCases();
        if (Array.isArray(data)) {
          // Convert API response to TestCase format
          const cases = data.map((tc: any) => ({
            id: tc.id,
            title: tc.title,
            category: tc.category,
            risk_level: tc.risk_level,
            description: tc.description,
            execution: tc.execution || { mode: "automated" },  // Default to automated mode
            objective: tc.description || `Test ${tc.id}`,
          }));
          setTestCases(cases);
          
          // Create a summary
          if (cases.length > 0) {
            const by_risk = cases.reduce((acc: Record<string, number>, tc: TestCase) => {
              const r = tc.risk_level || "medium";
              acc[r] = (acc[r] || 0) + 1;
              return acc;
            }, {});
            setSummary({
              total_tests: cases.length,
              by_risk,
              coverage: [],
            });
          }
        }
      } catch (error) {
        console.log("No imported test cases found or API error:", error);
      }
    };

    loadImportedTestCases();
  }, []);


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
    if (!threatModel.trim()) {
      toast.error("Please provide a threat model to generate test cases from");
      return;
    }

    if (!selectedModel) {
      toast.error("Please select an AI model");
      return;
    }

    setIsGenerating(true);
    setTestCases([]);
    setSummary(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/generate-test-cases`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          threat_model: threatModel,
          service_type: serverType,
          model: selectedModel,
          api_key: apiKey || undefined,
          server_url: serverUrl || undefined,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        const cases = data.test_cases || [];
        // Use server-provided summary, or derive one from the test cases so the
        // stats panel never disappears just because the model omitted the field.
        const sum: TestCaseSummary | null = data.summary ?? (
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

        // Build markdown content (same as handleDownloadMarkdown)
        let md = "# Security & Penetration Test Cases\n\n";
        md += `**Generated on:** ${new Date().toISOString()}\n\n`;
        if (sum) {
          md += "## Summary\n";
          md += `- Total Test Cases: ${sum.total_tests}\n`;
          if (sum.by_risk) {
            md += "- By Risk Level:\n";
            Object.entries(sum.by_risk).forEach(([level, count]) => {
              md += `  - ${level}: ${count}\n`;
            });
          }
          if (sum.coverage?.length) {
            md += `- Coverage: ${sum.coverage.join(", ")}\n`;
          }
          md += "\n";
        }
        if (cases.length === 0) {
          toast.warning("The model returned 0 test cases. The output may have been malformed JSON — check backend logs for details.");
          setIsGenerating(false);
          return;
        }

        md += "## Test Cases\n\n";
        cases.forEach((tc: any) => {
          md += `### ${tc.id}: ${tc.title}\n`;
          md += `- **Risk Level**: ${tc.risk_level}\n`;
          if (tc.category) md += `- **Category**: ${tc.category}\n`;
          if (tc.threat_id && tc.threat_id !== "N/A") md += `- **Threat ID**: ${tc.threat_id}\n`;
          if (tc.objective) md += `- **Objective**: ${tc.objective}\n\n`;

          // preconditions (v2 structured objects or legacy plain strings)
          if (tc.preconditions?.length) {
            md += "**Preconditions**:\n";
            tc.preconditions.forEach((p: any) => {
              md += typeof p === "string"
                ? `- ${p}\n`
                : `- [${p.type}] ${p.url ?? ""} → ${p.expected_status ?? ""}\n`;
            });
            md += "\n";
          }

          // v2 execution block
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
              tc.execution.instructions.forEach((s: string, i: number) => (md += `${i + 1}. ${s}\n`));
            }
            if (tc.execution.checklist?.length) {
              md += "**Checklist**:\n";
              tc.execution.checklist.forEach((s: string) => (md += `- [ ] ${s}\n`));
            }
            md += "\n";
          }

          // v2 assertions
          if (tc.assertions?.length) {
            md += "**Assertions**:\n";
            tc.assertions.forEach((a: any) => {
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
            tc.steps.forEach((step: string) => (md += `${step}\n`));
            md += `\n**Expected Result**: ${tc.expected_result ?? ""}\n`;
            if (tc.tools?.length) md += `\n**Tools**: ${tc.tools.join(", ")}\n`;
          }

          if (tc.references?.length) md += `\n**References**: ${tc.references.join(", ")}\n`;
          md += "\n---\n\n";
        });

        // Derive a human-readable source label
        const srcLabel = selectedReport
          ? `${selectedReport.filename} (${selectedReport.frameworkLabel})`
          : inputFile
          ? inputFile.name
          : "Free Text";

        saveTestCaseReport({
          sourceLabel: srcLabel,
          model: selectedModel,
          service: serverType,
          timestamp: new Date().toISOString(),
          totalTests: sum?.total_tests ?? cases.length,
          byRisk: sum?.by_risk ?? {},
          coverage: sum?.coverage ?? [],
          testCases: cases,
          summary: sum,
          meta: data.meta,
          content: md,
        });

        toast.success(`Generated ${cases.length} test cases and saved to Reports!`);
      } else {
        let detail = `HTTP ${response.status}`;
        try {
          const err = await response.json();
          detail = err.detail ?? detail;
        } catch { /* non-JSON body */ }
        toast.error(`Generation failed: ${detail}`);
      }
    } catch (error) {
      toast.error(`Network error: ${error}`);
    } finally {
      setIsGenerating(false);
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

  // Extract variables from test command/steps (looking for {{VAR}} or ${VAR} patterns)
  const extractVariablesFromTestSteps = (testCase: TestCase): string[] => {
    const variables = new Set<string>();
    
    // Extract from command if this is an automated test
    if (testCase.execution?.mode === "automated" && testCase.execution.tool?.command) {
      testCase.execution.tool.command.forEach(cmd => {
        // Match both {{VAR}} and ${VAR} patterns
        const matches = cmd.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
        if (matches) {
          matches.forEach(match => {
            let varName: string;
            if (match.startsWith("{{")) {
              varName = match.slice(2, -2); // Remove {{ and }}
            } else {
              varName = match.slice(2, -1); // Remove ${ and }
            }
            variables.add(varName);
          });
        }
      });
    }

    // Extract from preconditions
    if (testCase.preconditions) {
      testCase.preconditions.forEach(p => {
        if (typeof p === "string") {
          const matches = p.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
          if (matches) {
            matches.forEach(match => {
              let varName: string;
              if (match.startsWith("{{")) {
                varName = match.slice(2, -2);
              } else {
                varName = match.slice(2, -1);
              }
              variables.add(varName);
            });
          }
        }
      });
    }

    // Extract from assertions
    if (testCase.assertions) {
      testCase.assertions.forEach(a => {
        if (typeof a.expected === "string") {
          const matches = a.expected.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
          if (matches) {
            matches.forEach(match => {
              let varName: string;
              if (match.startsWith("{{")) {
                varName = match.slice(2, -2);
              } else {
                varName = match.slice(2, -1);
              }
              variables.add(varName);
            });
          }
        }
      });
    }

    return Array.from(variables).sort();
  };

  // Open execution modal and extract required variables
  const handleOpenExecuteModal = (testCase: TestCase) => {
    const vars = extractVariablesFromTestSteps(testCase);
    setExecutingTestId(testCase.id);
    setCurrentTestCase(testCase);
    setRequiredVariables(vars);
    setVariables(vars.reduce((acc, v) => ({ ...acc, [v]: "" }), {}));
    setExecutionResult(null);
    setShowVariablesModal(true);
  };

  // Poll for task status
  const pollTaskStatus = async (taskId: string) => {
    try {
      const response = await testsAPI.getTaskStatus(taskId);
      setExecutionResult(response);

      // Continue polling if not done
      if (response.status === "PENDING" || response.status === "PROGRESS") {
        executionPollRef.current = setTimeout(() => pollTaskStatus(taskId), 2000);
      } else {
        // Task completed
        if (response.status === "SUCCESS" && response.result?.passed) {
          toast.success("✅ Test passed!");
        } else if (response.status === "SUCCESS") {
          toast.error("❌ Test failed!");
        } else {
          toast.error(`Test execution error: ${response.error || "Unknown error"}`);
        }
        setIsExecuting(false);
      }
    } catch (error) {
      console.error("Error polling task status:", error);
      toast.error("Failed to get task status");
      setIsExecuting(false);
    }
  };

  // Execute the test case
  const handleExecuteTest = async () => {
    if (!executingTestId || !currentTestCase) return;

    // Validate that all variables are filled
    const missingVars = requiredVariables.filter(v => !variables[v]?.trim());
    if (missingVars.length > 0) {
      toast.error(`Please fill in all required variables: ${missingVars.join(", ")}`);
      return;
    }

    setIsExecuting(true);
    try {
      const response = await testsAPI.executeTestCase(executingTestId, variables, currentTestCase);
      const taskId = response.task_id;
      setExecutionTaskId(taskId);
      
      // Start polling for task status
      pollTaskStatus(taskId);
    } catch (error) {
      console.error("Error executing test:", error);
      toast.error(`Failed to execute test: ${error}`);
      setIsExecuting(false);
    }
  };

  // Close execution modal and cleanup
  const handleCloseExecutionModal = () => {
    if (executionPollRef.current) {
      clearTimeout(executionPollRef.current);
    }
    setShowVariablesModal(false);
    setExecutingTestId(null);
    setCurrentTestCase(null);
    setExecutionResult(null);
    setExecutionTaskId(null);
    setVariables({});
    setRequiredVariables([]);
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
              <CardDescription>Configure AI service and input threat model</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Server Type Selection */}
              <div className="space-y-2">
                <Label>🖥️ AI Server Type</Label>
                <Select value={serverType} onValueChange={(value: any) => setServerType(value)}>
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

              {/* Threat Model Input — 3 modes */}
              <div className="space-y-2">
                <Label>📝 Threat Model Input</Label>

                <Tabs value={inputTab} onValueChange={(v) => { setInputTab(v); clearInput(); }} className="w-full">
                  <TabsList className="grid w-full grid-cols-3">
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
                                #{report.id.replace(/-/g, "").slice(0, 6).toUpperCase()}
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

              {/* Generate Button */}
              <Button
                onClick={handleGenerate}
                disabled={!threatModel.trim() || !selectedModel || isGenerating}
                className="w-full"
                size="lg"
              >
                {isGenerating ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Generating Test Cases...
                  </>
                ) : (
                  <>
                    <TestTube className="mr-2 h-4 w-4" />
                    Generate Test Cases
                  </>
                )}
              </Button>
            </CardContent>
          </Card>

          {/* Results Panel */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <CheckCircle className="h-5 w-5" />
                    Generated Test Cases
                  </CardTitle>
                  <CardDescription>
                    {testCases.length > 0 
                      ? `${testCases.length} test cases generated`
                      : "Test cases will appear here after generation"}
                  </CardDescription>
                </div>
                {testCases.length > 0 && (
                  <div className="flex gap-2">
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
            </CardHeader>
            <CardContent>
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
                        <div className="flex items-center gap-3 text-left w-full">
                          <Badge variant={getRiskBadgeVariant(tc.risk_level)}>
                            {tc.risk_level}
                          </Badge>
                          <span className="font-medium">{tc.id}: {tc.title}</span>
                          <Badge variant="outline">{tc.category}</Badge>
                          {tc.execution?.mode === "automated" && (
                            <Button
                              size="sm"
                              variant="default"
                              className="ml-auto"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleOpenExecuteModal(tc);
                              }}
                              disabled={isExecuting && executingTestId === tc.id}
                            >
                              <Play className="h-3.5 w-3.5 mr-1.5" />
                              {isExecuting && executingTestId === tc.id ? "Executing..." : "Execute"}
                            </Button>
                          )}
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

        {/* Test Execution Modal */}
        <Dialog open={showVariablesModal} onOpenChange={handleCloseExecutionModal}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>Execute Test Case</DialogTitle>
              <DialogDescription>
                {executionResult ? "Test execution result" : "Enter required variables for test execution"}
              </DialogDescription>
            </DialogHeader>

            {!executionResult ? (
              <div className="space-y-4">
                {requiredVariables.length === 0 ? (
                  <div className="flex items-center justify-center py-6">
                    <p className="text-center text-muted-foreground text-sm">
                      No variables required. Click Execute to run the test.
                    </p>
                  </div>
                ) : (
                  <>
                    <p className="text-sm text-muted-foreground">
                      This test case requires the following variables to be executed:
                    </p>
                    <div className="space-y-3">
                      {requiredVariables.map((varName) => (
                        <div key={varName} className="space-y-1.5">
                          <Label htmlFor={varName} className="text-sm font-medium">
                            {varName}
                            <span className="text-destructive ml-1">*</span>
                          </Label>
                          <Input
                            id={varName}
                            placeholder={`Enter value for ${varName}`}
                            value={variables[varName] || ""}
                            onChange={(e) =>
                              setVariables({ ...variables, [varName]: e.target.value })
                            }
                            disabled={isExecuting}
                          />
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                {executionResult.status === "PENDING" || executionResult.status === "PROGRESS" ? (
                  <div className="flex flex-col items-center justify-center py-6 gap-3">
                    <Loader2 className="h-8 w-8 animate-spin text-primary" />
                    <p className="text-sm text-muted-foreground">Executing test...</p>
                  </div>
                ) : executionResult.status === "SUCCESS" && executionResult.result?.passed ? (
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 p-3 rounded-lg bg-green-50 dark:bg-green-950 border border-green-200 dark:border-green-800">
                      <CheckSquare className="h-5 w-5 text-green-600 dark:text-green-400 flex-shrink-0" />
                      <span className="font-medium text-green-700 dark:text-green-300">Test Passed</span>
                    </div>
                    {executionResult.result && (
                      <>
                        <div>
                          <p className="text-xs font-medium text-muted-foreground mb-1">Output:</p>
                          <div className="bg-muted rounded p-2 text-xs font-mono max-h-40 overflow-y-auto">
                            <pre className="whitespace-pre-wrap break-words">{executionResult.result.output}</pre>
                          </div>
                        </div>
                        <div>
                          <p className="text-xs font-medium text-muted-foreground">
                            Execution Time: {executionResult.result.execution_time_ms}ms
                          </p>
                        </div>
                      </>
                    )}
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 p-3 rounded-lg bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-800">
                      <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400 flex-shrink-0" />
                      <span className="font-medium text-red-700 dark:text-red-300">Test Failed</span>
                    </div>
                    {executionResult.error && (
                      <div>
                        <p className="text-xs font-medium text-muted-foreground mb-1">Error:</p>
                        <div className="bg-muted rounded p-2 text-xs font-mono max-h-40 overflow-y-auto">
                          <pre className="whitespace-pre-wrap break-words text-red-600 dark:text-red-400">
                            {executionResult.error}
                          </pre>
                        </div>
                      </div>
                    )}
                    {executionResult.result?.output && (
                      <div>
                        <p className="text-xs font-medium text-muted-foreground mb-1">Output:</p>
                        <div className="bg-muted rounded p-2 text-xs font-mono max-h-40 overflow-y-auto">
                          <pre className="whitespace-pre-wrap break-words">{executionResult.result.output}</pre>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            <DialogFooter>
              {!executionResult ? (
                <>
                  <Button
                    variant="outline"
                    onClick={handleCloseExecutionModal}
                    disabled={isExecuting}
                  >
                    Cancel
                  </Button>
                  <Button
                    onClick={handleExecuteTest}
                    disabled={isExecuting || (requiredVariables.length > 0 && requiredVariables.some(v => !variables[v]?.trim()))}
                  >
                    {isExecuting ? (
                      <>
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Executing...
                      </>
                    ) : (
                      <>
                        <Play className="h-4 w-4 mr-2" />
                        Execute
                      </>
                    )}
                  </Button>
                </>
              ) : (
                <Button variant="outline" onClick={handleCloseExecutionModal} className="w-full">
                  Close
                </Button>
              )}
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </main>
    </div>
  );
};

export default TestCases;
