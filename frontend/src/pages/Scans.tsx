import { useState } from "react";
import { Download, Filter, Loader2, Eye, Trash2, Shield, Calendar, User, Server, Globe, Package } from "lucide-react";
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useScans, useDeleteScan } from "@/hooks/useScans";
import { useProjectContext } from "@/contexts/ProjectContext";
import { toast } from "sonner";

const getStatusColor = (status: string) => {
  switch (status) {
    case "completed":
      return "bg-green-500/20 text-green-600 border-green-500/30";
    case "running":
      return "bg-primary/20 text-primary border-primary/30";
    case "pending":
      return "bg-yellow-500/20 text-yellow-600 border-yellow-500/30";
    case "failed":
      return "bg-red-500/20 text-red-600 border-red-500/30";
    default:
      return "bg-muted text-muted-foreground";
  }
};

const getScanTypeColor = (scanType: string) => {
  switch (scanType.toLowerCase()) {
    case "nmap":
      return "bg-blue-500/20 text-blue-600 border-blue-500/30";
    case "sqlmap":
      return "bg-purple-500/20 text-purple-600 border-purple-500/30";
    default:
      return "bg-muted text-muted-foreground";
  }
};

interface Vulnerability {
  severity: string;
  title: string;
  description: string;
  recommendation: string;
  port?: number;
  service?: string;
  product?: string;
  version?: string;
}

const getSeverityColor = (severity: string) => {
  const colors: Record<string, string> = {
    critical: "bg-critical text-white",
    high: "bg-high text-white",
    medium: "bg-medium text-white",
    low: "bg-low text-white",
    info: "bg-info text-white",
  };
  return colors[severity.toLowerCase()] || "bg-gray-500 text-white";
};

const getSeverityIcon = (severity: string) => {
  return <Shield className="h-4 w-4" />;
};

const Scans = () => {
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [currentPage, setCurrentPage] = useState(1);
  const [selectedScan, setSelectedScan] = useState<any | null>(null);
  const [showVulnerabilities, setShowVulnerabilities] = useState(false);
  const pageSize = 20;
  const { activeProjectId, activeProject } = useProjectContext();

  // Fetch scans with pagination (filtered by active project)
  const { data: response, isLoading, error } = useScans(
    {
      my_scans: true,
      page: currentPage,
      page_size: pageSize,
      ...(statusFilter !== "all" && { status: statusFilter }),
      ...(activeProjectId && { project_id: activeProjectId }),
    },
    { refetchInterval: 5000 } // Refresh every 5 seconds
  );

  const deleteScanMutation = useDeleteScan();

  const scans = response?.scans || [];
  const total = response?.total || 0;
  const totalPages = Math.ceil(total / pageSize);

  const handleDeleteScan = (scanId: number, targetUrl: string) => {
    if (confirm(`Are you sure you want to delete the scan for ${targetUrl}?`)) {
      deleteScanMutation.mutate(scanId);
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getDuration = (startedAt?: string, completedAt?: string) => {
    if (!startedAt || !completedAt) return '-';
    const start = new Date(startedAt).getTime();
    const end = new Date(completedAt).getTime();
    const durationSec = Math.round((end - start) / 1000);
    return `${durationSec}s`;
  };

  const handleViewDetails = (scan: any) => {
    setSelectedScan(scan);
    setShowVulnerabilities(true);
  };

  const getVulnerabilitiesFromScan = (scan: any): Vulnerability[] => {
    if (!scan.result) {
      console.log("No result field in scan:", scan);
      return [];
    }
    
    try {
      console.log("Raw scan result:", scan.result);
      const result = typeof scan.result === 'string' ? JSON.parse(scan.result) : scan.result;
      console.log("Parsed result:", result);
      console.log("Vulnerabilities found:", result.vulnerabilities);
      return result.vulnerabilities || [];
    } catch (error) {
      console.error("Error parsing scan result:", error);
      return [];
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-4xl font-bold tracking-tight">All Scans</h1>
              {activeProject && (
                <Badge variant="outline" className="text-sm bg-primary/10 text-primary border-primary/30">
                  {activeProject.name}
                </Badge>
              )}
            </div>
            <p className="text-muted-foreground text-lg">
              {total} total scan{total !== 1 ? 's' : ''}
            </p>
          </div>
          <Button className="glow-primary" disabled>
            <Download className="mr-2 h-4 w-4" />
            Export Report
          </Button>
        </div>

        <Card className="glass-card">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Scan History</CardTitle>
                <CardDescription>View and manage all your security scans</CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-muted-foreground" />
                <Select value={statusFilter} onValueChange={setStatusFilter}>
                  <SelectTrigger className="w-[180px] bg-input/50">
                    <SelectValue placeholder="Filter by status" />
                  </SelectTrigger>
                  <SelectContent className="bg-popover/95 backdrop-blur-md">
                    <SelectItem value="all">All Status</SelectItem>
                    <SelectItem value="completed">Completed</SelectItem>
                    <SelectItem value="running">Running</SelectItem>
                    <SelectItem value="pending">Pending</SelectItem>
                    <SelectItem value="failed">Failed</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="flex items-center justify-center py-12">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
              </div>
            ) : error ? (
              <div className="text-center py-12">
                <p className="text-red-500">Error loading scans</p>
                <p className="text-sm text-muted-foreground mt-2">{error.message}</p>
              </div>
            ) : scans.length === 0 ? (
              <div className="text-center py-12">
                <p className="text-muted-foreground">No scans found</p>
                <p className="text-sm text-muted-foreground mt-2">
                  Start a new scan from the dashboard
                </p>
              </div>
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Target</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Progress</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead>Duration</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {scans.map((scan) => (
                      <TableRow key={scan.id}>
                        <TableCell className="font-mono text-sm">#{scan.id}</TableCell>
                        <TableCell className="font-medium max-w-xs truncate">
                          {scan.target_url}
                        </TableCell>
                        <TableCell>
                          <Badge className={getScanTypeColor(scan.scan_type)} variant="outline">
                            {scan.scan_type.toUpperCase()}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Badge className={getStatusColor(scan.status)} variant="outline">
                            {scan.status.charAt(0).toUpperCase() + scan.status.slice(1)}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <span className="text-sm text-muted-foreground">{scan.progress}%</span>
                        </TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {formatDate(scan.created_at)}
                        </TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {getDuration(scan.started_at, scan.completed_at)}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex items-center justify-end gap-2">
                            <Button 
                              size="sm" 
                              variant="ghost" 
                              title="View Vulnerability Details"
                              onClick={() => handleViewDetails(scan)}
                              disabled={scan.status !== 'completed'}
                            >
                              <Eye className="h-4 w-4" />
                            </Button>
                            <Button 
                              size="sm" 
                              variant="ghost" 
                              title="Delete Scan"
                              onClick={() => handleDeleteScan(scan.id, scan.target_url)}
                              disabled={deleteScanMutation.isPending}
                            >
                              <Trash2 className="h-4 w-4 text-red-500" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                
                {/* Pagination */}
                {totalPages > 1 && (
                  <div className="flex items-center justify-between mt-4 pt-4 border-t">
                    <p className="text-sm text-muted-foreground">
                      Page {currentPage} of {totalPages}
                    </p>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                        disabled={currentPage === 1}
                      >
                        Previous
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                        disabled={currentPage === totalPages}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </>
            )}
          </CardContent>
        </Card>

        {/* Vulnerability Details Dialog */}
        <Dialog open={showVulnerabilities} onOpenChange={setShowVulnerabilities}>
          <DialogContent className="max-w-4xl max-h-[80vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Shield className="h-5 w-5" />
                Vulnerability Details
              </DialogTitle>
              <DialogDescription>
                Scan #{selectedScan?.id} - {selectedScan?.target_url}
              </DialogDescription>
            </DialogHeader>

            {selectedScan && (
              <div className="space-y-4">
                {/* Scan Info */}
                <Card>
                  <CardContent className="pt-4">
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                      <div>
                        <p className="text-muted-foreground">Scan ID</p>
                        <p className="font-mono font-medium">#{selectedScan.id}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Target URL</p>
                        <p className="font-medium truncate">{selectedScan.target_url}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Scan Type</p>
                        <Badge className={getScanTypeColor(selectedScan.scan_type)}>
                          {selectedScan.scan_type.toUpperCase()}
                        </Badge>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Status</p>
                        <Badge className={getStatusColor(selectedScan.status)}>
                          {selectedScan.status}
                        </Badge>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Created</p>
                        <p className="font-medium">{formatDate(selectedScan.created_at)}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Duration</p>
                        <p className="font-medium">{getDuration(selectedScan.started_at, selectedScan.completed_at)}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">User ID</p>
                        <p className="font-mono font-medium">#{selectedScan.user_id}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Vulnerabilities</p>
                        <p className="font-medium">{getVulnerabilitiesFromScan(selectedScan).length} found</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Vulnerabilities List */}
                <div className="space-y-3">
                  <h3 className="font-semibold text-lg">Detected Vulnerabilities</h3>
                  
                  {getVulnerabilitiesFromScan(selectedScan).length === 0 ? (
                    <Card>
                      <CardContent className="pt-6">
                        <div className="text-center py-8 text-muted-foreground">
                          <Shield className="h-12 w-12 mx-auto mb-4 opacity-50" />
                          <p>No vulnerabilities detected</p>
                          <p className="text-sm mt-2">This scan completed successfully with no security issues found.</p>
                        </div>
                      </CardContent>
                    </Card>
                  ) : (
                    getVulnerabilitiesFromScan(selectedScan).map((vuln: Vulnerability, index: number) => (
                      <div key={index} className="border rounded-lg p-4 space-y-3 hover:bg-accent/50 transition-colors">
                        {/* Header with severity and title */}
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex items-start gap-3 flex-1">
                            <div className="mt-1">
                              {getSeverityIcon(vuln.severity)}
                            </div>
                            <div className="flex-1 space-y-1">
                              <div className="flex items-center gap-2 flex-wrap">
                                <Badge className={getSeverityColor(vuln.severity)}>
                                  {vuln.severity.toUpperCase()}
                                </Badge>
                                <h3 className="font-semibold text-lg">{vuln.title}</h3>
                              </div>
                              <p className="text-sm text-muted-foreground">{vuln.description}</p>
                            </div>
                          </div>
                        </div>

                        {/* Details grid */}
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
                          <div className="flex items-center gap-2">
                            <Globe className="h-4 w-4 text-muted-foreground" />
                            <span className="text-muted-foreground">Target:</span>
                            <span className="font-mono font-medium">{selectedScan.target_url}</span>
                          </div>
                          
                          <div className="flex items-center gap-2">
                            <User className="h-4 w-4 text-muted-foreground" />
                            <span className="text-muted-foreground">Scan ID:</span>
                            <span className="font-mono font-medium">#{selectedScan.id}</span>
                          </div>

                          {vuln.port && (
                            <div className="flex items-center gap-2">
                              <Server className="h-4 w-4 text-muted-foreground" />
                              <span className="text-muted-foreground">Port:</span>
                              <span className="font-mono font-medium">{vuln.port}</span>
                            </div>
                          )}

                          {vuln.service && (
                            <div className="flex items-center gap-2">
                              <Package className="h-4 w-4 text-muted-foreground" />
                              <span className="text-muted-foreground">Service:</span>
                              <span className="font-mono font-medium">{vuln.service}</span>
                            </div>
                          )}

                          {vuln.product && (
                            <div className="flex items-center gap-2">
                              <Package className="h-4 w-4 text-muted-foreground" />
                              <span className="text-muted-foreground">Product:</span>
                              <span className="font-mono font-medium">{vuln.product}</span>
                            </div>
                          )}

                          {vuln.version && (
                            <div className="flex items-center gap-2">
                              <Package className="h-4 w-4 text-muted-foreground" />
                              <span className="text-muted-foreground">Version:</span>
                              <span className="font-mono font-medium">{vuln.version}</span>
                            </div>
                          )}

                          <div className="flex items-center gap-2 md:col-span-2 lg:col-span-3">
                            <Calendar className="h-4 w-4 text-muted-foreground" />
                            <span className="text-muted-foreground">Detected:</span>
                            <span className="font-medium">{formatDate(selectedScan.created_at)}</span>
                          </div>
                        </div>

                        {/* Recommendation */}
                        <div className="bg-muted/50 rounded p-3 space-y-1">
                          <p className="text-sm font-semibold text-foreground">💡 Recommendation:</p>
                          <p className="text-sm text-muted-foreground">{vuln.recommendation}</p>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </DialogContent>
        </Dialog>
      </main>
    </div>
  );
};

export default Scans;

