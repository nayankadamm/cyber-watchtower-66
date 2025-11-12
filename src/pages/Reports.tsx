import { Download, FileText, Calendar } from "lucide-react";
import Header from "@/components/Header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface Report {
  id: string;
  name: string;
  date: string;
  target: string;
  vulnerabilities: number;
  cvssScore: number;
}

const mockReports: Report[] = [
  {
    id: "1",
    name: "Full Security Audit - Q4 2024",
    date: "2024-11-08",
    target: "https://example.com",
    vulnerabilities: 88,
    cvssScore: 7.8,
  },
  {
    id: "2",
    name: "Quick Scan Report",
    date: "2024-11-10",
    target: "https://demo.testsite.io",
    vulnerabilities: 23,
    cvssScore: 5.2,
  },
  {
    id: "3",
    name: "Compliance Assessment",
    date: "2024-11-05",
    target: "https://app.company.com",
    vulnerabilities: 45,
    cvssScore: 6.4,
  },
];

const getCVSSColor = (score: number) => {
  if (score >= 9.0) return "bg-critical text-critical-foreground";
  if (score >= 7.0) return "bg-high text-high-foreground";
  if (score >= 4.0) return "bg-medium text-medium-foreground";
  return "bg-low text-low-foreground";
};

const Reports = () => {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight">Reports</h1>
          <p className="text-muted-foreground text-lg">
            Download and review comprehensive security assessment reports
          </p>
        </div>

        <div className="grid grid-cols-1 gap-6">
          {mockReports.map((report) => (
            <Card key={report.id} className="glass-card">
              <CardHeader>
                <div className="flex items-start justify-between">
                  <div className="space-y-1">
                    <CardTitle className="flex items-center gap-2">
                      <FileText className="h-5 w-5 text-primary" />
                      {report.name}
                    </CardTitle>
                    <CardDescription className="flex items-center gap-4">
                      <span className="flex items-center gap-1">
                        <Calendar className="h-3 w-3" />
                        {report.date}
                      </span>
                      <span>Target: {report.target}</span>
                    </CardDescription>
                  </div>
                  <Button className="glow-primary">
                    <Download className="mr-2 h-4 w-4" />
                    Download PDF
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="flex items-center gap-6">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-muted-foreground">Vulnerabilities:</span>
                    <Badge variant="outline" className="text-base">
                      {report.vulnerabilities}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-muted-foreground">CVSS Score:</span>
                    <Badge className={getCVSSColor(report.cvssScore)}>
                      {report.cvssScore.toFixed(1)}
                    </Badge>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        <Card className="glass-card bg-primary/5 border-primary/20">
          <CardHeader>
            <CardTitle>Report Features</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm">
              <li className="flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                CVSS v3.1 scoring and severity classification
              </li>
              <li className="flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                CWE (Common Weakness Enumeration) mapping
              </li>
              <li className="flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                Detailed remediation recommendations
              </li>
              <li className="flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                Executive summary and technical deep-dive sections
              </li>
              <li className="flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-primary" />
                Export options: PDF and JSON formats
              </li>
            </ul>
          </CardContent>
        </Card>
      </main>
    </div>
  );
};

export default Reports;
