import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { useState, useEffect } from "react";
import { Upload, Shield, Brain, FileText, Loader2, CheckCircle2, AlertCircle } from "lucide-react";
import { toast } from "sonner";

const ThreatModeler = () => {
  const [serverType, setServerType] = useState<"ollama" | "lmstudio">("ollama");
  const [serverUrl, setServerUrl] = useState("http://localhost:11434");
  const [models, setModels] = useState<any[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<any>(null);
  const [validation, setValidation] = useState<any>(null);

  // Fetch available models when server type changes
  useEffect(() => {
    fetchModels();
  }, [serverType]);

  // Update server URL when type changes
  useEffect(() => {
    setServerUrl(serverType === "lmstudio" ? "http://localhost:1234" : "http://localhost:11434");
  }, [serverType]);

  const fetchModels = async () => {
    setIsLoadingModels(true);
    try {
      const response = await fetch(`http://localhost:8000/api/v1/ai/models/${serverType}`);
      if (response.ok) {
        const data = await response.json();
        setModels(data.models || []);
        if (data.models && data.models.length > 0) {
          setSelectedModel(data.models[0].id);
        }
      } else {
        toast.error(`Failed to fetch ${serverType} models. Is the service running?`);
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
        const response = await fetch("http://localhost:8000/api/v1/ai/validate-architecture", {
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
    if (!selectedFile || !selectedModel) {
      toast.error("Please select a file and model");
      return;
    }

    setIsAnalyzing(true);
    setAnalysisResult(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("service_type", serverType);
    formData.append("model", selectedModel);
    formData.append("analysis_mode", "comprehensive");
    formData.append("domain", "general");

    try {
      const response = await fetch("http://localhost:8000/api/v1/ai/threat-model", {
        method: "POST",
        body: formData,
      });

      if (response.ok) {
        const data = await response.json();
        setAnalysisResult(data);
        toast.success("Threat analysis completed!");
      } else {
        const error = await response.json();
        toast.error(`Analysis failed: ${error.detail}`);
      }
    } catch (error) {
      toast.error(`Error: ${error}`);
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
            <Shield className="h-10 w-10 text-primary" />
            AI Threat Modeler
          </h1>
          <p className="text-muted-foreground text-lg">
            STRIDE-based threat analysis powered by Ollama & LMStudio
          </p>
        </div>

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
                <RadioGroup value={serverType} onValueChange={(value: any) => setServerType(value)}>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="ollama" id="ollama" />
                    <Label htmlFor="ollama" className="cursor-pointer">Ollama</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="lmstudio" id="lmstudio" />
                    <Label htmlFor="lmstudio" className="cursor-pointer">LMStudio</Label>
                  </div>
                </RadioGroup>
              </div>

              {/* Server URL */}
              <div className="space-y-2">
                <Label>Server URL</Label>
                <Input 
                  value={serverUrl} 
                  onChange={(e) => setServerUrl(e.target.value)}
                  placeholder="http://localhost:11434"
                />
              </div>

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
              <CardDescription>Upload architecture and generate threat model</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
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
                    <div className="space-y-1">
                      <p className="font-semibold">
                        Completeness Score: {validation.score}%
                      </p>
                      {validation.missing_sections?.length > 0 && (
                        <p className="text-sm">
                          Missing: {validation.missing_sections.join(", ")}
                        </p>
                      )}
                    </div>
                  </AlertDescription>
                </Alert>
              )}

              {/* Analyze Button */}
              <Button
                onClick={handleAnalyze}
                disabled={!selectedFile || !selectedModel || isAnalyzing}
                className="w-full"
                size="lg"
              >
                {isAnalyzing ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <Upload className="mr-2 h-4 w-4" />
                    Run Threat Analysis
                  </>
                )}
              </Button>

              {/* Analysis Results */}
              {analysisResult && (
                <div className="space-y-3 mt-6">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-semibold">🛡️ Analysis Results</h3>
                    <span className="text-xs text-muted-foreground">
                      {analysisResult.service_used} • {analysisResult.model_used}
                    </span>
                  </div>
                  <Card>
                    <CardContent className="pt-6">
                      <div className="prose prose-sm max-w-none dark:prose-invert">
                        <pre className="whitespace-pre-wrap text-sm">
                          {analysisResult.threat_model}
                        </pre>
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
};

export default ThreatModeler;
