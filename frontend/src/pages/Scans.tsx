import { useState } from "react";
import { Download, Filter, Loader2, Eye, Trash2 } from "lucide-react";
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
import { useScans, useDeleteScan } from "@/hooks/useScans";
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

const Scans = () => {
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 20;

  // Fetch scans with pagination
  const { data: response, isLoading, error } = useScans(
    { 
      my_scans: true, 
      page: currentPage, 
      page_size: pageSize,
      ...(statusFilter !== "all" && { status: statusFilter })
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

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">All Scans</h1>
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
                              title="View Details"
                              disabled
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
      </main>
    </div>
  );
};

export default Scans;

