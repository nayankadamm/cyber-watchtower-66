import { useState, useEffect, useRef } from "react";
import { Download, FileText, Calendar, Trash2, ChevronDown, ChevronUp, Shield, Brain, AlertCircle, TestTube, Play, CheckSquare, AlertTriangle, Loader2, X } from "lucide-react";
import Header from "@/components/Header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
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
  type ThreatReport,
  getTestCaseReports,
  deleteTestCaseReport,
  clearTestCaseReports,
  type TestCaseReport,
} from "@/lib/threat-reports";
import {
  downloadMarkdown,
  downloadPDF,
} from "@/lib/export-utils";
import { testsAPI } from "@/lib/api";

interface TestExecutionResult {
  status: "PENDING" | "PROGRESS" | "SUCCESS" | "FAILURE";
  result?: {
    passed: boolean;
    output: string;
    execution_time_ms: number;
  };
  error?: string;
}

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

function ReportCard({ report, onDelete }: { report: ThreatReport; onDelete: () => void }) {
  const [expanded, setExpanded] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);
  const fwColor = frameworkColors[report.framework] ?? "bg-muted text-muted-foreground";
  const modeColor = modeColors[report.analysisMode] ?? "bg-muted text-muted-foreground";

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
            </CardDescription>
          </div>

          <div className="flex items-center gap-2 shrink-0">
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
        >
          {expanded ? "Hide Analysis" : "View Full Analysis"}
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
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

function TestCaseReportCard({ report, onDelete }: { report: TestCaseReport; onDelete: () => void }) {
  const [expanded, setExpanded] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  // Test Execution State
  const [executingTestId, setExecutingTestId] = useState<string | null>(null);
  const [currentTestCase, setCurrentTestCase] = useState<any | null>(null);
  const [showVariablesModal, setShowVariablesModal] = useState(false);
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [requiredVariables, setRequiredVariables] = useState<string[]>([]);
  const [executionTaskId, setExecutionTaskId] = useState<string | null>(null);
  const [executionResult, setExecutionResult] = useState<TestExecutionResult | null>(null);
  const [isExecuting, setIsExecuting] = useState(false);
  const executionPollRef = useRef<NodeJS.Timeout | null>(null);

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

  // Extract variables from test steps ({{VAR}} or ${VAR} pattern)
  const extractVariablesFromTestSteps = (testCase: any): string[] => {
    const variables = new Set<string>();
    
    if (testCase.execution?.mode === "automated" && testCase.execution.tool?.command) {
      testCase.execution.tool.command.forEach((cmd: string) => {
        // Match both {{VAR}} and ${VAR} patterns
        const matches = cmd.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
        if (matches) {
          matches.forEach((match: string) => {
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

    if (testCase.preconditions) {
      testCase.preconditions.forEach((p: any) => {
        if (typeof p === "string") {
          const matches = p.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
          if (matches) {
            matches.forEach((match: string) => {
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

    if (testCase.assertions) {
      testCase.assertions.forEach((a: any) => {
        if (typeof a.expected === "string") {
          const matches = a.expected.match(/\{\{([^}]+)\}\}|\$\{([^}]+)\}/g);
          if (matches) {
            matches.forEach((match: string) => {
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

  // Open execution modal
  const handleOpenExecuteModal = (testCase: any) => {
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

      if (response.status === "PENDING" || response.status === "PROGRESS") {
        executionPollRef.current = setTimeout(() => pollTaskStatus(taskId), 2000);
      } else {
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
            </CardDescription>
          </div>

          <div className="flex items-center gap-2 shrink-0">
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
        >
          {expanded ? "Hide Test Cases" : `View ${report.totalTests} Test Case${report.totalTests !== 1 ? "s" : ""}`}
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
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
                              <div className="flex items-center gap-3 text-left w-full">
                                <Badge variant={getRiskBadgeVariant(tc.risk_level)}>{tc.risk_level}</Badge>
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
    </Card>
  );
}

const Reports = () => {
  const [reports, setReports] = useState<ThreatReport[]>([]);
  const [tcReports, setTcReports] = useState<TestCaseReport[]>([]);

  useEffect(() => {
    // Load reports on mount
    setReports(getThreatReports());
    setTcReports(getTestCaseReports());
    
    // Poll for new reports every 2 seconds (in case they were added from TestCases page)
    const interval = setInterval(() => {
      setTcReports(getTestCaseReports());
      setReports(getThreatReports());
    }, 2000);
    
    return () => clearInterval(interval);
  }, []);

  const handleDelete = (id: string) => {
    deleteThreatReport(id);
    setReports(getThreatReports());
    toast.success("Report deleted");
  };

  const handleClearAll = () => {
    clearThreatReports();
    setReports([]);
    toast.success("All reports cleared");
  };

  const handleDeleteTC = (id: string) => {
    deleteTestCaseReport(id);
    setTcReports(getTestCaseReports());
    toast.success("Test case report deleted");
  };

  const handleClearAllTC = () => {
    clearTestCaseReports();
    setTcReports([]);
    toast.success("All test case reports cleared");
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
