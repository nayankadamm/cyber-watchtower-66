/**
 * ComponentDrawer.tsx
 *
 * Shared dialog that shows full detail for a single component in a
 * component-wise threat analysis. Used by ThreatModeler inline results
 * and (optionally) anywhere structured analysis data is displayed.
 */

import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  Cpu,
  Database,
  Globe,
  Loader2,
  Server,
} from "lucide-react";
import { toast } from "sonner";
import {
  getComponentDetail,
  type ComponentSummary,
  type ComponentDetailResponse,
} from "@/lib/threat-analysis-api";
import { RISK_COLOURS, SEVERITY_COLOURS } from "@/lib/component-wise-utils";

// ─── Icon map ────────────────────────────────────────────────────────────────

const COMP_TYPE_ICON: Record<string, React.ReactNode> = {
  service: <Cpu className="h-4 w-4" />,
  database: <Database className="h-4 w-4" />,
  api: <Globe className="h-4 w-4" />,
  frontend: <Globe className="h-4 w-4" />,
  infrastructure: <Server className="h-4 w-4" />,
};

// ─── Small badge helpers ─────────────────────────────────────────────────────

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

// ─── Drawer ──────────────────────────────────────────────────────────────────

export interface ComponentDrawerProps {
  analysisId: string;
  component: ComponentSummary | null;
  onClose: () => void;
}

export default function ComponentDrawer({
  analysisId,
  component,
  onClose,
}: ComponentDrawerProps) {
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
                    <div key={i} className="flex items-start gap-2 p-2 rounded-lg bg-muted/40">
                      <Badge variant="outline" className="text-xs shrink-0">{a.type}</Badge>
                      <div>
                        <span className="font-medium">{a.name}</span>
                        {a.sensitivity && (
                          <span className="ml-2 text-muted-foreground text-xs">({a.sensitivity})</span>
                        )}
                        {a.description && (
                          <p className="text-xs text-muted-foreground mt-0.5">{a.description}</p>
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
                  <Globe className="h-4 w-4" /> Attack Surfaces ({detail.attack_surfaces.length})
                </h4>
                <div className="space-y-1">
                  {detail.attack_surfaces.map((s, i) => (
                    <div key={i} className="p-2 rounded-lg bg-muted/40 flex items-start gap-2">
                      <Badge variant="outline" className="text-xs shrink-0">{s.surface_type}</Badge>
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
                          <p className="text-xs text-muted-foreground mt-0.5">{s.description}</p>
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
                        <Badge variant="outline" className="text-xs">{t.stride_category}</Badge>
                        <ChevronDown className="h-3 w-3 shrink-0" />
                      </CollapsibleTrigger>
                      <CollapsibleContent className="px-3 pb-2 pt-1 text-xs text-muted-foreground space-y-1">
                        {t.description && <p>{t.description}</p>}
                        <div className="flex flex-wrap gap-3">
                          {t.cwe_id && (
                            <a
                              href={`https://cwe.mitre.org/data/definitions/${t.cwe_id.replace("CWE-", "")}.html`}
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
                          {t.attack_vector && <span>Vector: {t.attack_vector}</span>}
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
                <h4 className="font-semibold mb-2">⚠️ Design Flaws ({detail.design_flaws.length})</h4>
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
                          <p className="text-green-400">💡 {f.recommendation}</p>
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
                <h4 className="font-semibold mb-2">🛡 Controls ({detail.security_controls.length})</h4>
                <div className="space-y-1">
                  {detail.security_controls.map((c) => (
                    <div key={c.id} className="p-2 rounded-lg bg-muted/40 flex items-start gap-2">
                      <Badge variant="outline" className="text-xs shrink-0">{c.control_type}</Badge>
                      <div>
                        <p className="font-medium text-xs">{c.title}</p>
                        <p className="text-xs text-muted-foreground">
                          Status:{" "}
                          <span className={c.implementation_status === "Implemented" ? "text-green-400" : "text-yellow-400"}>
                            {c.implementation_status}
                          </span>
                        </p>
                        {c.implementation_notes && (
                          <p className="text-xs text-muted-foreground mt-0.5">{c.implementation_notes}</p>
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
