import { Activity, X, Eye } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";

interface Scan {
  id: string;
  target: string;
  type: string;
  progress: number;
  status: string;
}

const mockScans: Scan[] = [
  { id: "1", target: "https://example.com", type: "Full Scan", progress: 67, status: "Running" },
  { id: "2", target: "https://demo.testsite.io", type: "Quick Scan", progress: 34, status: "Running" },
];

const ActiveScans = () => {
  return (
    <Card className="glass-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Activity className="h-5 w-5 text-primary" />
          Active Scans
        </CardTitle>
        <CardDescription>Monitor your running security scans</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {mockScans.length === 0 ? (
          <p className="text-muted-foreground text-center py-8">No active scans</p>
        ) : (
          mockScans.map((scan) => (
            <div key={scan.id} className="space-y-3 p-4 rounded-lg bg-muted/30 border border-border/30">
              <div className="flex items-center justify-between">
                <div className="space-y-1">
                  <p className="font-medium text-sm">{scan.target}</p>
                  <p className="text-xs text-muted-foreground">{scan.type}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="ghost">
                    <Eye className="h-4 w-4" />
                  </Button>
                  <Button size="sm" variant="ghost">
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
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
};

export default ActiveScans;
