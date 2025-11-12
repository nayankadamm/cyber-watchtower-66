import { useState } from "react";
import { Download, Filter } from "lucide-react";
import Header from "@/components/Header";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface Vulnerability {
  id: string;
  name: string;
  severity: "Critical" | "High" | "Medium" | "Low";
  tool: string;
  status: string;
  remediation: string;
}

const mockVulnerabilities: Vulnerability[] = [
  {
    id: "1",
    name: "SQL Injection",
    severity: "Critical",
    tool: "SQLMap",
    status: "Open",
    remediation: "Use parameterized queries",
  },
  {
    id: "2",
    name: "Cross-Site Scripting (XSS)",
    severity: "High",
    tool: "OWASP ZAP",
    status: "Open",
    remediation: "Sanitize user input",
  },
  {
    id: "3",
    name: "Outdated SSL/TLS Version",
    severity: "Medium",
    tool: "Nmap",
    status: "Verified",
    remediation: "Upgrade to TLS 1.3",
  },
  {
    id: "4",
    name: "Missing Security Headers",
    severity: "Low",
    tool: "Custom Script",
    status: "Open",
    remediation: "Add security headers",
  },
  {
    id: "5",
    name: "Weak Password Policy",
    severity: "Medium",
    tool: "Metasploit",
    status: "Fixed",
    remediation: "Enforce strong passwords",
  },
];

const getSeverityColor = (severity: string) => {
  switch (severity) {
    case "Critical":
      return "bg-critical text-critical-foreground";
    case "High":
      return "bg-high text-high-foreground";
    case "Medium":
      return "bg-medium text-medium-foreground";
    case "Low":
      return "bg-low text-low-foreground";
    default:
      return "bg-muted text-muted-foreground";
  }
};

const Scans = () => {
  const [severityFilter, setSeverityFilter] = useState<string>("all");

  const filteredVulnerabilities =
    severityFilter === "all"
      ? mockVulnerabilities
      : mockVulnerabilities.filter((v) => v.severity === severityFilter);

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">Scan Results</h1>
            <p className="text-muted-foreground text-lg">Detailed vulnerability findings</p>
          </div>
          <Button className="glow-primary">
            <Download className="mr-2 h-4 w-4" />
            Export Report
          </Button>
        </div>

        <Card className="glass-card">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Vulnerabilities</CardTitle>
                <CardDescription>All detected security issues from recent scans</CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-muted-foreground" />
                <Select value={severityFilter} onValueChange={setSeverityFilter}>
                  <SelectTrigger className="w-[180px] bg-input/50">
                    <SelectValue placeholder="Filter by severity" />
                  </SelectTrigger>
                  <SelectContent className="bg-popover/95 backdrop-blur-md">
                    <SelectItem value="all">All Severities</SelectItem>
                    <SelectItem value="Critical">Critical</SelectItem>
                    <SelectItem value="High">High</SelectItem>
                    <SelectItem value="Medium">Medium</SelectItem>
                    <SelectItem value="Low">Low</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Vulnerability</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Tool</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Remediation</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredVulnerabilities.map((vuln) => (
                  <TableRow key={vuln.id}>
                    <TableCell className="font-medium">{vuln.name}</TableCell>
                    <TableCell>
                      <Badge className={getSeverityColor(vuln.severity)}>{vuln.severity}</Badge>
                    </TableCell>
                    <TableCell className="text-muted-foreground">{vuln.tool}</TableCell>
                    <TableCell>
                      <Badge variant="outline">{vuln.status}</Badge>
                    </TableCell>
                    <TableCell className="text-sm text-muted-foreground">
                      {vuln.remediation}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </main>
    </div>
  );
};

export default Scans;
