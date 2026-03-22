import { Brain, FileText, CheckCircle, Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useEffect, useState } from "react";
import { getThreatReports, getTestCaseReports } from "@/lib/threat-reports";

const AIStats = () => {
  const [stats, setStats] = useState({
    totalModels: 0,
    totalTestCases: 0,
    runningJobs: 0,
    completedJobs: 0
  });

  useEffect(() => {
    // Load reports from API and calculate simple stats
    const loadStats = async () => {
      const tReports = await getThreatReports();
      const tcReports = await getTestCaseReports();
      
      let totalTCs = 0;
      let running = 0;
      let completed = 0;
      
      tReports.forEach(r => {
        // Legacy reports (before async generation) have no status, treat them as completed
        const isCompleted = r.status === "completed" || (!r.status && r.status !== "failed");
        if (isCompleted) completed++;
        if (r.status === "running") running++;
      });

      tcReports.forEach(r => {
        totalTCs += r.totalTests || 0;
        const isCompleted = r.status === "completed" || (!r.status && r.status !== "failed");
        if (isCompleted) completed++;
        if (r.status === "running") running++;
      });
      setStats({
        totalModels: tReports.length,
        totalTestCases: totalTCs,
        runningJobs: running,
        completedJobs: completed
      });
    };
    
    loadStats();
  }, []);

  return (
    <div className="space-y-4">
      <div className="mb-4">
        <h2 className="text-2xl font-bold flex items-center gap-2">
          <Brain className="h-6 w-6 text-primary" /> 
          AI Intelligence Hub
        </h2>
        <p className="text-muted-foreground">Stats from your threat models and generated test cases</p>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="glass-card border-l-4 border-l-blue-500">
          <CardHeader className="pb-2 flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-sm font-medium">Threat Models</CardTitle>
            <Brain className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.totalModels}</div>
            <p className="text-xs text-muted-foreground">Generated analyses</p>
          </CardContent>
        </Card>
        
        <Card className="glass-card border-l-4 border-l-purple-500">
          <CardHeader className="pb-2 flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-sm font-medium">Test Cases</CardTitle>
            <FileText className="h-4 w-4 text-purple-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.totalTestCases}</div>
            <p className="text-xs text-muted-foreground">Generated test cases</p>
          </CardContent>
        </Card>

        <Card className="glass-card border-l-4 border-l-green-500">
          <CardHeader className="pb-2 flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-sm font-medium">Completed Jobs</CardTitle>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.completedJobs}</div>
            <p className="text-xs text-muted-foreground">Successful AI generations</p>
          </CardContent>
        </Card>

        <Card className="glass-card border-l-4 border-l-amber-500">
          <CardHeader className="pb-2 flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-sm font-medium">Running Jobs</CardTitle>
            <Clock className="h-4 w-4 text-amber-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.runningJobs}</div>
            <p className="text-xs text-muted-foreground">Active in background</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default AIStats;
