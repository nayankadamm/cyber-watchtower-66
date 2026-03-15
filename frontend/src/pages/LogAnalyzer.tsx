import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useState } from "react";
import { FileSearch, Loader2, Upload } from "lucide-react";
import { toast } from "sonner";
import { API_BASE_URL } from "@/lib/api";

const LogAnalyzer = () => {
  const [serverType, setServerType] = useState<"ollama" | "lmstudio">("lmstudio");
  const [selectedModel, setSelectedModel] = useState("llama3.2:1b");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<any>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
    }
  };

  const handleAnalyze = async () => {
    if (!selectedFile) {
      toast.error("Please select a log file");
      return;
    }

    setIsAnalyzing(true);
    setAnalysisResult(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("service_type", serverType);
    formData.append("model", selectedModel);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/analyze-logs`, {
        method: "POST",
        body: formData,
      });

      if (response.ok) {
        const data = await response.json();
        setAnalysisResult(data);
        toast.success("Log analysis completed!");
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
            <FileSearch className="h-10 w-10 text-primary" />
            AI Log Analyzer
          </h1>
          <p className="text-muted-foreground text-lg">
            AI-powered log analysis for pattern recognition and threat detection
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Upload Log File</CardTitle>
              <CardDescription>Select a log file to analyze for security threats</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="log-file">Log File</Label>
                <Input
                  id="log-file"
                  type="file"
                  accept=".log,.txt"
                  onChange={handleFileChange}
                  className="cursor-pointer"
                />
              </div>

              <div className="space-y-2">
                <Label>AI Model</Label>
                <Input
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  placeholder="llama3.2:1b"
                />
              </div>

              <Button
                onClick={handleAnalyze}
                disabled={!selectedFile || isAnalyzing}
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
                    Analyze Logs
                  </>
                )}
              </Button>
            </CardContent>
          </Card>

          {analysisResult && (
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>📊 Analysis Results</CardTitle>
                <CardDescription>
                  {analysisResult.service_used} • {analysisResult.model_used}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="prose prose-sm max-w-none prose-invert">
                  <pre className="whitespace-pre-wrap text-sm">
                    {analysisResult.analysis}
                  </pre>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </main>
    </div>
  );
};

export default LogAnalyzer;
