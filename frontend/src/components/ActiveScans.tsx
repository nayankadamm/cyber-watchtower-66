import { Activity, X, Eye, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useScans } from "@/hooks/useScans";
import { Badge } from "@/components/ui/badge";

const ActiveScans = () => {
  // Poll every 3 seconds for scans that are pending or running
  const { data: response, isLoading, error } = useScans({ my_scans: true }, { refetchInterval: 3000 });
  
  // Extract scans from paginated response
  const scans = response?.scans || [];
  
  // Filter for active scans only
  const activeScans = scans.filter(scan => 
    scan.status === 'pending' || scan.status === 'running'
  );

  // Log for debugging
  console.log('Scans response:', response);
  console.log('Active scans:', activeScans);

  const getStatusBadge = (status: string) => {
    if (status === 'pending') {
      return <Badge variant="secondary" className="text-xs">Pending</Badge>;
    }
    if (status === 'running') {
      return <Badge variant="default" className="text-xs bg-primary/20 text-primary">Running</Badge>;
    }
    return null;
  };

  return (
    <Card className="glass-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Activity className="h-5 w-5 text-primary" />
          Active Scans
          {activeScans.length > 0 && (
            <Badge variant="outline" className="ml-auto">
              {activeScans.length}
            </Badge>
          )}
        </CardTitle>
        <CardDescription>Monitor your running security scans</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
          </div>
        ) : activeScans.length === 0 ? (
          <p className="text-muted-foreground text-center py-8">No active scans</p>
        ) : (
          activeScans.map((scan) => (
            <div key={scan.id} className="space-y-3 p-4 rounded-lg bg-muted/30 border border-border/30">
              <div className="flex items-center justify-between">
                <div className="space-y-1 flex-1 min-w-0">
                  <p className="font-medium text-sm truncate">{scan.target_url}</p>
                  <div className="flex items-center gap-2">
                    <p className="text-xs text-muted-foreground uppercase">{scan.scan_type}</p>
                    {getStatusBadge(scan.status)}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="ghost" title="View Details">
                    <Eye className="h-4 w-4" />
                  </Button>
                  <Button size="sm" variant="ghost" title="Cancel Scan">
                    <X className="h-4 w-4" />
                  </Button>
                </div>
              </div>
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">Progress</span>
                  <span className="font-medium text-primary">{scan.progress}%</span>
                </div>
                <Progress value={scan.progress} className="h-2" />
              </div>
              {scan.started_at && (
                <p className="text-xs text-muted-foreground">
                  Started: {new Date(scan.started_at).toLocaleTimeString()}
                </p>
              )}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
};

export default ActiveScans;
