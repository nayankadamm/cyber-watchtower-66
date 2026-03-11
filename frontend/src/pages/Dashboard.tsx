import Header from "@/components/Header";
import ScanInput from "@/components/ScanInput";
import ActiveScans from "@/components/ActiveScans";
import VulnerabilitySummary from "@/components/VulnerabilitySummary";
import VulnerabilityChart from "@/components/VulnerabilityChart";
import AIStats from "@/components/AIStats";

const Dashboard = () => {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground text-lg">
            Automated penetration testing and vulnerability management
          </p>
        </div>

        <AIStats />

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <ScanInput />
            <VulnerabilitySummary />
          </div>
          <div className="space-y-6">
            <ActiveScans />
            <VulnerabilityChart />
          </div>
        </div>
      </main>
    </div>
  );
};

export default Dashboard;
