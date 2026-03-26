/**
 * ComponentAnalysis.tsx
 *
 * Purpose-built page for the LangGraph-powered component-wise threat analysis.
 * Route: /component-analysis
 *
 * Layout:
 *   Top    — page title + RAG status badge
 *   Middle — [AI Config panel] | [File Upload + Analysis Config]
 *   Bottom — Results tabs (Overview / Components / Threats / Interactions / Mitigations)
 *          — Past Analyses history table
 */

import { useState, useEffect, useCallback, useRef } from "react";
import { useLocation } from "react-router-dom";
import Header from "@/components/Header";
import { API_BASE_URL } from "@/lib/api";
import {
  runAnalysis,
  listAnalyses,
  getAnalysis,
  getComponentDetail,
  getThreats,
  getInteractions,
  getMitigations,
  deleteAnalysis,
  getRagStatus,
  pollJob,
  type ThreatAnalysisRequest,
  type ThreatAnalysisListItem,
  type ThreatAnalysisResponse,
  type ComponentSummary,
  type ComponentDetailResponse,
  type ThreatItem,
  type InteractionSummary,
  type MitigationItem,
  type RAGStatusResponse,
  type ServerType,
} from "@/lib/threat-analysis-api";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Shield,
  Brain,
  Upload,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Trash2,
  ChevronDown,
  ChevronRight,
  Lock,
  Unlock,
  ArrowRight,
  Database,
  Cpu,
  Globe,
  Server,
  Info,
  RefreshCw,
  Zap,
  Wifi,
} from "lucide-react";
import { toast } from "sonner";

// ─────────────────────────────────────────────────────────────────────────────
// Constants
// ─────────────────────────────────────────────────────────────────────────────

const CLOUD_PROVIDERS: ServerType[] = [
  "copilot",
  "openai",
  "anthropic",
  "gemini",
  "azure",
  "openrouter",
];

const RISK_COLOURS: Record<string, string> = {
  Critical: "bg-red-600 text-white",
  High: "bg-orange-500 text-white",
  Medium: "bg-yellow-500 text-black",
  Low: "bg-blue-500 text-white",
  Info: "bg-slate-400 text-white",
};

const EFFORT_COLOURS: Record<string, string> = {
  Low: "bg-green-600 text-white",
  Medium: "bg-yellow-500 text-black",
  High: "bg-red-500 text-white",
};

const SEVERITY_COLOURS: Record<string, string> = {
  Critical: "bg-red-600 text-white",
  High: "bg-orange-500 text-white",
  Medium: "bg-yellow-500 text-black",
  Low: "bg-blue-400 text-white",
  Info: "bg-slate-400 text-white",
};

const COMP_TYPE_ICON: Record<string, React.ReactNode> = {
  service: <Cpu className="h-4 w-4" />,
  database: <Database className="h-4 w-4" />,
  api: <Globe className="h-4 w-4" />,
  frontend: <Globe className="h-4 w-4" />,
  infrastructure: <Server className="h-4 w-4" />,
};

const domains = [
  { value: "general", label: "General" },
  { value: "fintech", label: "FinTech / Banking" },
  { value: "healthcare", label: "Healthcare / HIPAA" },
  { value: "ecommerce", label: "E-Commerce" },
  { value: "iot", label: "IoT / Embedded" },
  { value: "cloud-native", label: "Cloud-Native / SaaS" },
  { value: "automotive", label: "Automotive" },
  { value: "energy", label: "Energy / Industrial" },
];

const complianceFrameworks = [
  { value: "OWASP TOP 10", label: "OWASP Top 10" },
  { value: "NIST CSF", label: "NIST CSF" },
  { value: "ISO 27001", label: "ISO 27001" },
  { value: "PCI DSS", label: "PCI DSS" },
  { value: "HIPAA", label: "HIPAA" },
  { value: "SOC2", label: "SOC 2" },
  { value: "GDPR", label: "GDPR" },
  { value: "CIS Controls", label: "CIS Controls" },
];

// ─────────────────────────────────────────────────────────────────────────────
// Small helper components
// ─────────────────────────────────────────────────────────────────────────────

function RiskBadge({ level }: { level: string }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${
        RISK_COLOURS[level] ?? "bg-slate-500 text-white"
      }`}
    >
      {level}
    </span>
  );
}

function SeverityBadge({ level }: { level: string }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${
        SEVERITY_COLOURS[level] ?? "bg-slate-500 text-white"
      }`}
    >
      {level}
    </span>
  );
}

function RagStatusBadge({ status }: { status: RAGStatusResponse | null }) {
  if (!status) {
    return (
      <Badge variant="outline" className="gap-1 text-xs">
        <span className="h-2 w-2 rounded-full bg-slate-400 inline-block" />
        RAG Unknown
      </Badge>
    );
  }
  if (!status.qdrant_available) {
    return (
      <Badge variant="outline" className="gap-1 text-xs border-red-500 text-red-400">
        <span className="h-2 w-2 rounded-full bg-red-500 inline-block" />
        RAG Offline
      </Badge>
    );
  }
  if (status.security_knowledge_count === 0) {
    return (
      <Badge variant="outline" className="gap-1 text-xs border-yellow-500 text-yellow-400">
        <span className="h-2 w-2 rounded-full bg-yellow-400 animate-pulse inline-block" />
        RAG Warming
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="gap-1 text-xs border-green-500 text-green-400">
      <span className="h-2 w-2 rounded-full bg-green-500 inline-block" />
      RAG Active ({status.security_knowledge_count} docs)
    </Badge>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Component detail drawer
// ─────────────────────────────────────────────────────────────────────────────

function ComponentDrawer({
  analysisId,
  component,
  onClose,
}: {
  analysisId: string;
  component: ComponentSummary | null;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<ComponentDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!component) return;
    setLoading(true);
    setDetail(null);
    getComponentDetail(analysisId, component.name)
      .then(setDetail)
      .catch((e) => toast.error(`Failed to load component: ${e.message}`))
      .finally(() => setLoading(false));
  }, [analysisId, component]);

  return (
    <Dialog open={!!component} onOpenChange={() => onClose()}>
      <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-xl">
            {COMP_TYPE_ICON[detail?.comp_type ?? ""] ?? <Cpu className="h-5 w-5" />}
            {component?.name}
            {detail && (
              <Badge variant="secondary" className="ml-2 text-xs">
                {detail.comp_type}
              </Badge>
            )}
          </DialogTitle>
        </DialogHeader>

        {loading && (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        )}

        {detail && (
          <div className="space-y-5 text-sm">
            {/* Meta */}
            <div className="grid grid-cols-2 gap-3 text-muted-foreground">
              {detail.technology && (
                <div>
                  <span className="font-semibold text-foreground">Technology: </span>
                  {detail.technology}
                </div>
              )}
              {detail.trust_zone && (
                <div>
                  <span className="font-semibold text-foreground">Trust Zone: </span>
                  {detail.trust_zone}
                </div>
              )}
              {detail.data_classification && (
                <div>
                  <span className="font-semibold text-foreground">Data Class: </span>
                  {detail.data_classification}
                </div>
              )}
              {detail.rag_context_used && (
                <div className="flex items-center gap-1 text-green-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  RAG context used
                </div>
              )}
            </div>

            {detail.description && (
              <p className="text-muted-foreground">{detail.description}</p>
            )}

            {/* Assets */}
            {detail.assets.length > 0 && (
              <section>
                <h4 className="font-semibold mb-2 flex items-center gap-1">
                  <Database className="h-4 w-4" /> Assets ({detail.assets.length})
                </h4>
                <div className="space-y-1">
                  {detail.assets.map((a, i) => (
                    <div
                      key={i}
                      className="flex items-start gap-2 p-2 rounded-lg bg-muted/40"
                    >
                      <Badge variant="outline" className="text-xs shrink-0">
                        {a.type}
                      </Badge>
                      <div>
                        <span className="font-medium">{a.name}</span>
                        {a.sensitivity && (
                          <span className="ml-2 text-muted-foreground text-xs">
                            ({a.sensitivity})
                          </span>
                        )}
                        {a.description && (
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {a.description}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Attack Surfaces */}
            {detail.attack_surfaces.length > 0 && (
              <section>
                <h4 className="font-semibold mb-2 flex items-center gap-1">
                  <Globe className="h-4 w-4" /> Attack Surfaces (
                  {detail.attack_surfaces.length})
                </h4>
                <div className="space-y-1">
                  {detail.attack_surfaces.map((s, i) => (
                    <div
                      key={i}
                      className="p-2 rounded-lg bg-muted/40 flex items-start gap-2"
                    >
                      <Badge variant="outline" className="text-xs shrink-0">
                        {s.surface_type}
                      </Badge>
                      <div className="flex-1">
                        <div className="flex gap-2 flex-wrap">
                          <span className="text-xs text-muted-foreground">
                            Exposure: <span className="text-foreground">{s.exposure}</span>
                          </span>
                          <span className="text-xs text-muted-foreground">
                            Auth:{" "}
                            {s.authentication_required ? (
                              <span className="text-green-400">Required</span>
                            ) : (
                              <span className="text-red-400">None</span>
                            )}
                          </span>
                        </div>
                        {s.description && (
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {s.description}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Threats */}
            {detail.threats.length > 0 && (
              <section>
                <h4 className="font-semibold mb-2 flex items-center gap-1">
                  <AlertCircle className="h-4 w-4" /> Threats ({detail.threats.length})
                </h4>
                <div className="space-y-1">
                  {detail.threats.map((t) => (
                    <Collapsible key={t.id}>
                      <CollapsibleTrigger className="w-full flex items-center gap-2 p-2 rounded-lg bg-muted/40 hover:bg-muted/60 text-left">
                        <RiskBadge level={t.risk_level} />
                        <span className="text-xs font-medium flex-1">{t.title}</span>
                        <Badge variant="outline" className="text-xs">
                          {t.stride_category}
                        </Badge>
                        <ChevronDown className="h-3 w-3 shrink-0" />
                      </CollapsibleTrigger>
                      <CollapsibleContent className="px-3 pb-2 pt-1 text-xs text-muted-foreground space-y-1">
                        {t.description && <p>{t.description}</p>}
                        <div className="flex flex-wrap gap-3">
                          {t.cwe_id && (
                            <a
                              href={`https://cwe.mitre.org/data/definitions/${t.cwe_id.replace(
                                "CWE-",
                                ""
                              )}.html`}
                              target="_blank"
                              rel="noreferrer"
                              className="text-primary underline"
                            >
                              {t.cwe_id}
                            </a>
                          )}
                          {t.mitre_technique_id && (
                            <a
                              href={`https://attack.mitre.org/techniques/${t.mitre_technique_id}/`}
                              target="_blank"
                              rel="noreferrer"
                              className="text-primary underline"
                            >
                              {t.mitre_technique_id}
                            </a>
                          )}
                          {t.attack_vector && (
                            <span>Vector: {t.attack_vector}</span>
                          )}
                          {t.impact && <span>Impact: {t.impact}</span>}
                        </div>
                      </CollapsibleContent>
                    </Collapsible>
                  ))}
                </div>
              </section>
            )}

            {/* Design Flaws */}
            {detail.design_flaws.length > 0 && (
              <section>
                <h4 className="font-semibold mb-2">
                  ⚠️ Design Flaws ({detail.design_flaws.length})
                </h4>
                <div className="space-y-1">
                  {detail.design_flaws.map((f) => (
                    <Collapsible key={f.id}>
                      <CollapsibleTrigger className="w-full flex items-center gap-2 p-2 rounded-lg bg-muted/40 hover:bg-muted/60 text-left">
                        <SeverityBadge level={f.severity} />
                        <span className="text-xs font-medium flex-1">{f.title}</span>
                        <ChevronDown className="h-3 w-3 shrink-0" />
                      </CollapsibleTrigger>
                      <CollapsibleContent className="px-3 pb-2 pt-1 text-xs text-muted-foreground space-y-1">
                        <p>{f.description}</p>
                        {f.recommendation && (
                          <p className="text-green-400">
                            💡 {f.recommendation}
                          </p>
                        )}
                      </CollapsibleContent>
                    </Collapsible>
                  ))}
                </div>
              </section>
            )}

            {/* Security Controls */}
            {detail.security_controls.length > 0 && (
              <section>
                <h4 className="font-semibold mb-2">
                  🛡 Controls ({detail.security_controls.length})
                </h4>
                <div className="space-y-1">
                  {detail.security_controls.map((c) => (
                    <div
                      key={c.id}
                      className="p-2 rounded-lg bg-muted/40 flex items-start gap-2"
                    >
                      <Badge variant="outline" className="text-xs shrink-0">
                        {c.control_type}
                      </Badge>
                      <div>
                        <p className="font-medium text-xs">{c.title}</p>
                        <p className="text-xs text-muted-foreground">
                          Status:{" "}
                          <span
                            className={
                              c.implementation_status === "Implemented"
                                ? "text-green-400"
                                : "text-yellow-400"
                            }
                          >
                            {c.implementation_status}
                          </span>
                        </p>
                        {c.implementation_notes && (
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {c.implementation_notes}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Main page
// ─────────────────────────────────────────────────────────────────────────────

const ComponentAnalysis = () => {
  // ── AI config ──────────────────────────────────────────────────────────────
  const [serverType, setServerType] = useState<ServerType>("lmstudio");
  const [serverUrl, setServerUrl] = useState(
    () => localStorage.getItem("cw_server_url_lmstudio") ?? "http://localhost:1234"
  );
  const [models, setModels] = useState<Array<{ id: string; name: string; size?: string }>>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [apiKey, setApiKey] = useState("");

  // ── Analysis config ────────────────────────────────────────────────────────
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [domain, setDomain] = useState("general");
  const [compliance, setCompliance] = useState<string[]>([]);
  const [enableRag, setEnableRag] = useState(true);

  // ── Job / progress ─────────────────────────────────────────────────────────
  const [isRunning, setIsRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [phase, setPhase] = useState("");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // ── Results ────────────────────────────────────────────────────────────────
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<ThreatAnalysisResponse | null>(null);
  const [threats, setThreats] = useState<ThreatItem[]>([]);
  const [interactions, setInteractions] = useState<InteractionSummary[]>([]);
  const [mitigations, setMitigations] = useState<MitigationItem[]>([]);
  const [activeTab, setActiveTab] = useState("overview");

  // ── Threat filters ─────────────────────────────────────────────────────────
  const [riskFilter, setRiskFilter] = useState("all");
  const [strideFilter, setStrideFilter] = useState("all");
  const [compFilter, setCompFilter] = useState("");
  const [expandedThreatIds, setExpandedThreatIds] = useState<Set<string>>(new Set());
  const [expandedIfaceIdxs, setExpandedIfaceIdxs] = useState<Set<number>>(new Set());

  const toggleThreat = (id: string) =>
    setExpandedThreatIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });

  const toggleIface = (idx: number) =>
    setExpandedIfaceIdxs((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx); else next.add(idx);
      return next;
    });

  // ── Component drawer ───────────────────────────────────────────────────────
  const [drawerComponent, setDrawerComponent] = useState<ComponentSummary | null>(null);

  // ── History ────────────────────────────────────────────────────────────────
  const [history, setHistory] = useState<ThreatAnalysisListItem[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // ── RAG status ─────────────────────────────────────────────────────────────
  const [ragStatus, setRagStatus] = useState<RAGStatusResponse | null>(null);

  // ── Navigation state (pre-fill when arriving from ThreatModeler) ───────────
  const location = useLocation();

  // ─── model list definitions ─────────────────────────────────────────────
  const hardcodedModels: Record<string, Array<{ id: string; name: string; size: string }>> = {
    huggingface: [
      { id: "llama-3.2-1b", name: "Llama 3.2 1B", size: "~2GB" },
      { id: "llama-3.2-3b", name: "Llama 3.2 3B", size: "~6GB" },
      { id: "phi-2", name: "Microsoft Phi-2", size: "~3GB" },
    ],
    copilot: [
      { id: "openai/gpt-4o", name: "GPT-4o", size: "Cloud" },
      { id: "openai/gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
      { id: "meta/Meta-Llama-3.1-405B-Instruct", name: "Llama 3.1 405B", size: "Cloud" },
      { id: "deepseek/DeepSeek-R1", name: "DeepSeek R1", size: "Cloud" },
    ],
    openai: [
      { id: "gpt-4o", name: "GPT-4o", size: "Cloud" },
      { id: "gpt-4o-mini", name: "GPT-4o Mini", size: "Cloud" },
      { id: "o3-mini", name: "o3-mini", size: "Cloud" },
      { id: "o1", name: "o1", size: "Cloud" },
    ],
    anthropic: [
      { id: "claude-opus-4-5-20251101", name: "Claude Opus 4.5", size: "Cloud" },
      { id: "claude-sonnet-4-5-20251101", name: "Claude Sonnet 4.5", size: "Cloud" },
      { id: "claude-haiku-4-5-20251001", name: "Claude Haiku 4.5", size: "Cloud" },
    ],
    gemini: [
      { id: "gemini-2.0-flash", name: "Gemini 2.0 Flash", size: "Cloud" },
      { id: "gemini-1.5-pro", name: "Gemini 1.5 Pro", size: "Cloud" },
    ],
    azure: [
      { id: "gpt-4o", name: "GPT-4o (deployment name)", size: "Cloud" },
      { id: "gpt-35-turbo", name: "GPT-3.5 Turbo", size: "Cloud" },
    ],
    openrouter: [
      { id: "openai/gpt-4o", name: "OpenAI GPT-4o", size: "Cloud" },
      { id: "anthropic/claude-3.5-sonnet", name: "Claude 3.5 Sonnet", size: "Cloud" },
      { id: "google/gemini-2.0-flash", name: "Gemini 2.0 Flash", size: "Cloud" },
      { id: "meta-llama/llama-3.1-405b-instruct", name: "Llama 3.1 405B", size: "Cloud" },
    ],
  };

  // ── Lifecycle ──────────────────────────────────────────────────────────────

  useEffect(() => {
    fetchModels();
  }, [serverType]);

  useEffect(() => {
    const LOCAL = ["lmstudio", "ollama", "azure"];
    const DEFAULTS: Record<string, string> = {
      lmstudio: "http://localhost:1234",
      ollama: "http://localhost:11434",
      azure: "",
    };
    if (LOCAL.includes(serverType)) {
      setServerUrl(
        localStorage.getItem(`cw_server_url_${serverType}`) ?? DEFAULTS[serverType] ?? ""
      );
    } else {
      setServerUrl("");
    }
  }, [serverType]);

  useEffect(() => {
    const LOCAL = ["lmstudio", "ollama", "azure"];
    if (LOCAL.includes(serverType) && serverUrl) {
      localStorage.setItem(`cw_server_url_${serverType}`, serverUrl);
    }
  }, [serverUrl, serverType]);

  // Pre-fill settings when navigating from ThreatModeler with component_wise mode
  useEffect(() => {
    const s = location.state as null | {
      serverType?: string;
      serverUrl?: string;
      selectedModel?: string;
      apiKey?: string;
      domain?: string;
      compliance?: string[];
      file?: File;
    };
    if (!s) return;
    if (s.serverType) setServerType(s.serverType as ServerType);
    if (s.serverUrl) setServerUrl(s.serverUrl);
    if (s.selectedModel) setSelectedModel(s.selectedModel);
    if (s.apiKey) setApiKey(s.apiKey);
    if (s.domain) setDomain(s.domain);
    if (s.compliance) setCompliance(s.compliance);
    if (s.file) setSelectedFile(s.file);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadHistory();
    loadRagStatus();
  }, []);

  // Cleanup poll on unmount
  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  // ── Helpers ────────────────────────────────────────────────────────────────

  const fetchModels = async () => {
    setIsLoadingModels(true);
    try {
      if (hardcodedModels[serverType]) {
        const list = hardcodedModels[serverType];
        setModels(list);
        setSelectedModel(list[0].id);
      } else {
        const urlParam = serverUrl
          ? `?server_url=${encodeURIComponent(serverUrl)}`
          : "";
        const res = await fetch(
          `${API_BASE_URL}/api/v1/ai/models/${serverType}${urlParam}`
        );
        if (res.ok) {
          const data = await res.json();
          setModels(data.models ?? []);
          if (data.models?.length > 0) setSelectedModel(data.models[0].id);
        } else {
          toast.error(`Failed to fetch ${serverType} models`);
        }
      }
    } catch {
      toast.error(`Error connecting to ${serverType}`);
    } finally {
      setIsLoadingModels(false);
    }
  };

  const loadHistory = async () => {
    setLoadingHistory(true);
    try {
      const list = await listAnalyses({ limit: 20 });
      setHistory(list);
    } catch {
      /* silent */
    } finally {
      setLoadingHistory(false);
    }
  };

  const loadRagStatus = async () => {
    try {
      const s = await getRagStatus();
      setRagStatus(s);
    } catch {
      /* silent — RAG may be offline */
    }
  };

  const loadResultsForId = useCallback(async (id: string) => {
    setAnalysisId(id);
    // Reset filters and expanded rows for fresh analysis
    setRiskFilter("all");
    setStrideFilter("all");
    setCompFilter("");
    setExpandedThreatIds(new Set());
    setExpandedIfaceIdxs(new Set());
    try {
      const [a, t, inter, mit] = await Promise.all([
        getAnalysis(id, true),   // full=true to include report_json (external access vectors etc.)
        getThreats(id, { limit: 200 }),
        getInteractions(id),
        getMitigations(id),
      ]);
      setAnalysis(a);
      setThreats(t);
      setInteractions(inter);
      setMitigations(mit);
      setActiveTab("overview");
    } catch (e: any) {
      toast.error(`Failed to load results: ${e.message}`);
    }
  }, []);

  // ── Submit ─────────────────────────────────────────────────────────────────

  const handleRun = async () => {
    if (!selectedFile || !selectedModel) {
      toast.error("Please select a file and a model");
      return;
    }

    let architectureText = "";
    try {
      architectureText = await selectedFile.text();
    } catch {
      toast.error("Could not read the selected file");
      return;
    }

    const req: ThreatAnalysisRequest = {
      architecture_text: architectureText,
      domain,
      compliance,
      backend: serverType,
      model: selectedModel,
      api_key: apiKey || undefined,
      ollama_url: serverType === "ollama" ? serverUrl : undefined,
      lmstudio_url: serverType === "lmstudio" ? serverUrl : undefined,
      enable_rag: enableRag,
    };

    setIsRunning(true);
    setProgress(0);
    setPhase("Starting component analysis…");
    setAnalysis(null);
    setThreats([]);
    setInteractions([]);
    setMitigations([]);
    setAnalysisId(null);

    try {
      const job = await runAnalysis(req);
      setPhase(`Job created: ${job.job_id}`);
      toast.info("Analysis started — polling for results…");

      // Start polling
      pollRef.current = setInterval(async () => {
        try {
          const status = await pollJob(job.job_id);
          setProgress(status.progress ?? 0);
          setPhase(
            status.status === "running"
              ? status.message
                ? `${status.message} (${status.progress ?? 0}%)`
                : `Running… ${status.progress ?? 0}%`
              : status.status === "completed"
              ? "Completed!"
              : "Failed"
          );

          if (status.status === "completed") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setIsRunning(false);
            toast.success("Component analysis complete!");
            await loadResultsForId(job.analysis_id);
            await loadHistory();
          } else if (status.status === "failed") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setIsRunning(false);
            toast.error(`Analysis failed: ${status.error}`);
          }
        } catch {
          /* ignore transient poll errors */
        }
      }, 1500);
    } catch (e: any) {
      toast.error(`Failed to start: ${e.message}`);
      setIsRunning(false);
    }
  };

  const handleDeleteAnalysis = async (id: string) => {
    try {
      await deleteAnalysis(id);
      toast.success("Analysis deleted");
      if (analysisId === id) {
        setAnalysis(null);
        setAnalysisId(null);
        setThreats([]);
        setInteractions([]);
        setMitigations([]);
      }
      await loadHistory();
    } catch (e: any) {
      toast.error(`Delete failed: ${e.message}`);
    }
  };

  // ── Filtered threats ───────────────────────────────────────────────────────

  const filteredThreats = threats.filter((t) => {
    if (riskFilter !== "all" && t.risk_level !== riskFilter) return false;
    if (strideFilter !== "all" && t.stride_category !== strideFilter) return false;
    if (
      compFilter &&
      !t.affected_components.some((c) =>
        c.toLowerCase().includes(compFilter.toLowerCase())
      )
    )
      return false;
    return true;
  });

  const strideCategories = Array.from(
    new Set(threats.map((t) => t.stride_category).filter(Boolean))
  );

  // ── Key placeholders ───────────────────────────────────────────────────────

  function getApiKeyPlaceholder(type: ServerType): string {
    switch (type) {
      case "copilot": return "ghp_xxxx… (GitHub PAT with models:read)";
      case "openai": return "sk-…";
      case "anthropic": return "sk-ant-…";
      case "gemini": return "AIza…";
      case "azure": return "<Azure API key>";
      case "openrouter": return "sk-or-…";
      default: return "";
    }
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Render
  // ─────────────────────────────────────────────────────────────────────────

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        {/* Page title */}
        <div className="flex items-start justify-between">
          <div className="space-y-1">
            <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
              <Zap className="h-10 w-10 text-primary" />
              Component-Wise Threat Analysis
            </h1>
            <p className="text-muted-foreground text-lg">
              LangGraph pipeline · Per-component STRIDE · Interaction threats ·
              RAG-enriched · Mitigation roadmap
            </p>
          </div>
          <div className="flex flex-col items-end gap-2 pt-2">
            <RagStatusBadge status={ragStatus} />
            <Button
              variant="ghost"
              size="sm"
              className="text-xs"
              onClick={() => { loadRagStatus(); toast.info("Refreshing RAG status…"); }}
            >
              <RefreshCw className="h-3 w-3 mr-1" /> Refresh
            </Button>
          </div>
        </div>

        {ragStatus && !ragStatus.qdrant_available && (
          <Alert>
            <Info className="h-4 w-4" />
            <AlertDescription>
              Qdrant is not running — analysis will proceed without RAG enrichment.
              Start Qdrant with <code className="text-xs">docker compose up -d qdrant</code> for
              OWASP / MITRE / CWE context in results.
            </AlertDescription>
          </Alert>
        )}

        {/* Config + Upload row */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* AI Config */}
          <Card className="lg:col-span-1">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-5 w-5" />
                AI Configuration
              </CardTitle>
              <CardDescription>Choose provider and model</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label>AI Server Type</Label>
                <Select
                  value={serverType}
                  onValueChange={(v: any) => setServerType(v)}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ollama">🦙 Ollama</SelectItem>
                    <SelectItem value="lmstudio">🖥️ LMStudio</SelectItem>
                    <SelectItem value="huggingface">🤗 Hugging Face</SelectItem>
                    <SelectItem value="copilot">🤖 GitHub Copilot</SelectItem>
                    <SelectItem value="openai">🤖 OpenAI</SelectItem>
                    <SelectItem value="anthropic">🟣 Anthropic</SelectItem>
                    <SelectItem value="gemini">💎 Google Gemini</SelectItem>
                    <SelectItem value="azure">☁️ Azure OpenAI</SelectItem>
                    <SelectItem value="openrouter">🔀 OpenRouter</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {(serverType === "ollama" ||
                serverType === "lmstudio" ||
                serverType === "azure") && (
                <div className="space-y-2">
                  <Label>
                    {serverType === "azure" ? "Azure Endpoint URL" : "Server URL"}
                  </Label>
                  <Input
                    value={serverUrl}
                    onChange={(e) => setServerUrl(e.target.value)}
                    placeholder={
                      serverType === "ollama"
                        ? "http://localhost:11434"
                        : serverType === "lmstudio"
                        ? "http://localhost:1234"
                        : "https://<resource>.openai.azure.com"
                    }
                  />
                </div>
              )}

              {CLOUD_PROVIDERS.includes(serverType) && (
                <div className="space-y-2">
                  <Label>🔑 API Key</Label>
                  <Input
                    type="password"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder={getApiKeyPlaceholder(serverType)}
                  />
                </div>
              )}

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>AI Model</Label>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={fetchModels}
                    disabled={isLoadingModels}
                  >
                    {isLoadingModels ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      "🔄"
                    )}
                  </Button>
                </div>
                <Select
                  value={selectedModel}
                  onValueChange={setSelectedModel}
                  disabled={models.length === 0}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select model…" />
                  </SelectTrigger>
                  <SelectContent>
                    {models.map((m) => (
                      <SelectItem key={m.id} value={m.id}>
                        {m.name} {m.size && `(${m.size})`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {models.length > 0 && (
                <Alert>
                  <CheckCircle2 className="h-4 w-4" />
                  <AlertDescription>
                    {models.length} model{models.length > 1 ? "s" : ""} available
                  </AlertDescription>
                </Alert>
              )}
            </CardContent>
          </Card>

          {/* Analysis config + file upload */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Upload className="h-5 w-5" />
                Analysis Configuration
              </CardTitle>
              <CardDescription>
                Upload an architecture file and set analysis scope
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <Tabs defaultValue="upload">
                <TabsList className="grid w-full grid-cols-3">
                  <TabsTrigger value="upload">📁 File</TabsTrigger>
                  <TabsTrigger value="config">⚙️ Domain</TabsTrigger>
                  <TabsTrigger value="compliance">🔒 Compliance</TabsTrigger>
                </TabsList>

                <TabsContent value="upload" className="space-y-3 pt-3">
                  <Label>Architecture Document</Label>
                  <div className="flex items-center gap-3">
                    <Input
                      type="file"
                      accept=".md,.txt,.yaml,.yml,.drawio,.xml"
                      onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                      className="cursor-pointer"
                    />
                    {selectedFile && (
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => setSelectedFile(null)}
                      >
                        ✕
                      </Button>
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Supported: MD, TXT, YAML, DrawIO, XML
                  </p>
                  {selectedFile && (
                    <Alert>
                      <CheckCircle2 className="h-4 w-4" />
                      <AlertDescription>
                        {selectedFile.name} (
                        {(selectedFile.size / 1024).toFixed(1)} KB)
                      </AlertDescription>
                    </Alert>
                  )}
                </TabsContent>

                <TabsContent value="config" className="space-y-3 pt-3">
                  <div className="space-y-2">
                    <Label>Application Domain</Label>
                    <Select value={domain} onValueChange={setDomain}>
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {domains.map((d) => (
                          <SelectItem key={d.value} value={d.value}>
                            {d.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="flex items-center gap-2">
                    <Checkbox
                      id="enable-rag"
                      checked={enableRag}
                      onCheckedChange={(c) => setEnableRag(Boolean(c))}
                    />
                    <label htmlFor="enable-rag" className="text-sm cursor-pointer">
                      Enable RAG enrichment (OWASP / MITRE / CWE / NIST)
                    </label>
                  </div>
                </TabsContent>

                <TabsContent value="compliance" className="pt-3">
                  <div className="grid grid-cols-2 gap-2 max-h-48 overflow-y-auto p-2 border rounded-lg">
                    {complianceFrameworks.map((f) => (
                      <div key={f.value} className="flex items-center gap-2">
                        <Checkbox
                          id={`comp-${f.value}`}
                          checked={compliance.includes(f.value)}
                          onCheckedChange={(c) =>
                            setCompliance((prev) =>
                              c
                                ? [...prev, f.value]
                                : prev.filter((x) => x !== f.value)
                            )
                          }
                        />
                        <label
                          htmlFor={`comp-${f.value}`}
                          className="text-sm cursor-pointer"
                        >
                          {f.label}
                        </label>
                      </div>
                    ))}
                  </div>
                  {compliance.length > 0 && (
                    <p className="text-xs text-muted-foreground mt-2">
                      Selected: {compliance.join(", ")}
                    </p>
                  )}
                </TabsContent>
              </Tabs>

              {/* Run button */}
              <Button
                onClick={handleRun}
                disabled={!selectedFile || !selectedModel || isRunning}
                className="w-full"
                size="lg"
              >
                {isRunning ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Analyzing…
                  </>
                ) : (
                  <>
                    <Zap className="mr-2 h-4 w-4" />
                    Run Component Analysis
                  </>
                )}
              </Button>

              {/* Progress */}
              {isRunning && (
                <div className="space-y-1">
                  <Progress value={progress} className="h-2" />
                  <p className="text-xs text-muted-foreground flex items-center gap-1">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    {phase}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* ─── Results ──────────────────────────────────────────────────── */}
        {analysis && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-5 w-5 text-primary" />
                Analysis Results
                <Badge variant="outline" className="ml-2 text-xs">
                  {analysis.status}
                </Badge>
                {analysis.rag_enabled && (
                  <Badge variant="outline" className="text-xs text-green-400 border-green-400">
                    RAG ✓
                  </Badge>
                )}
              </CardTitle>
              {analysis.domain && (
                <CardDescription>
                  Domain: {analysis.domain}
                  {analysis.compliance.length > 0 &&
                    ` · Compliance: ${analysis.compliance.join(", ")}`}
                </CardDescription>
              )}
            </CardHeader>
            <CardContent>
              <Tabs value={activeTab} onValueChange={setActiveTab}>
                <TabsList className="grid w-full grid-cols-5">
                  <TabsTrigger value="overview">📊 Overview</TabsTrigger>
                  <TabsTrigger value="components">
                    🧩 Components ({analysis.components.length})
                  </TabsTrigger>
                  <TabsTrigger value="threats">
                    ⚠️ Threats ({threats.length})
                  </TabsTrigger>
                  <TabsTrigger value="interactions">
                    🔗 Interactions ({interactions.length})
                  </TabsTrigger>
                  <TabsTrigger value="mitigations">
                    🛡 Mitigations ({mitigations.length})
                  </TabsTrigger>
                </TabsList>

                {/* ── Overview ─────────────────────────────────────────── */}
                <TabsContent value="overview" className="space-y-5 pt-4">
                  {/* Summary stat cards */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {[
                      {
                        label: "Components",
                        value: analysis.total_components,
                        colour: "text-blue-400",
                      },
                      {
                        label: "Total Threats",
                        value: analysis.summary.total_threats,
                        colour: "text-orange-400",
                      },
                      {
                        label: "Design Flaws",
                        value: analysis.summary.design_flaw_count,
                        colour: "text-red-400",
                      },
                      {
                        label: "Missing Controls",
                        value: analysis.summary.missing_controls_count,
                        colour: "text-yellow-400",
                      },
                    ].map((s) => (
                      <Card key={s.label} className="text-center p-4">
                        <p className={`text-3xl font-bold ${s.colour}`}>{s.value}</p>
                        <p className="text-xs text-muted-foreground mt-1">{s.label}</p>
                      </Card>
                    ))}
                  </div>

                  {/* Risk breakdown */}
                  {Object.keys(analysis.summary.by_risk_level).length > 0 && (
                    <div className="space-y-2">
                      <h4 className="font-semibold text-sm">Threats by Risk Level</h4>
                      {(["Critical", "High", "Medium", "Low"] as const).map((lvl) => {
                        const count = analysis.summary.by_risk_level[lvl] ?? 0;
                        const total = analysis.summary.total_threats || 1;
                        return (
                          <div key={lvl} className="flex items-center gap-3">
                            <span className="w-16 text-xs">
                              <RiskBadge level={lvl} />
                            </span>
                            <Progress
                              value={(count / total) * 100}
                              className="h-2 flex-1"
                            />
                            <span className="text-xs w-6 text-right">{count}</span>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* STRIDE breakdown */}
                  {Object.keys(analysis.summary.by_stride_category).length > 0 && (
                    <div className="space-y-2">
                      <h4 className="font-semibold text-sm">STRIDE Category Breakdown</h4>
                      <div className="flex flex-wrap gap-2">
                        {Object.entries(analysis.summary.by_stride_category).map(
                          ([cat, count]) => (
                            <Badge key={cat} variant="secondary">
                              {cat}: {String(count)}
                            </Badge>
                          )
                        )}
                      </div>
                    </div>
                  )}

                  {/* Top risky components */}
                  {analysis.summary.top_components_by_risk.length > 0 && (
                    <div className="space-y-1">
                      <h4 className="font-semibold text-sm">
                        Highest-Risk Components
                      </h4>
                      <ol className="list-decimal list-inside space-y-0.5 text-sm text-muted-foreground">
                        {analysis.summary.top_components_by_risk.map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ol>
                    </div>
                  )}

                  {analysis.errors.length > 0 && (
                    <Alert>
                      <AlertCircle className="h-4 w-4" />
                      <AlertDescription>
                        <strong>Warnings:</strong>
                        <ul className="list-disc list-inside mt-1 text-xs text-muted-foreground">
                          {analysis.errors.map((e, i) => (
                            <li key={i}>{e}</li>
                          ))}
                        </ul>
                      </AlertDescription>
                    </Alert>
                  )}
                </TabsContent>

                {/* ── Components ──────────────────────────────────────── */}
                <TabsContent value="components" className="pt-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                    {analysis.components.map((c) => (
                      <Card
                        key={c.name}
                        className="cursor-pointer hover:border-primary/50 transition-colors"
                        onClick={() => setDrawerComponent(c)}
                      >
                        <CardHeader className="pb-2">
                          <CardTitle className="text-sm flex items-center gap-2">
                            {COMP_TYPE_ICON[c.comp_type] ?? (
                              <Cpu className="h-4 w-4" />
                            )}
                            {c.name}
                            <Badge
                              variant="secondary"
                              className="ml-auto text-xs"
                            >
                              {c.comp_type}
                            </Badge>
                          </CardTitle>
                          {c.trust_zone && (
                            <CardDescription className="text-xs">
                              Zone: {c.trust_zone}
                            </CardDescription>
                          )}
                        </CardHeader>
                        <CardContent className="pt-0">
                          <div className="grid grid-cols-3 gap-2 text-center text-xs">
                            <div>
                              <p className="text-lg font-bold text-orange-400">
                                {c.threat_count}
                              </p>
                              <p className="text-muted-foreground">Threats</p>
                            </div>
                            <div>
                              <p className="text-lg font-bold text-red-400">
                                {c.flaw_count}
                              </p>
                              <p className="text-muted-foreground">Flaws</p>
                            </div>
                            <div>
                              <p className="text-lg font-bold text-green-400">
                                {c.control_count}
                              </p>
                              <p className="text-muted-foreground">Controls</p>
                            </div>
                          </div>
                          <p className="text-xs text-primary mt-2 flex items-center gap-1">
                            <ChevronRight className="h-3 w-3" />
                            Click for full detail
                          </p>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </TabsContent>

                {/* ── Threats ─────────────────────────────────────────── */}
                <TabsContent value="threats" className="pt-4 space-y-3">
                  {/* Filters */}
                  <div className="flex flex-wrap gap-3 items-end">
                    <div className="space-y-1">
                      <Label className="text-xs">Risk</Label>
                      <Select value={riskFilter} onValueChange={setRiskFilter}>
                        <SelectTrigger className="h-8 w-36">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="all">All</SelectItem>
                          {["Critical", "High", "Medium", "Low"].map((r) => (
                            <SelectItem key={r} value={r}>
                              {r}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">STRIDE</Label>
                      <Select
                        value={strideFilter}
                        onValueChange={setStrideFilter}
                      >
                        <SelectTrigger className="h-8 w-44">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="all">All</SelectItem>
                          {strideCategories.map((s) => (
                            <SelectItem key={s} value={s}>
                              {s}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Component</Label>
                      <Input
                        className="h-8 w-44"
                        placeholder="filter…"
                        value={compFilter}
                        onChange={(e) => setCompFilter(e.target.value)}
                      />
                    </div>
                    <span className="text-xs text-muted-foreground pb-1">
                      {filteredThreats.length} / {threats.length}
                    </span>
                  </div>

                  <div className="rounded-lg border overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-24">Risk</TableHead>
                          <TableHead>Title</TableHead>
                          <TableHead className="w-32">STRIDE</TableHead>
                          <TableHead>Affected</TableHead>
                          <TableHead className="w-28">CWE / MITRE</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {filteredThreats.map((t) => (
                          <>
                            <TableRow
                              key={t.id}
                              className="cursor-pointer hover:bg-muted/40"
                              onClick={() => toggleThreat(t.id)}
                            >
                              <TableCell>
                                <RiskBadge level={t.risk_level} />
                              </TableCell>
                              <TableCell className="font-medium text-sm">
                                {t.title}
                              </TableCell>
                              <TableCell>
                                <Badge variant="outline" className="text-xs">
                                  {t.stride_category}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-xs text-muted-foreground">
                                {t.affected_components.join(", ")}
                              </TableCell>
                              <TableCell className="text-xs space-x-1">
                                {t.cwe_id && (
                                  <a
                                    href={`https://cwe.mitre.org/data/definitions/${t.cwe_id.replace("CWE-", "")}.html`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-primary underline"
                                    onClick={(e) => e.stopPropagation()}
                                  >
                                    {t.cwe_id}
                                  </a>
                                )}
                                {t.mitre_technique_id && (
                                  <a
                                    href={`https://attack.mitre.org/techniques/${t.mitre_technique_id}/`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-primary underline"
                                    onClick={(e) => e.stopPropagation()}
                                  >
                                    {t.mitre_technique_id}
                                  </a>
                                )}
                              </TableCell>
                            </TableRow>
                            {expandedThreatIds.has(t.id) && (
                              <TableRow key={`${t.id}-detail`} className="bg-muted/20">
                                <TableCell colSpan={5} className="py-3 px-4">
                                  <div className="text-xs text-muted-foreground space-y-1">
                                    {t.description && <p>{t.description}</p>}
                                    <div className="flex gap-4 flex-wrap">
                                      {t.attack_vector && (
                                        <span>
                                          <strong>Vector:</strong> {t.attack_vector}
                                        </span>
                                      )}
                                      {t.impact && (
                                        <span>
                                          <strong>Impact:</strong> {t.impact}
                                        </span>
                                      )}
                                      {t.likelihood && (
                                        <span>
                                          <strong>Likelihood:</strong> {t.likelihood}
                                        </span>
                                      )}
                                    </div>
                                  </div>
                                </TableCell>
                              </TableRow>
                            )}
                          </>
                        ))}
                        {filteredThreats.length === 0 && (
                          <TableRow>
                            <TableCell
                              colSpan={5}
                              className="text-center text-sm text-muted-foreground py-8"
                            >
                              No threats match the current filters
                            </TableCell>
                          </TableRow>
                        )}
                      </TableBody>
                    </Table>
                  </div>
                </TabsContent>

                {/* ── Interfaces (External Access Vectors) ─────────────── */}
                <TabsContent value="interfaces" className="pt-4 space-y-3">
                  <p className="text-xs text-muted-foreground">
                    Physical and logical interfaces that expose this system to the outside world —
                    network ports, wireless radios, industrial buses, APIs, and cloud/payment integrations.
                    Distinct from the Interactions tab which shows internal component-to-component data flows.
                  </p>
                  {(() => {
                    const vectors = ((analysis?.report_json?.parsed_architecture as any)?.external_access_vectors ?? []) as {
                      component: string; interface_type: string; protocol: string;
                      port?: number | null; direction: string; authenticated: boolean;
                      encrypted: boolean; exposed_to: string; description: string;
                    }[];
                    if (vectors.length === 0) return (
                      <div className="rounded-md border border-muted p-6 text-center">
                        <Wifi className="h-8 w-8 mx-auto mb-2 text-muted-foreground" />
                        <p className="text-sm text-muted-foreground">No external access vectors extracted for this analysis.</p>
                        <p className="text-xs text-muted-foreground mt-1">Re-run the analysis to populate this section (available from pipeline v2+).</p>
                      </div>
                    );
                    return (
                      <div className="rounded-lg border overflow-x-auto">
                        <Table>
                          <TableHeader>
                            <TableRow>
                              <TableHead>Component</TableHead>
                              <TableHead className="w-36">Interface Type</TableHead>
                              <TableHead className="w-28">Protocol</TableHead>
                              <TableHead className="w-16">Port</TableHead>
                              <TableHead className="w-24">Direction</TableHead>
                              <TableHead className="w-20">Auth</TableHead>
                              <TableHead className="w-20">Encrypted</TableHead>
                              <TableHead className="w-36">Exposed To</TableHead>
                              <TableHead>Description</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {vectors.map((v, idx) => (
                              <TableRow key={idx}>
                                <TableCell className="font-medium text-sm">{v.component}</TableCell>
                                <TableCell><Badge variant="outline" className="text-xs">{v.interface_type}</Badge></TableCell>
                                <TableCell className="text-xs">{v.protocol || "—"}</TableCell>
                                <TableCell className="text-xs">{v.port ?? "—"}</TableCell>
                                <TableCell className="text-xs">{v.direction}</TableCell>
                                <TableCell>
                                  {v.authenticated
                                    ? <span className="flex items-center gap-1 text-green-400 text-xs"><Lock className="h-3 w-3" /> Yes</span>
                                    : <span className="flex items-center gap-1 text-red-400 text-xs"><Unlock className="h-3 w-3" /> No</span>}
                                </TableCell>
                                <TableCell>
                                  {v.encrypted
                                    ? <span className="flex items-center gap-1 text-green-400 text-xs"><Lock className="h-3 w-3" /> Yes</span>
                                    : <span className="flex items-center gap-1 text-red-400 text-xs"><Unlock className="h-3 w-3" /> No</span>}
                                </TableCell>
                                <TableCell>
                                  <Badge variant="secondary" className={`text-xs ${
                                    v.exposed_to === "Internet" ? "bg-red-500/20 text-red-400" :
                                    v.exposed_to === "Cloud" ? "bg-orange-500/20 text-orange-400" :
                                    v.exposed_to === "Partner-Network" ? "bg-yellow-500/20 text-yellow-400" : ""
                                  }`}>{v.exposed_to}</Badge>
                                </TableCell>
                                <TableCell className="text-xs text-muted-foreground max-w-[240px]">{v.description}</TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    );
                  })()}
                </TabsContent>

                {/* ── Interactions ─────────────────────────────────────── */}
                <TabsContent value="interactions" className="pt-4">
                  <div className="rounded-lg border overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Source</TableHead>
                          <TableHead>Target</TableHead>
                          <TableHead className="w-28">Protocol</TableHead>
                          <TableHead className="w-24">Encrypted</TableHead>
                          <TableHead className="w-32">Trust Boundary</TableHead>
                          <TableHead className="w-24">Threats</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {interactions.map((iface, idx) => (
                          <>
                            <TableRow
                              key={idx}
                              className="cursor-pointer hover:bg-muted/40"
                              onClick={() => toggleIface(idx)}
                            >
                              <TableCell className="font-medium text-sm">
                                {iface.source_component}
                              </TableCell>
                              <TableCell className="text-sm">
                                <span className="flex items-center gap-1">
                                  <ArrowRight className="h-3 w-3 text-muted-foreground" />
                                  {iface.target_component}
                                </span>
                              </TableCell>
                              <TableCell className="text-xs">
                                {iface.protocol || "—"}
                              </TableCell>
                              <TableCell>
                                {iface.encryption ? (
                                  <span className="flex items-center gap-1 text-green-400 text-xs">
                                    <Lock className="h-3 w-3" /> Yes
                                  </span>
                                ) : (
                                  <span className="flex items-center gap-1 text-red-400 text-xs">
                                    <Unlock className="h-3 w-3" /> No
                                  </span>
                                )}
                              </TableCell>
                              <TableCell>
                                {iface.trust_boundary_crossed ? (
                                  <Badge className="bg-orange-500 text-white text-xs">
                                    ⚠ Crossed
                                  </Badge>
                                ) : (
                                  <span className="text-xs text-muted-foreground">
                                    Same zone
                                  </span>
                                )}
                              </TableCell>
                              <TableCell>
                                <span
                                  className={
                                    iface.threat_count > 0
                                      ? "text-orange-400 font-semibold"
                                      : "text-muted-foreground"
                                  }
                                >
                                  {iface.threat_count}
                                </span>
                              </TableCell>
                            </TableRow>
                            {expandedIfaceIdxs.has(idx) && (iface.threats.length > 0 || iface.design_flaws.length > 0) && (
                              <TableRow key={`iface-${idx}-detail`} className="bg-muted/20">
                                <TableCell colSpan={6} className="py-3 px-4 space-y-2">
                                  {iface.threats.length > 0 && (
                                    <div>
                                      <p className="text-xs font-semibold mb-1">Threats:</p>
                                      <div className="space-y-0.5">
                                        {iface.threats.map((t) => (
                                          <div key={t.id} className="flex items-center gap-2 text-xs">
                                            <RiskBadge level={t.risk_level} />
                                            <span>{t.title}</span>
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                                  {iface.design_flaws.length > 0 && (
                                    <div>
                                      <p className="text-xs font-semibold mb-1">Design Flaws:</p>
                                      <div className="space-y-0.5">
                                        {iface.design_flaws.map((f) => (
                                          <div key={f.id} className="flex items-center gap-2 text-xs">
                                            <SeverityBadge level={f.severity} />
                                            <span>{f.title}</span>
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                                </TableCell>
                              </TableRow>
                            )}
                          </>
                        ))}
                        {interactions.length === 0 && (
                          <TableRow>
                            <TableCell
                              colSpan={6}
                              className="text-center text-sm text-muted-foreground py-8"
                            >
                              No interactions recorded
                            </TableCell>
                          </TableRow>
                        )}
                      </TableBody>
                    </Table>
                  </div>
                </TabsContent>

                {/* ── Mitigations ──────────────────────────────────────── */}
                <TabsContent value="mitigations" className="pt-4 space-y-3">
                  {mitigations.length === 0 ? (
                    <p className="text-sm text-muted-foreground py-8 text-center">
                      No mitigations available
                    </p>
                  ) : (
                    mitigations.map((m, idx) => (
                      <Card key={idx} className="p-4">
                        <div className="flex items-start gap-3">
                          <div className="shrink-0 flex flex-col items-center gap-1">
                            <span className="text-2xl font-bold text-primary">
                              P{m.priority}
                            </span>
                            <span
                              className={`text-xs px-1.5 py-0.5 rounded font-semibold ${
                                EFFORT_COLOURS[m.effort] ??
                                "bg-slate-500 text-white"
                              }`}
                            >
                              {m.effort}
                            </span>
                          </div>
                          <div className="flex-1 space-y-1">
                            <p className="font-semibold text-sm">{m.title}</p>
                            {m.description && (
                              <p className="text-xs text-muted-foreground">
                                {m.description}
                              </p>
                            )}
                            {m.residual_risk && (
                              <p className="text-xs flex items-center gap-1">
                                <span className="text-muted-foreground">
                                  Residual risk after mitigation:
                                </span>
                                <RiskBadge level={m.residual_risk} />
                              </p>
                            )}
                            <div className="flex gap-2 text-xs text-muted-foreground flex-wrap">
                              {m.threat_id && (
                                <span>Threat: {m.threat_id}</span>
                              )}
                              {m.control_id && (
                                <span>Control: {m.control_id}</span>
                              )}
                            </div>
                          </div>
                        </div>
                      </Card>
                    ))
                  )}
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>
        )}

        {/* ─── Past Analyses ────────────────────────────────────────── */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Past Analyses</CardTitle>
              <Button
                variant="ghost"
                size="sm"
                onClick={loadHistory}
                disabled={loadingHistory}
              >
                {loadingHistory ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <RefreshCw className="h-4 w-4" />
                )}
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {history.length === 0 ? (
              <p className="text-sm text-muted-foreground py-4 text-center">
                No analyses yet
              </p>
            ) : (
              <div className="rounded-lg border overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Domain</TableHead>
                      <TableHead>Model</TableHead>
                      <TableHead className="w-24 text-center">Components</TableHead>
                      <TableHead className="w-24 text-center">Threats</TableHead>
                      <TableHead className="w-24 text-center">RAG</TableHead>
                      <TableHead className="w-16"></TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {history.map((h) => (
                      <TableRow
                        key={h.id}
                        className={`cursor-pointer hover:bg-muted/40 ${
                          analysisId === h.id ? "bg-primary/10" : ""
                        }`}
                        onClick={() => {
                          if (h.status === "completed") {
                            loadResultsForId(h.id);
                          }
                        }}
                      >
                        <TableCell className="text-xs">
                          {h.db_created_at
                            ? new Date(h.db_created_at).toLocaleString()
                            : h.created_at ?? "—"}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              h.status === "completed"
                                ? "default"
                                : h.status === "failed"
                                ? "destructive"
                                : "secondary"
                            }
                            className="text-xs"
                          >
                            {h.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-xs">{h.domain ?? "—"}</TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {h.model ?? "—"}
                        </TableCell>
                        <TableCell className="text-center text-sm">
                          {h.total_components}
                        </TableCell>
                        <TableCell className="text-center text-sm">
                          {h.total_threats}
                        </TableCell>
                        <TableCell className="text-center">
                          {h.rag_enabled ? (
                            <span className="text-green-400 text-xs">✓</span>
                          ) : (
                            <span className="text-muted-foreground text-xs">—</span>
                          )}
                        </TableCell>
                        <TableCell>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-muted-foreground hover:text-destructive"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleDeleteAnalysis(h.id);
                            }}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </main>

      {/* Component detail drawer */}
      {analysis && (
        <ComponentDrawer
          analysisId={analysis.id}
          component={drawerComponent}
          onClose={() => setDrawerComponent(null)}
        />
      )}
    </div>
  );
};

export default ComponentAnalysis;
