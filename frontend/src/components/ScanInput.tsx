import { useState } from "react";
import { Play, Target, Layers } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { useCreateScan } from "@/hooks/useScans";
import { useProjectContext } from "@/contexts/ProjectContext";

// Scan depth/level configurations for each tool
const scanDepthOptions: Record<string, Array<{
  value: string;
  label: string;
  description: string;
  duration: string;
}>> = {
  "sqlmap": [
    { value: "1", label: "Level 1 - Basic", description: "Quick scan with basic payloads", duration: "~5 mins" },
    { value: "2", label: "Level 2 - Moderate", description: "Extended tests with common vectors", duration: "~15 mins" },
    { value: "3", label: "Level 3 - Thorough", description: "Comprehensive scan with more payloads", duration: "~30 mins" },
    { value: "4", label: "Level 4 - Intensive", description: "Deep scan with extensive testing", duration: "~1 hour" },
    { value: "5", label: "Level 5 - Maximum", description: "All payloads and test vectors", duration: "~2+ hours" }
  ],
  "nmap": [
    { value: "quick", label: "Quick Scan (-T4)", description: "Fast scan of top 100 ports", duration: "~30 secs" },
    { value: "normal", label: "Normal Scan (-T3)", description: "Standard scan of 1000 common ports", duration: "~2 mins" },
    { value: "comprehensive", label: "Comprehensive (-sV -sC)", description: "Service detection and default scripts", duration: "~5 mins" },
    { value: "intense", label: "Intense Scan (-T4 -A)", description: "Aggressive with OS detection", duration: "~10 mins" },
    { value: "full", label: "Full Scan (All Ports)", description: "Scan all 65535 ports", duration: "~30+ mins" }
  ],
  "w3af": [
    { value: "fast", label: "Fast Audit", description: "Quick vulnerability check", duration: "~10 mins" },
    { value: "standard", label: "Standard Audit", description: "Balanced speed and coverage", duration: "~30 mins" },
    { value: "full", label: "Full Audit", description: "Complete vulnerability assessment", duration: "~2 hours" }
  ],
  "owasp-zap": [
    { value: "baseline", label: "Baseline Scan", description: "Quick passive scan", duration: "~5 mins" },
    { value: "spider", label: "Spider + Passive", description: "Crawl and passive analysis", duration: "~15 mins" },
    { value: "active", label: "Active Scan", description: "Full active vulnerability scan", duration: "~1 hour" },
    { value: "full", label: "Full Attack", description: "Complete attack simulation", duration: "~3+ hours" }
  ],
  "metasploit": [
    { value: "recon", label: "Reconnaissance", description: "Information gathering only", duration: "~5 mins" },
    { value: "scan", label: "Vulnerability Scan", description: "Identify exploitable vulnerabilities", duration: "~15 mins" },
    { value: "exploit", label: "Exploitation", description: "Attempt to exploit found vulnerabilities", duration: "~30 mins" }
  ],
  "gobuster": [
    { value: "small", label: "Small Wordlist", description: "Common directories (1K entries)", duration: "~2 mins" },
    { value: "medium", label: "Medium Wordlist", description: "Extended list (10K entries)", duration: "~10 mins" },
    { value: "large", label: "Large Wordlist", description: "Comprehensive (100K entries)", duration: "~1 hour" },
    { value: "custom", label: "Custom Wordlist", description: "User-provided wordlist", duration: "Variable" }
  ],
  "subfinder": [
    { value: "passive", label: "Passive Only", description: "Search engines and APIs only", duration: "~2 mins" },
    { value: "active", label: "Active Enum", description: "Includes DNS brute-forcing", duration: "~15 mins" },
    { value: "recursive", label: "Recursive Scan", description: "Deep subdomain discovery", duration: "~1 hour" }
  ],
  "sslyze": [
    { value: "quick", label: "Quick Check", description: "Basic SSL/TLS configuration", duration: "~1 min" },
    { value: "standard", label: "Standard Scan", description: "Common vulnerabilities check", duration: "~5 mins" },
    { value: "thorough", label: "Thorough Analysis", description: "All cipher suites and protocols", duration: "~15 mins" }
  ],
  "nosqlmap": [
    { value: "1", label: "Level 1 - Basic", description: "Simple injection tests", duration: "~5 mins" },
    { value: "2", label: "Level 2 - Standard", description: "Common NoSQL payloads", duration: "~15 mins" },
    { value: "3", label: "Level 3 - Deep", description: "Extensive injection testing", duration: "~45 mins" }
  ],
  "hydra": [
    { value: "fast", label: "Fast Attack", description: "Top 100 common passwords", duration: "~5 mins" },
    { value: "medium", label: "Medium Attack", description: "1000 common passwords", duration: "~20 mins" },
    { value: "extensive", label: "Extensive Attack", description: "Large password list", duration: "~2+ hours" }
  ],
  "nessus": [
    { value: "basic", label: "Basic Scan", description: "Quick host discovery and basic vulnerabilities", duration: "~10 mins" },
    { value: "standard", label: "Standard Scan", description: "Comprehensive vulnerability assessment", duration: "~30 mins" },
    { value: "full", label: "Full Scan", description: "Deep scan with compliance checks", duration: "~2+ hours" }
  ]
};

const ScanInput = () => {
  const [targetUrl, setTargetUrl] = useState("");
  const [scanType, setScanType] = useState("nmap");
  const [scanDepth, setScanDepth] = useState("");
  
  const { activeProjectId } = useProjectContext();
  const createScanMutation = useCreateScan();
  
  const currentDepthOptions = scanDepthOptions[scanType] || [];
  
  // Set default depth when scan type changes
  const handleScanTypeChange = (newType: string) => {
    setScanType(newType);
    const defaultDepth = scanDepthOptions[newType]?.[0]?.value || "";
    setScanDepth(defaultDepth);
  };

  const handleStartScan = () => {
    if (!activeProjectId) {
      toast.error("Please select a project before starting a scan");
      return;
    }

    if (!targetUrl) {
      toast.error("Please enter a target URL");
      return;
    }
    
    if (!scanDepth) {
      toast.error("Please select a scan depth/level");
      return;
    }
    
    createScanMutation.mutate({
      target_url: targetUrl,
      scan_type: scanType,
      parameters: {
        depth: scanDepth,
        level: scanDepth
      }
    }, {
      onSuccess: () => {
        // Clear form on success
        setTargetUrl("");
      },
    });
  };

  return (
    <Card className="glass-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Target className="h-5 w-5 text-primary" />
          New Scan
        </CardTitle>
        <CardDescription>Configure and launch a security scan</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="target">Target URL</Label>
          <Input
            id="target"
            placeholder="https://example.com"
            value={targetUrl}
            onChange={(e) => setTargetUrl(e.target.value)}
            className="bg-input/50"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="scan-type">Scan Type</Label>
          <Select value={scanType} onValueChange={handleScanTypeChange}>
            <SelectTrigger id="scan-type" className="bg-input/50">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-popover/95 backdrop-blur-md">
              <SelectItem value="nmap">Nmap (Network Scanner)</SelectItem>
              <SelectItem value="sqlmap">SQLMap (SQL Injection)</SelectItem>
              <SelectItem value="w3af">W3AF (Web App Scanner)</SelectItem>
              <SelectItem value="owasp-zap">OWASP ZAP (Web Proxy)</SelectItem>
              <SelectItem value="metasploit">Metasploit (Exploitation)</SelectItem>
              <SelectItem value="gobuster">Gobuster (Directory Brute Force)</SelectItem>
              <SelectItem value="subfinder">Subfinder (Subdomain Discovery)</SelectItem>
              <SelectItem value="sslyze">SSLyze (SSL/TLS Scanner)</SelectItem>
              <SelectItem value="nosqlmap">NoSQLMap (NoSQL Injection)</SelectItem>
              <SelectItem value="hydra">Hydra (Password Cracking)</SelectItem>
              <SelectItem value="nessus">Nessus (Vulnerability Scanner)</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Scan Depth/Level Selection */}
        {currentDepthOptions.length > 0 && (
          <div className="space-y-2">
            <Label htmlFor="scan-depth" className="flex items-center gap-2">
              <Layers className="h-4 w-4" />
              Scan Depth / Level
            </Label>
            <Select value={scanDepth} onValueChange={setScanDepth}>
              <SelectTrigger id="scan-depth" className="bg-input/50">
                <SelectValue placeholder="Select scan intensity..." />
              </SelectTrigger>
              <SelectContent className="bg-popover/95 backdrop-blur-md max-h-[300px]">
                {currentDepthOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    <div className="flex flex-col gap-1 py-1">
                      <div className="flex items-center gap-2">
                        <span className="font-medium">{option.label}</span>
                        <Badge variant="outline" className="text-xs">{option.duration}</Badge>
                      </div>
                      <span className="text-xs text-muted-foreground">{option.description}</span>
                    </div>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            
            {/* Show selected depth info */}
            {scanDepth && (
              <div className="bg-muted/30 border border-primary/20 rounded p-3 text-sm">
                <div className="flex items-start gap-2">
                  <Layers className="h-4 w-4 text-primary mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-medium text-primary">
                      {currentDepthOptions.find(o => o.value === scanDepth)?.label}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {currentDepthOptions.find(o => o.value === scanDepth)?.description}
                    </p>
                    <p className="text-xs font-medium">
                      ⏱️ Estimated: {currentDepthOptions.find(o => o.value === scanDepth)?.duration}
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        <Button onClick={handleStartScan} className="w-full glow-primary" disabled={!activeProjectId || createScanMutation.isPending}>
          <Play className="mr-2 h-4 w-4" />
          {createScanMutation.isPending ? "Starting Scan..." : "Start Scan"}
        </Button>
      </CardContent>
    </Card>
  );
};

export default ScanInput;
