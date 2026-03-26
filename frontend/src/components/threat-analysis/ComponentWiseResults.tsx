/**
 * ComponentWiseResults.tsx
 *
 * Reusable results panel for component-wise STRIDE threat analysis.
 * Extracted from ComponentAnalysis.tsx so it can be embedded inline
 * in ThreatModeler when `analysisMode === "component_wise"`.
 *
 * Props receive all structured data; the parent handles fetching & polling.
 */

import { useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Shield, AlertCircle, ChevronRight, Lock, Unlock, ArrowRight, Database, Cpu, Globe, Server, Wifi,
} from "lucide-react";
import ComponentDrawer from "./ComponentDrawer";
import type {
  ThreatAnalysisResponse,
  ComponentSummary,
  ThreatItem,
  InteractionSummary,
  MitigationItem,
} from "@/lib/threat-analysis-api";
import { RISK_COLOURS, EFFORT_COLOURS, SEVERITY_COLOURS } from "@/lib/component-wise-utils";

// ─── Icon map ────────────────────────────────────────────────────────────────

const COMP_TYPE_ICON: Record<string, React.ReactNode> = {
  service: <Cpu className="h-4 w-4" />,
  database: <Database className="h-4 w-4" />,
  api: <Globe className="h-4 w-4" />,
  frontend: <Globe className="h-4 w-4" />,
  infrastructure: <Server className="h-4 w-4" />,
};

function RiskBadge({ level }: { level: string }) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${RISK_COLOURS[level] ?? "bg-slate-500 text-white"}`}>
      {level}
    </span>
  );
}

function SeverityBadge({ level }: { level: string }) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${SEVERITY_COLOURS[level] ?? "bg-slate-500 text-white"}`}>
      {level}
    </span>
  );
}

// ─── Props ───────────────────────────────────────────────────────────────────

export interface ComponentWiseResultsProps {
  analysis: ThreatAnalysisResponse;
  threats: ThreatItem[];
  interactions: InteractionSummary[];
  mitigations: MitigationItem[];
}

// ─── Component ───────────────────────────────────────────────────────────────

export default function ComponentWiseResults({
  analysis,
  threats,
  interactions,
  mitigations,
}: ComponentWiseResultsProps) {
  const [activeTab, setActiveTab] = useState("overview");
  const [riskFilter, setRiskFilter] = useState("all");
  const [strideFilter, setStrideFilter] = useState("all");
  const [compFilter, setCompFilter] = useState("");
  const [expandedThreatIds, setExpandedThreatIds] = useState<Set<string>>(new Set());
  const [expandedIfaceIdxs, setExpandedIfaceIdxs] = useState<Set<number>>(new Set());
  const [drawerComponent, setDrawerComponent] = useState<ComponentSummary | null>(null);

  // External access vectors from report_json
  type ExternalVector = {
    component: string;
    interface_type: string;
    protocol: string;
    port?: number | null;
    direction: string;
    authenticated: boolean;
    encrypted: boolean;
    exposed_to: string;
    description: string;
  };
  const parsedArch = analysis.report_json?.parsed_architecture as Record<string, unknown> | undefined;
  const externalVectors = (parsedArch?.external_access_vectors ?? []) as ExternalVector[];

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

  // Filtered threats
  const filteredThreats = threats.filter((t) => {
    if (riskFilter !== "all" && t.risk_level !== riskFilter) return false;
    if (strideFilter !== "all" && t.stride_category !== strideFilter) return false;
    if (compFilter && !t.affected_components.some((c) => c.toLowerCase().includes(compFilter.toLowerCase()))) return false;
    return true;
  });

  const strideCategories = Array.from(new Set(threats.map((t) => t.stride_category).filter(Boolean)));

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-primary" />
            Component-Wise Analysis Results
            <Badge variant="outline" className="ml-2 text-xs">{analysis.status}</Badge>
            {analysis.rag_enabled && (
              <Badge variant="outline" className="text-xs text-green-400 border-green-400">RAG ✓</Badge>
            )}
          </CardTitle>
          {analysis.domain && (
            <CardDescription>
              Domain: {analysis.domain}
              {analysis.compliance.length > 0 && ` · Compliance: ${analysis.compliance.join(", ")}`}
            </CardDescription>
          )}
        </CardHeader>
        <CardContent>
          <Tabs value={activeTab} onValueChange={setActiveTab}>
            <TabsList className="grid w-full grid-cols-6">
              <TabsTrigger value="overview">📊 Overview</TabsTrigger>
              <TabsTrigger value="components">🧩 Components ({analysis.components.length})</TabsTrigger>
              <TabsTrigger value="threats">⚠️ Threats ({threats.length})</TabsTrigger>
              <TabsTrigger value="interfaces">🌐 Interfaces ({externalVectors.length})</TabsTrigger>
              <TabsTrigger value="interactions">🔗 Interactions ({interactions.length})</TabsTrigger>
              <TabsTrigger value="mitigations">🛡 Mitigations ({mitigations.length})</TabsTrigger>
            </TabsList>

            {/* ── Overview ─────────────────────────────────────────── */}
            <TabsContent value="overview" className="space-y-5 pt-4">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                  { label: "Components", value: analysis.total_components, colour: "text-blue-400" },
                  { label: "Total Threats", value: analysis.summary.total_threats, colour: "text-orange-400" },
                  { label: "Design Flaws", value: analysis.summary.design_flaw_count, colour: "text-red-400" },
                  { label: "Missing Controls", value: analysis.summary.missing_controls_count, colour: "text-yellow-400" },
                ].map((s) => (
                  <Card key={s.label} className="text-center p-4">
                    <p className={`text-3xl font-bold ${s.colour}`}>{s.value}</p>
                    <p className="text-xs text-muted-foreground mt-1">{s.label}</p>
                  </Card>
                ))}
              </div>

              {Object.keys(analysis.summary.by_risk_level).length > 0 && (
                <div className="space-y-2">
                  <h4 className="font-semibold text-sm">Threats by Risk Level</h4>
                  {(["Critical", "High", "Medium", "Low"] as const).map((lvl) => {
                    const count = analysis.summary.by_risk_level[lvl] ?? 0;
                    const total = analysis.summary.total_threats || 1;
                    return (
                      <div key={lvl} className="flex items-center gap-3">
                        <span className="w-16 text-xs"><RiskBadge level={lvl} /></span>
                        <Progress value={(count / total) * 100} className="h-2 flex-1" />
                        <span className="text-xs w-6 text-right">{count}</span>
                      </div>
                    );
                  })}
                </div>
              )}

              {Object.keys(analysis.summary.by_stride_category).length > 0 && (
                <div className="space-y-2">
                  <h4 className="font-semibold text-sm">STRIDE Category Breakdown</h4>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(analysis.summary.by_stride_category).map(([cat, count]) => (
                      <Badge key={cat} variant="secondary">{cat}: {String(count)}</Badge>
                    ))}
                  </div>
                </div>
              )}

              {analysis.summary.top_components_by_risk.length > 0 && (
                <div className="space-y-1">
                  <h4 className="font-semibold text-sm">Highest-Risk Components</h4>
                  <ol className="list-decimal list-inside space-y-0.5 text-sm text-muted-foreground">
                    {analysis.summary.top_components_by_risk.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ol>
                </div>
              )}

              {analysis.errors.length > 0 && (
                <div className="rounded-md border border-yellow-500/30 bg-yellow-500/10 p-3">
                  <p className="text-sm font-semibold mb-1">⚠️ Warnings</p>
                  <ul className="list-disc list-inside text-xs text-muted-foreground">
                    {analysis.errors.map((e, i) => <li key={i}>{e}</li>)}
                  </ul>
                </div>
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
                        {COMP_TYPE_ICON[c.comp_type] ?? <Cpu className="h-4 w-4" />}
                        {c.name}
                        <Badge variant="secondary" className="ml-auto text-xs">{c.comp_type}</Badge>
                      </CardTitle>
                      {c.trust_zone && (
                        <CardDescription className="text-xs">Zone: {c.trust_zone}</CardDescription>
                      )}
                    </CardHeader>
                    <CardContent className="pt-0">
                      <div className="grid grid-cols-3 gap-2 text-center text-xs">
                        <div>
                          <p className="text-lg font-bold text-orange-400">{c.threat_count}</p>
                          <p className="text-muted-foreground">Threats</p>
                        </div>
                        <div>
                          <p className="text-lg font-bold text-red-400">{c.flaw_count}</p>
                          <p className="text-muted-foreground">Flaws</p>
                        </div>
                        <div>
                          <p className="text-lg font-bold text-green-400">{c.control_count}</p>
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
              <div className="flex flex-wrap gap-3 items-end">
                <div className="space-y-1">
                  <Label className="text-xs">Risk</Label>
                  <Select value={riskFilter} onValueChange={setRiskFilter}>
                    <SelectTrigger className="h-8 w-36"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All</SelectItem>
                      {["Critical", "High", "Medium", "Low"].map((r) => (
                        <SelectItem key={r} value={r}>{r}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">STRIDE</Label>
                  <Select value={strideFilter} onValueChange={setStrideFilter}>
                    <SelectTrigger className="h-8 w-44"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All</SelectItem>
                      {strideCategories.map((s) => (
                        <SelectItem key={s} value={s}>{s}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Component</Label>
                  <Input className="h-8 w-44" placeholder="filter…" value={compFilter} onChange={(e) => setCompFilter(e.target.value)} />
                </div>
                <span className="text-xs text-muted-foreground pb-1">{filteredThreats.length} / {threats.length}</span>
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
                          <TableCell><RiskBadge level={t.risk_level} /></TableCell>
                          <TableCell className="font-medium text-sm">{t.title}</TableCell>
                          <TableCell><Badge variant="outline" className="text-xs">{t.stride_category}</Badge></TableCell>
                          <TableCell className="text-xs text-muted-foreground">{t.affected_components.join(", ")}</TableCell>
                          <TableCell className="text-xs space-x-1">
                            {t.cwe_id && (
                              <a href={`https://cwe.mitre.org/data/definitions/${t.cwe_id.replace("CWE-", "")}.html`} target="_blank" rel="noreferrer" className="text-primary underline" onClick={(e) => e.stopPropagation()}>{t.cwe_id}</a>
                            )}
                            {t.mitre_technique_id && (
                              <a href={`https://attack.mitre.org/techniques/${t.mitre_technique_id}/`} target="_blank" rel="noreferrer" className="text-primary underline" onClick={(e) => e.stopPropagation()}>{t.mitre_technique_id}</a>
                            )}
                          </TableCell>
                        </TableRow>
                        {expandedThreatIds.has(t.id) && (
                          <TableRow key={`${t.id}-detail`} className="bg-muted/20">
                            <TableCell colSpan={5} className="py-3 px-4">
                              <div className="text-xs text-muted-foreground space-y-1">
                                {t.description && <p>{t.description}</p>}
                                <div className="flex gap-4 flex-wrap">
                                  {t.attack_vector && <span><strong>Vector:</strong> {t.attack_vector}</span>}
                                  {t.impact && <span><strong>Impact:</strong> {t.impact}</span>}
                                  {t.likelihood && <span><strong>Likelihood:</strong> {t.likelihood}</span>}
                                </div>
                              </div>
                            </TableCell>
                          </TableRow>
                        )}
                      </>
                    ))}
                    {filteredThreats.length === 0 && (
                      <TableRow>
                        <TableCell colSpan={5} className="text-center text-sm text-muted-foreground py-8">No threats match the current filters</TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </div>
            </TabsContent>

            {/* ── Interfaces (External Access Vectors) ─────────────────── */}
            <TabsContent value="interfaces" className="pt-4 space-y-3">
              <p className="text-xs text-muted-foreground">
                Physical and logical interfaces that expose this system to the outside world —
                network ports, wireless radios, industrial buses, APIs, and cloud/payment integrations.
                Distinct from the Interactions tab which shows internal component-to-component data flows.
              </p>
              {externalVectors.length === 0 ? (
                <div className="rounded-md border border-muted p-6 text-center">
                  <Wifi className="h-8 w-8 mx-auto mb-2 text-muted-foreground" />
                  <p className="text-sm text-muted-foreground">
                    No external access vectors extracted for this analysis.
                  </p>
                  <p className="text-xs text-muted-foreground mt-1">
                    Re-run the analysis to populate this section (available from pipeline v2+).
                  </p>
                </div>
              ) : (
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
                      {externalVectors.map((v, idx) => (
                        <TableRow key={idx}>
                          <TableCell className="font-medium text-sm">{v.component}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className="text-xs">{v.interface_type}</Badge>
                          </TableCell>
                          <TableCell className="text-xs">{v.protocol || "—"}</TableCell>
                          <TableCell className="text-xs">{v.port ?? "—"}</TableCell>
                          <TableCell className="text-xs">{v.direction}</TableCell>
                          <TableCell>
                            {v.authenticated ? (
                              <span className="flex items-center gap-1 text-green-400 text-xs"><Lock className="h-3 w-3" /> Yes</span>
                            ) : (
                              <span className="flex items-center gap-1 text-red-400 text-xs"><Unlock className="h-3 w-3" /> No</span>
                            )}
                          </TableCell>
                          <TableCell>
                            {v.encrypted ? (
                              <span className="flex items-center gap-1 text-green-400 text-xs"><Lock className="h-3 w-3" /> Yes</span>
                            ) : (
                              <span className="flex items-center gap-1 text-red-400 text-xs"><Unlock className="h-3 w-3" /> No</span>
                            )}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="secondary"
                              className={`text-xs ${
                                v.exposed_to === "Internet" ? "bg-red-500/20 text-red-400" :
                                v.exposed_to === "Cloud" ? "bg-orange-500/20 text-orange-400" :
                                v.exposed_to === "Partner-Network" ? "bg-yellow-500/20 text-yellow-400" :
                                ""
                              }`}
                            >
                              {v.exposed_to}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-xs text-muted-foreground max-w-[240px]">{v.description}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}
            </TabsContent>

            {/* ── Interactions ────────────────────────────────────── */}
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
                          <TableCell className="font-medium text-sm">{iface.source_component}</TableCell>
                          <TableCell className="text-sm">
                            <span className="flex items-center gap-1">
                              <ArrowRight className="h-3 w-3 text-muted-foreground" />
                              {iface.target_component}
                            </span>
                          </TableCell>
                          <TableCell className="text-xs">{iface.protocol || "—"}</TableCell>
                          <TableCell>
                            {iface.encryption ? (
                              <span className="flex items-center gap-1 text-green-400 text-xs"><Lock className="h-3 w-3" /> Yes</span>
                            ) : (
                              <span className="flex items-center gap-1 text-red-400 text-xs"><Unlock className="h-3 w-3" /> No</span>
                            )}
                          </TableCell>
                          <TableCell>
                            {iface.trust_boundary_crossed ? (
                              <Badge className="bg-orange-500 text-white text-xs">⚠ Crossed</Badge>
                            ) : (
                              <span className="text-xs text-muted-foreground">Same zone</span>
                            )}
                          </TableCell>
                          <TableCell>
                            <span className={iface.threat_count > 0 ? "text-orange-400 font-semibold" : "text-muted-foreground"}>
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
                        <TableCell colSpan={6} className="text-center text-sm text-muted-foreground py-8">No interactions recorded</TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </div>
            </TabsContent>

            {/* ── Mitigations ──────────────────────────────────────── */}
            <TabsContent value="mitigations" className="pt-4 space-y-3">
              {mitigations.length === 0 ? (
                <p className="text-sm text-muted-foreground py-8 text-center">No mitigations available</p>
              ) : (
                mitigations.map((m, idx) => (
                  <Card key={idx} className="p-4">
                    <div className="flex items-start gap-3">
                      <div className="shrink-0 flex flex-col items-center gap-1">
                        <span className="text-2xl font-bold text-primary">P{m.priority}</span>
                        <span className={`text-xs px-1.5 py-0.5 rounded font-semibold ${EFFORT_COLOURS[m.effort] ?? "bg-slate-500 text-white"}`}>
                          {m.effort}
                        </span>
                      </div>
                      <div className="flex-1 space-y-1">
                        <p className="font-semibold text-sm">{m.title}</p>
                        {m.description && <p className="text-xs text-muted-foreground">{m.description}</p>}
                        {m.residual_risk && (
                          <p className="text-xs flex items-center gap-1">
                            <span className="text-muted-foreground">Residual risk after mitigation:</span>
                            <RiskBadge level={m.residual_risk} />
                          </p>
                        )}
                        <div className="flex gap-2 text-xs text-muted-foreground flex-wrap">
                          {m.threat_id && <span>Threat: {m.threat_id}</span>}
                          {m.control_id && <span>Control: {m.control_id}</span>}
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

      {/* Component detail drawer */}
      <ComponentDrawer
        analysisId={analysis.id}
        component={drawerComponent}
        onClose={() => setDrawerComponent(null)}
      />
    </>
  );
}
