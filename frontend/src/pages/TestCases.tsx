import { useState, useEffect } from "react";
import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { TestTube, Loader2, Download, AlertCircle, CheckCircle, Info, RefreshCw, Brain, Clipboard } from "lucide-react";
import { toast } from "sonner";

interface TestCase {
  id: string;
  title: string;
  threat_id?: string;
  category: string;
  risk_level: string;
  objective: string;
  preconditions?: string[];
  steps: string[];
  expected_result: string;
  tools?: string[];
  references?: string[];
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

const TestCases = () => {
  const [threatModel, setThreatModel] = useState("");
  const [serverType, setServerType] = useState<"ollama" | "lmstudio" | "huggingface" | "copilot">("ollama");
  const [serverUrl, setServerUrl] = useState("http://localhost:11434");
  const [selectedModel, setSelectedModel] = useState("");
  const [models, setModels] = useState<Model[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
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

  // Update server URL when server type changes
  useEffect(() => {
    if (serverType === "ollama") {
      setServerUrl("http://localhost:11434");
    } else if (serverType === "lmstudio") {
      setServerUrl("http://localhost:1234");
    } else if (serverType === "huggingface" || serverType === "copilot") {
      setServerUrl("");
    }
    setSelectedModel("");
    setModels([]);
  }, [serverType]);

  // Copilot SDK models
  const copilotModels: Model[] = [
    { id: "gpt-4o", name: "GPT-4o", size: "Cloud" },
    { id: "gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
    { id: "claude-3.5-sonnet", name: "Claude 3.5 Sonnet", size: "Cloud" },
    { id: "o3-mini", name: "o3-mini", size: "Cloud" },
  ];

  // Fetch available models
  const fetchModels = async () => {
    if (serverType === "huggingface") {
      setModels(huggingfaceModels);
      if (huggingfaceModels.length > 0) {
        setSelectedModel(huggingfaceModels[0].id);
      }
      return;
    }

    if (serverType === "copilot") {
      setModels(copilotModels);
      if (copilotModels.length > 0) {
        setSelectedModel(copilotModels[0].id);
      }
      return;
    }

    setIsLoadingModels(true);
    try {
      const response = await fetch(`http://localhost:8000/api/v1/ai/models/${serverType}`);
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

  // Load saved threat model from localStorage (if available)
  useEffect(() => {
    const savedThreatModel = localStorage.getItem("lastThreatModel");
    if (savedThreatModel) {
      setThreatModel(savedThreatModel);
      toast.info("Loaded threat model from previous analysis");
    }
  }, []);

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
      const response = await fetch("http://localhost:8000/api/v1/ai/generate-test-cases", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          threat_model: threatModel,
          service_type: serverType,
          model: selectedModel,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        setTestCases(data.test_cases || []);
        setSummary(data.summary || null);
        toast.success(`Generated ${data.test_cases?.length || 0} test cases!`);
      } else {
        const error = await response.json();
        toast.error(`Generation failed: ${error.detail}`);
      }
    } catch (error) {
      toast.error(`Error: ${error}`);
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
      md += `- **Category**: ${tc.category}\n`;
      if (tc.threat_id) md += `- **Threat ID**: ${tc.threat_id}\n`;
      md += `- **Objective**: ${tc.objective}\n\n`;

      if (tc.preconditions?.length) {
        md += "**Preconditions**:\n";
        tc.preconditions.forEach((p) => (md += `- ${p}\n`));
        md += "\n";
      }

      md += "**Test Steps**:\n";
      tc.steps.forEach((step) => (md += `${step}\n`));
      md += `\n**Expected Result**: ${tc.expected_result}\n`;

      if (tc.tools?.length) {
        md += `\n**Tools**: ${tc.tools.join(", ")}\n`;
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
            <strong>Input:</strong> Paste the threat model output from the Threat Modeler page below. 
            The AI will analyze it and generate comprehensive security test cases with steps, tools, and references.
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
                <RadioGroup value={serverType} onValueChange={(value: any) => setServerType(value)}>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="ollama" id="ollama" />
                    <Label htmlFor="ollama" className="cursor-pointer">🦙 Ollama</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="lmstudio" id="lmstudio" />
                    <Label htmlFor="lmstudio" className="cursor-pointer">🖥️ LMStudio</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="huggingface" id="huggingface" />
                    <Label htmlFor="huggingface" className="cursor-pointer">🤗 Hugging Face (Local)</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="copilot" id="copilot" />
                    <Label htmlFor="copilot" className="cursor-pointer">🤖 Copilot SDK (GitHub)</Label>
                  </div>
                </RadioGroup>
              </div>

              {/* Server URL - not needed for Hugging Face or Copilot */}
              {serverType !== "huggingface" && serverType !== "copilot" && (
                <div className="space-y-2">
                  <Label>Server URL</Label>
                  <Input 
                    value={serverUrl} 
                    onChange={(e) => setServerUrl(e.target.value)}
                    placeholder={serverType === "ollama" ? "http://localhost:11434" : "http://localhost:1234"}
                  />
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

              {/* Threat Model Input */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>📝 Threat Model Input</Label>
                  <Button variant="ghost" size="sm" onClick={pasteFromClipboard}>
                    <Clipboard className="h-4 w-4 mr-1" />
                    Paste
                  </Button>
                </div>
                <Textarea
                  placeholder="Paste your threat model markdown here...

This should be the output from the Threat Modeler page.

You can also paste threat models from other sources."
                  value={threatModel}
                  onChange={(e) => setThreatModel(e.target.value)}
                  className="min-h-[300px] font-mono text-sm"
                />
                <p className="text-xs text-muted-foreground">
                  {threatModel.length} characters
                </p>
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
                          {tc.threat_id && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Threat ID</p>
                              <p>{tc.threat_id}</p>
                            </div>
                          )}
                          
                          <div>
                            <p className="text-sm font-medium text-muted-foreground">Objective</p>
                            <p>{tc.objective}</p>
                          </div>

                          {tc.preconditions && tc.preconditions.length > 0 && (
                            <div>
                              <p className="text-sm font-medium text-muted-foreground">Preconditions</p>
                              <ul className="list-disc list-inside">
                                {tc.preconditions.map((p, i) => (
                                  <li key={i}>{p}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          <div>
                            <p className="text-sm font-medium text-muted-foreground">Test Steps</p>
                            <ol className="list-decimal list-inside space-y-1">
                              {tc.steps.map((step, i) => (
                                <li key={i} className="text-sm">{step.replace(/^\d+\.\s*/, '')}</li>
                              ))}
                            </ol>
                          </div>

                          <div>
                            <p className="text-sm font-medium text-muted-foreground">Expected Result</p>
                            <p className="text-sm">{tc.expected_result}</p>
                          </div>

                          {tc.tools && tc.tools.length > 0 && (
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
