import { useState } from "react";
import { Play, Target } from "lucide-react";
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
import { toast } from "sonner";
import { useCreateScan } from "@/hooks/useScans";

const ScanInput = () => {
  const [targetUrl, setTargetUrl] = useState("");
  const [scanType, setScanType] = useState("nmap");
  
  const createScanMutation = useCreateScan();

  const handleStartScan = () => {
    if (!targetUrl) {
      toast.error("Please enter a target URL");
      return;
    }
    
    createScanMutation.mutate({
      target_url: targetUrl,
      scan_type: scanType,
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
          <Select value={scanType} onValueChange={setScanType}>
            <SelectTrigger id="scan-type" className="bg-input/50">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-popover/95 backdrop-blur-md">
              <SelectItem value="sqlmap">SQLMap (SQL Injection)</SelectItem>
              <SelectItem value="nmap">Nmap (Network Scanner)</SelectItem>
              <SelectItem value="w3af">W3AF (Web App Scanner)</SelectItem>
              <SelectItem value="owasp-zap">OWASP ZAP (Web Proxy)</SelectItem>
              <SelectItem value="metasploit">Metasploit (Exploitation)</SelectItem>
              <SelectItem value="gobuster">Gobuster (Directory Brute Force)</SelectItem>
              <SelectItem value="subfinder">Subfinder (Subdomain Discovery)</SelectItem>
              <SelectItem value="sslyze">SSLyze (SSL/TLS Scanner)</SelectItem>
              <SelectItem value="nosqlmap">NoSQLMap (NoSQL Injection)</SelectItem>
              <SelectItem value="hydra">Hydra (Password Cracking)</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <Button onClick={handleStartScan} className="w-full glow-primary" disabled={createScanMutation.isPending}>
          <Play className="mr-2 h-4 w-4" />
          {createScanMutation.isPending ? "Starting Scan..." : "Start Scan"}
        </Button>
      </CardContent>
    </Card>
  );
};

export default ScanInput;
