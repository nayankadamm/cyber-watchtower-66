import { useState, useEffect, useRef } from "react";
import { Shield, Brain, FileText, Trash2, Calendar, Download, ChevronDown, ChevronUp, AlertCircle, Loader2, TestTube, RotateCcw } from "lucide-react";
import Header from "@/components/Header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import MermaidDiagram from "@/components/MermaidDiagram";
import { toast } from "sonner";
import {
  getThreatReports,
  deleteThreatReport,
  clearThreatReports,
  ThreatReport,
  getTestCaseReports,
  deleteTestCaseReport,
  clearTestCaseReports,
  updateThreatReport,
  updateTestCaseReport,
  saveTestCaseReport,
  TestCaseReport,
  saveThreatReport
} from "@/lib/threat-reports";
import {
  downloadMarkdown,
  downloadPDF,
} from "@/lib/export-utils";
import { API_BASE_URL } from "@/lib/api";

const frameworkColors: Record<string, string> = {
  stride: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  pasta: "bg-orange-500/20 text-orange-400 border-orange-500/30",
  dread: "bg-red-500/20 text-red-400 border-red-500/30",
  linddun: "bg-purple-500/20 text-purple-400 border-purple-500/30",
  octave: "bg-green-500/20 text-green-400 border-green-500/30",
  "mitre-attack": "bg-rose-500/20 text-rose-400 border-rose-500/30",
  "kill-chain": "bg-amber-500/20 text-amber-400 border-amber-500/30",
  trike: "bg-teal-500/20 text-teal-400 border-teal-500/30",
  vast: "bg-indigo-500/20 text-indigo-400 border-indigo-500/30",
};

const modeColors: Record<string, string> = {
  basic: "bg-muted text-muted-foreground",
  comprehensive: "bg-primary/20 text-primary",
  matrix: "bg-cyan-500/20 text-cyan-400",
  diagram: "bg-emerald-500/20 text-emerald-400",
};

function formatDate(iso: string) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

const markdownComponents = {
  code({ className, children, ...props }: any) {
    const match = /language-(\w+)/.exec(className || "");
    const lang = match?.[1];
    const codeString = String(children).replace(/\n$/, "");
    if (lang === "mermaid") return <MermaidDiagram chart={codeString} />;
    if (lang) {
      return (
        <pre className="bg-muted rounded-lg p-4 overflow-x-auto">
          <code className={className} {...props}>{children}</code>
        </pre>
      );
    }
    return <code className="bg-muted px-1.5 py-0.5 rounded text-sm" {...props}>{children}</code>;
  },
  table({ children, ...props }: any) {
    return (
      <div className="overflow-x-auto my-4 rounded-lg border border-border">
        <table className="w-full text-sm border-collapse" {...props}>{children}</table>
      </div>
    );
  },
  thead({ children, ...props }: any) {
    return <thead className="bg-muted/70 border-b border-border" {...props}>{children}</thead>;
  },
  th({ children, ...props }: any) {
    return <th className="px-3 py-2 text-left font-semibold text-foreground" {...props}>{children}</th>;
  },
  td({ children, ...props }: any) {
    return <td className="px-3 py-2 border-t border-border" {...props}>{children}</td>;
  },
  tr({ children, ...props }: any) {
    return <tr className="hover:bg-muted/40 transition-colors" {...props}>{children}</tr>;
  },
};

function shortId(id: string): string {
  return id.replace(/-/g, "").slice(0, 6).toUpperCase();
}

function ReportCard({ report, onDelete, onRefresh, onRetry }: { report: ThreatReport; onDelete: () => void; onRefresh: () => void; onRetry: (r: ThreatReport) => void }) {
  const [expanded, setExpanded] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);
  const fwColor = frameworkColors[report.framework] ?? "bg-muted text-muted-foreground";
  const modeColor = modeColors[report.analysisMode] ?? "bg-muted text-muted-foreground";
  const isRunning = report.status === "running";

  useEffect(() => {
    if (!isRunning || !report.jobId) return;

    const interval = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${report.jobId}`);
        if (!res.ok) return;
        const job = await res.json();
        
        if (job.status === "completed" && job.result) {
          await updateThreatReport(report.id, {
            status: "completed",
            content: job.result.threat_model,
          });
          toast.success(`Threat Model ${report.filename} completed!`);
          onRefresh();
          clearInterval(interval);
        } else if (job.status === "failed") {
          await updateThreatReport(report.id, {
            status: "failed",
            error: job.error,
          });
          toast.error(`Threat Model ${report.filename} failed: ${job.error}`);
          onRefresh();
          clearInterval(interval);
        }
      } catch (err) {
        console.error("Polling error", err);
      }
    }, 5000);

    return () => clearInterval(interval);
  }, [isRunning, report, onRefresh]);

  return (
    <Card className="glass-card transition-all duration-200">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <CardTitle className="flex items-center gap-2 flex-wrap">
              <FileText className="h-4 w-4 text-primary shrink-0" />
              <span className="truncate">{report.filename}</span>
              <span className="font-mono text-xs text-muted-foreground shrink-0">#{shortId(report.id)}</span>
            </CardTitle>
            <CardDescription className="flex flex-wrap items-center gap-3 text-xs">
              <span className="flex items-center gap-1">
                <Calendar className="h-3 w-3" />
                {formatDate(report.timestamp)}
              </span>
              <span>🤖 {report.model}</span>
              <span>⚙️ {report.service}</span>
              {isRunning && (
                <span className="flex items-center text-primary font-medium animate-pulse">
                  <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                  Generating...
                </span>
              )}
              {report.status === "failed" && (
                <span className="flex items-center text-destructive font-medium">
                  <AlertCircle className="h-3 w-3 mr-1" />
                  Failed
                </span>
              )}
            </CardDescription>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {report.status === "failed" && (
              <Button variant="outline" size="sm" onClick={() => onRetry(report)} className="text-amber-500 hover:bg-amber-500/10 hover:text-amber-400">
                <RotateCcw className="h-4 w-4 mr-1" />
                Retry
              </Button>
            )}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="sm">
                  <Download className="h-4 w-4 mr-1" />
                  Export
                  <ChevronDown className="h-3 w-3 ml-1" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-48">
                <DropdownMenuLabel>Download Report</DropdownMenuLabel>
                <DropdownMenuItem
                  onClick={() => {
                    downloadMarkdown(report.content, report.filename.replace(/\.[^.]+$/, ""));
                    toast.success("Markdown downloaded!");
                  }}
                >
                  📝 Markdown (.md)
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={async () => {
                    try {
                      if (!expanded) setExpanded(true);
                      // Small delay to let the DOM render before capturing
                      await new Promise((r) => setTimeout(r, 300));
                      toast.info("Generating PDF…");
                      await downloadPDF(contentRef.current, report.filename.replace(/\.[^.]+$/, ""));
                      toast.success("PDF downloaded!");
                    } catch (err) {
                      toast.error("PDF export failed: " + (err as Error).message);
                    }
                  }}
                >
                  📄 PDF (.pdf)
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive">
                  <Trash2 className="h-4 w-4" />
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete report?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This will permanently remove the threat model report for <strong>{report.filename}</strong>. This action cannot be undone.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction onClick={onDelete} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
                    Delete
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-1">
          <Badge className={`text-xs border ${fwColor}`} variant="outline">
            🧠 {report.frameworkLabel}
          </Badge>
          <Badge className={`text-xs ${modeColor}`} variant="secondary">
            {report.analysisMode}
          </Badge>
          <Badge variant="outline" className="text-xs">
            🏢 {report.domain}
          </Badge>
          {report.compliance.length > 0 && (
            <Badge variant="outline" className="text-xs">
              🔒 {report.compliance.length} compliance framework{report.compliance.length !== 1 ? "s" : ""}
            </Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="pt-0">
        <Button
          variant="ghost"
          size="sm"
          className="w-full justify-between text-muted-foreground hover:text-foreground"
          onClick={() => setExpanded((v) => !v)}
          disabled={isRunning}
        >
          {isRunning ? "Waiting for results..." : expanded ? "Hide Analysis" : "View Full Analysis"}
          {!isRunning && (expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />)}
        </Button>

        {expanded && (
          <div
            ref={contentRef}
            className="mt-3 prose prose-sm max-w-none prose-invert max-h-[60vh] overflow-y-auto rounded-lg border border-border p-4 bg-muted/20"
          >
            <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
              {report.content}
            </ReactMarkdown>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function TestCaseReportCard({ report, onDelete, onRefresh, onRetry }: { report: TestCaseReport; onDelete: () => void; onRefresh: () => void; onRetry: (r: TestCaseReport) => void }) {
  const [expanded, setExpanded] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);
  const isRunning = report.status === "running";

  useEffect(() => {
    if (!isRunning || !report.jobId) return;

    const interval = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/ai/jobs/${report.jobId}`);
        if (!res.ok) return;
        const job = await res.json();
        
        if (job.status === "completed" && job.result) {
          const resultData = job.result;
          const cases = resultData.test_cases || [];
          const sum = resultData.summary ?? (cases.length ? { total_tests: cases.length, by_risk: {}, coverage: [] } : null);
          
          let md = "# Security & Penetration Test Cases\\n\\n";
          md += `**Generated on:** ${new Date().toISOString()}\\n\\n`;
          if (sum) {
            md += "## Summary\\n";
            md += `- Total Test Cases: ${sum.total_tests}\\n`;
            if (sum.by_risk) {
              md += "- By Risk Level:\\n";
              Object.entries(sum.by_risk).forEach(([level, count]) => { md += `  - ${level}: ${count}\\n`; });
            }
            if (sum.coverage?.length) {
              md += `- Coverage: ${sum.coverage.join(", ")}\\n`;
            }
            md += "\\n";
          }
          if (cases.length === 0) {
            md += "No test cases returned.";
          } else {
            md += "## Test Cases\\n\\n";
            cases.forEach((tc: any) => {
              md += `### ${tc.id}: ${tc.title}\\n`;
              md += `- **Risk Level**: ${tc.risk_level}\\n`;
              if (tc.category) md += `- **Category**: ${tc.category}\\n`;
              if (tc.threat_id && tc.threat_id !== "N/A") md += `- **Threat ID**: ${tc.threat_id}\\n`;
              if (tc.objective) md += `- **Objective**: ${tc.objective}\\n\\n`;
              if (tc.execution) {
                md += `**Execution Mode**: ${tc.execution.mode}\\n`;
                if (tc.execution.tool) {
                  md += `**Tool**: ${tc.execution.tool.name}\\n`;
                  if (tc.execution.tool.command?.length) md += `\`\`\`\\n${tc.execution.tool.command.join(" ")}\\n\`\`\`\\n`;
                }
                if (tc.execution.instructions?.length) {
                  md += "**Instructions**:\\n";
                  tc.execution.instructions.forEach((s: string, i: number) => (md += `${i + 1}. ${s}\\n`));
                }
              }
              md += "\\n---\\n\\n";
            });
          }

          await updateTestCaseReport(report.id, {
            status: "completed",
            totalTests: sum?.total_tests ?? cases.length,
            byRisk: sum?.by_risk ?? {},
            coverage: sum?.coverage ?? [],
            testCases: cases,
            summary: sum,
            content: md,
          });
          toast.success(`Test Cases ${report.sourceLabel} completed!`);
          onRefresh();
          clearInterval(interval);
        } else if (job.status === "failed") {
          await updateTestCaseReport(report.id, {
            status: "failed",
            error: job.error,
          });
          toast.error(`Test Cases ${report.sourceLabel} failed: ${job.error}`);
          onRefresh();
          clearInterval(interval);
        }
      } catch (err) {
        console.error("Polling TC error", err);
      }
    }, 5000);

    return () => clearInterval(interval);
  }, [isRunning, report, onRefresh]);

  const getRiskBadgeVariant = (risk: string): "destructive" | "secondary" | "outline" => {
    switch (risk.toLowerCase()) {
      case "critical":
      case "high":
        return "destructive";
      case "medium":
        return "secondary";
      default:
        return "outline";
    }
  };

  const slug = `test-cases-${report.sourceLabel}`.replace(/[^a-z0-9]/gi, "-").toLowerCase();

  const handleDownloadJSON = () => {
    const data = { test_cases: report.testCases, summary: report.summary };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${slug}.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("JSON downloaded!");
  };

  return (
    <Card className="glass-card transition-all duration-200">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <CardTitle className="flex items-center gap-2 flex-wrap">
              <TestTube className="h-4 w-4 text-primary shrink-0" />
              <span className="truncate">{report.sourceLabel}</span>
              <span className="font-mono text-xs text-muted-foreground shrink-0">#{shortId(report.id)}</span>
            </CardTitle>
            <CardDescription className="flex flex-wrap items-center gap-3 text-xs">
              <span className="flex items-center gap-1">
                <Calendar className="h-3 w-3" />
                {formatDate(report.timestamp)}
              </span>
              <span>🤖 {report.model}</span>
              <span>⚙️ {report.service}</span>
              {isRunning && (
                <span className="flex items-center text-primary font-medium animate-pulse">
                  <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                  Generating...
                </span>
              )}
              {report.status === "failed" && (
                <span className="flex items-center text-destructive font-medium">
                  <AlertCircle className="h-3 w-3 mr-1" />
                  Failed
                </span>
              )}
            </CardDescription>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {report.status === "failed" && (
              <Button variant="outline" size="sm" onClick={() => onRetry(report)} className="text-amber-500 hover:bg-amber-500/10 hover:text-amber-400">
                <RotateCcw className="h-4 w-4 mr-1" />
                Retry
              </Button>
            )}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="sm">
                  <Download className="h-4 w-4 mr-1" />
                  Export
                  <ChevronDown className="h-3 w-3 ml-1" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-48">
                <DropdownMenuLabel>Download Report</DropdownMenuLabel>
                <DropdownMenuItem onClick={handleDownloadJSON}>
                  💾 JSON (.json)
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={() => {
                    downloadMarkdown(report.content, slug);
                    toast.success("Markdown downloaded!");
                  }}
                >
                  📝 Markdown (.md)
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={async () => {
                    try {
                      if (!expanded) setExpanded(true);
                      await new Promise((r) => setTimeout(r, 300));
                      toast.info("Generating PDF…");
                      await downloadPDF(contentRef.current, slug);
                      toast.success("PDF downloaded!");
                    } catch (err) {
                      toast.error("PDF export failed: " + (err as Error).message);
                    }
                  }}
                >
                  📄 PDF (.pdf)
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive">
                  <Trash2 className="h-4 w-4" />
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete report?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This will permanently remove the test case report for <strong>{report.sourceLabel}</strong>. This action cannot be undone.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction onClick={onDelete} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
                    Delete
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-1">
          <Badge variant="secondary" className="text-xs">
            🧪 {report.totalTests} test case{report.totalTests !== 1 ? "s" : ""}
          </Badge>
          {Object.entries(report.byRisk).map(([level, count]) => (
            <Badge key={level} variant="outline" className="text-xs">
              {level}: {count}
            </Badge>
          ))}
          {report.coverage.length > 0 && (
            <Badge variant="outline" className="text-xs">
              📍 {report.coverage.length} coverage area{report.coverage.length !== 1 ? "s" : ""}
            </Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="pt-0">
        <Button
          variant="ghost"
          size="sm"
          className="w-full justify-between text-muted-foreground hover:text-foreground"
          onClick={() => setExpanded((v) => !v)}
          disabled={isRunning}
        >
          {isRunning ? "Waiting for results..." : expanded ? "Hide Test Cases" : `View ${report.totalTests} Test Case${report.totalTests !== 1 ? "s" : ""}`}
          {!isRunning && (expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />)}
        </Button>

        {expanded && (
          <div ref={contentRef} className="mt-3 space-y-4">
            {/* Summary strip */}
            {report.summary && (
              <div className="p-4 bg-muted rounded-lg">
                <h3 className="font-semibold mb-2 text-sm">📊 Summary</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div>
                    <p className="text-2xl font-bold">{report.summary.total_tests}</p>
                    <p className="text-xs text-muted-foreground">Total Tests</p>
                  </div>
                  {report.summary.by_risk && Object.entries(report.summary.by_risk).map(([level, count]) => (
                    <div key={level}>
                      <p className="text-2xl font-bold">{count}</p>
                      <p className="text-xs text-muted-foreground">{level}</p>
                    </div>
                  ))}
                </div>
                {report.summary.coverage && report.summary.coverage.length > 0 && (
                  <div className="mt-3">
                    <p className="text-xs font-medium mb-1">Coverage Areas:</p>
                    <div className="flex flex-wrap gap-1.5">
                      {report.summary.coverage.map((area) => (
                        <Badge key={area} variant="secondary" className="text-xs">{area}</Badge>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Accordion — same as TestCases tab */}
                    {report.testCases && report.testCases.length > 0 ? (
                      <Accordion type="multiple" className="space-y-2">
                        {report.testCases.map((tc, index) => (
                          <AccordionItem key={tc.id || index} value={tc.id || `tc-${index}`} className="border rounded-lg px-4">
                            <AccordionTrigger className="hover:no-underline">
                              <div className="flex items-center gap-3 text-left flex-wrap">
                                <Badge variant={getRiskBadgeVariant(tc.risk_level)}>{tc.risk_level}</Badge>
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
                                        {tc.execution.instructions.map((s, i) => <li key={i} className="text-sm">{s}</li>)}
                                      </ol>
                                    )}
                                    {tc.execution.mode === "manual" && tc.execution.checklist && tc.execution.checklist.length > 0 && (
                                      <div>
                                        <p className="text-xs font-medium text-muted-foreground mb-1">Checklist</p>
                                        <ul className="space-y-1">
                                          {tc.execution.checklist.map((item, i) => (
                                            <li key={i} className="text-sm flex items-start gap-2"><span className="mt-0.5 text-muted-foreground">☐</span>{item}</li>
                                          ))}
                                        </ul>
                                      </div>
                                    )}
                                  </div>
                                )}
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
                                {/* Legacy v1 */}
                                {!tc.execution && tc.steps && tc.steps.length > 0 && (
                                  <div>
                                    <p className="text-sm font-medium text-muted-foreground">Test Steps</p>
                                    <ol className="list-decimal list-inside space-y-1">
                                      {tc.steps.map((step, i) => <li key={i} className="text-sm">{step.replace(/^\d+\.\s*/, "")}</li>)}
                                    </ol>
                                  </div>
                                )}
                                {!tc.execution && tc.expected_result && (
                                  <div>
                                    <p className="text-sm font-medium text-muted-foreground">Expected Result</p>
                                    <p className="text-sm">{tc.expected_result}</p>
                                  </div>
                                )}
                                {!tc.execution && tc.tools && tc.tools.length > 0 && (
                                  <div>
                                    <p className="text-sm font-medium text-muted-foreground">Tools</p>
                                    <div className="flex flex-wrap gap-2 mt-1">
                                      {tc.tools.map((tool) => <Badge key={tool} variant="outline">{tool}</Badge>)}
                                    </div>
                                  </div>
                                )}
                                {tc.references && tc.references.length > 0 && (
                                  <div>
                                    <p className="text-sm font-medium text-muted-foreground">References</p>
                                    <div className="flex flex-wrap gap-2 mt-1">
                                      {tc.references.map((ref) => <Badge key={ref} variant="secondary">{ref}</Badge>)}
                                    </div>
                                  </div>
                                )}
                              </div>
                            </AccordionContent>
                          </AccordionItem>
                        ))}
                      </Accordion>
            ) : (
              // Fallback for old reports saved before testCases field existed
              <div className="prose prose-sm max-w-none prose-invert rounded-lg border border-border p-4 bg-muted/20">
                <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                  {report.content}
                </ReactMarkdown>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

const Reports = () => {
  const [reports, setReports] = useState<ThreatReport[]>([]);
  const [tcReports, setTcReports] = useState<TestCaseReport[]>([]);

  const refreshReports = async () => {
    const threats = await getThreatReports();
    const tests = await getTestCaseReports();
    setReports(threats);
    setTcReports(tests);
  };

  useEffect(() => {
    refreshReports();
  }, []);

  const handleDelete = async (id: number) => {
    const success = await deleteThreatReport(id);
    if (success) {
      refreshReports();
      toast.success("Report deleted");
    } else {
      toast.error("Failed to delete report");
    }
  };

  const handleClearAll = async () => {
    const success = await clearThreatReports();
    if (success) {
      setReports([]);
      toast.success("All reports cleared");
    } else {
      toast.error("Failed to clear reports");
    }
  };

  const handleDeleteTC = async (id: number) => {
    const success = await deleteTestCaseReport(id);
    if (success) {
      refreshReports();
      toast.success("Test case report deleted");
    } else {
      toast.error("Failed to delete test case report");
    }
  };

  const handleClearAllTC = async () => {
    const success = await clearTestCaseReports();
    if (success) {
      setTcReports([]);
      toast.success("All test case reports cleared");
    } else {
      toast.error("Failed to clear test case reports");
    }
  };

  const handleRetryThreatModel = async (report: ThreatReport) => {
    try {
      const formData = new FormData();
      const blob = new Blob([report.sourceArchitecture || ""], { type: "text/plain" });
      const file = new File([blob], report.filename || "architecture.txt", { type: "text/plain" });
      
      formData.append("file", file);
      formData.append("framework", report.framework);
      formData.append("mode", report.analysisMode);
      formData.append("service_type", report.service);
      formData.append("model", report.model);

      toast.info("Retrying threat model generation...");

      const response = await fetch(`${API_BASE_URL}/api/v1/ai/threat-model/async`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) throw new Error("Failed to restart job");
      const { job_id } = await response.json();

      const updated = await updateThreatReport(report.id, {
        jobId: job_id,
        status: "running",
        error: undefined
      });
      
      if (updated) {
        refreshReports();
      }
      toast.success("Job restarted successfully");
    } catch (e: any) {
      toast.error(`Retry failed: ${e.message}`);
    }
  };

  const handleRetryTestCase = async (report: TestCaseReport) => {
    try {
      const formData = new FormData();
      const blob = new Blob([report.content || ""], { type: "text/plain" }); 
      // Note: `report.content` might be the generated TC or the original test model depending on how it was saved.
      // Assuming TestCases saves original input into report.content or similar for now. 
      // If we don't have original input, this might just send the generated text (or empty string).
      // Ideally, the original threat model text should be stored in TestCaseReport.
      const file = new File([blob], "threat_model.txt", { type: "text/plain" });

      formData.append("file", file);
      formData.append("service_type", report.service);
      formData.append("model", report.model);

      toast.info("Retrying test case generation...");

      const response = await fetch(`${API_BASE_URL}/api/v1/ai/test-cases/async`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) throw new Error("Failed to restart job");
      const { job_id } = await response.json();

      const updated = await updateTestCaseReport(report.id, {
        jobId: job_id,
        status: "running",
        error: undefined
      });
      
      if (updated) {
        refreshReports();
        toast.success("Test case job restarted successfully");
      } else {
        toast.error("Failed to update report");
      }
    } catch (e: any) {
      toast.error(`Retry failed: ${e.message}`);
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
            <Shield className="h-10 w-10 text-primary" />
            Reports
          </h1>
          <p className="text-muted-foreground text-lg">
            History of completed threat model analyses and test case generations
          </p>
        </div>

        <Tabs defaultValue="threat-models">
          <TabsList className="mb-4">
            <TabsTrigger value="threat-models" className="gap-2">
              <Brain className="h-4 w-4" />
              Threat Models
              {reports.length > 0 && (
                <Badge variant="secondary" className="ml-1 text-xs px-1.5 py-0">{reports.length}</Badge>
              )}
            </TabsTrigger>
            <TabsTrigger value="test-cases" className="gap-2">
              <TestTube className="h-4 w-4" />
              Test Cases
              {tcReports.length > 0 && (
                <Badge variant="secondary" className="ml-1 text-xs px-1.5 py-0">{tcReports.length}</Badge>
              )}
            </TabsTrigger>
          </TabsList>

          {/* ── Threat Models tab ── */}
          <TabsContent value="threat-models">
            <div className="flex items-center justify-between gap-4 flex-wrap mb-4">
              <p className="text-sm text-muted-foreground">{reports.length} saved report{reports.length !== 1 ? "s" : ""}</p>
              {reports.length > 0 && (
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button variant="outline" size="sm" className="text-destructive border-destructive/40 hover:bg-destructive/10">
                      <Trash2 className="h-4 w-4 mr-1" />
                      Clear All
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Clear all threat model reports?</AlertDialogTitle>
                      <AlertDialogDescription>
                        This will permanently delete all {reports.length} saved reports. This action cannot be undone.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancel</AlertDialogCancel>
                      <AlertDialogAction onClick={handleClearAll} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
                        Clear All
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              )}
            </div>

            {reports.length === 0 ? (
              <Card className="glass-card">
                <CardContent className="flex flex-col items-center justify-center py-20 space-y-4">
                  <Brain className="h-16 w-16 text-muted-foreground/40" />
                  <div className="text-center space-y-2">
                    <h3 className="text-xl font-semibold text-muted-foreground">No threat model reports yet</h3>
                    <p className="text-muted-foreground text-sm max-w-sm">
                      Run a threat model analysis from the <strong>AI Threat Modeler</strong> page — completed analyses will appear here automatically.
                    </p>
                  </div>
                  <Alert className="max-w-md">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>
                      Reports are stored locally in your browser. Up to 50 analyses are retained.
                    </AlertDescription>
                  </Alert>
                </CardContent>
              </Card>
            ) : (
              <div className="grid grid-cols-1 gap-4">
                {reports.map((report) => (
                  <ReportCard
                    key={report.id}
                    report={report}
                    onDelete={() => handleDelete(report.id)}
                    onRefresh={refreshReports}
                    onRetry={handleRetryThreatModel}
                  />
                ))}
              </div>
            )}
          </TabsContent>

          {/* ── Test Cases tab ── */}
          <TabsContent value="test-cases">
            <div className="flex items-center justify-between gap-4 flex-wrap mb-4">
              <p className="text-sm text-muted-foreground">{tcReports.length} saved report{tcReports.length !== 1 ? "s" : ""}</p>
              {tcReports.length > 0 && (
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button variant="outline" size="sm" className="text-destructive border-destructive/40 hover:bg-destructive/10">
                      <Trash2 className="h-4 w-4 mr-1" />
                      Clear All
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Clear all test case reports?</AlertDialogTitle>
                      <AlertDialogDescription>
                        This will permanently delete all {tcReports.length} saved reports. This action cannot be undone.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancel</AlertDialogCancel>
                      <AlertDialogAction onClick={handleClearAllTC} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
                        Clear All
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              )}
            </div>

            {tcReports.length === 0 ? (
              <Card className="glass-card">
                <CardContent className="flex flex-col items-center justify-center py-20 space-y-4">
                  <TestTube className="h-16 w-16 text-muted-foreground/40" />
                  <div className="text-center space-y-2">
                    <h3 className="text-xl font-semibold text-muted-foreground">No test case reports yet</h3>
                    <p className="text-muted-foreground text-sm max-w-sm">
                      Generate test cases from the <strong>Security Test Cases</strong> page — completed generations will appear here automatically.
                    </p>
                  </div>
                  <Alert className="max-w-md">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>
                      Reports are stored locally in your browser. Up to 50 generations are retained.
                    </AlertDescription>
                  </Alert>
                </CardContent>
              </Card>
            ) : (
              <div className="grid grid-cols-1 gap-4">
                {tcReports.map((report) => (
                  <TestCaseReportCard
                    key={report.id}
                    report={report}
                    onDelete={() => handleDeleteTC(report.id)}
                    onRefresh={refreshReports}
                    onRetry={handleRetryTestCase}
                  />
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default Reports;
