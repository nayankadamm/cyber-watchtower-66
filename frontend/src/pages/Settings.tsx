import { Settings as SettingsIcon, Shield, Database, Bell } from "lucide-react";
import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";

const Settings = () => {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight">Settings</h1>
          <p className="text-muted-foreground text-lg">Manage your security scanning preferences</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Shield className="h-5 w-5 text-primary" />
                  Scan Configuration
                </CardTitle>
                <CardDescription>Default settings for security scans</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <Label htmlFor="timeout">Scan Timeout (minutes)</Label>
                  <Input id="timeout" type="number" defaultValue="60" className="bg-input/50" />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="threads">Concurrent Threads</Label>
                  <Input id="threads" type="number" defaultValue="10" className="bg-input/50" />
                </div>

                <Separator />

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Enable SQL Injection Tests</Label>
                    <p className="text-sm text-muted-foreground">Use SQLMap for database testing</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Enable XSS Detection</Label>
                    <p className="text-sm text-muted-foreground">Scan for cross-site scripting</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Port Scanning</Label>
                    <p className="text-sm text-muted-foreground">Use Nmap for network analysis</p>
                  </div>
                  <Switch defaultChecked />
                </div>
              </CardContent>
            </Card>

            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Bell className="h-5 w-5 text-primary" />
                  Notifications
                </CardTitle>
                <CardDescription>Configure alert preferences</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Email Notifications</Label>
                    <p className="text-sm text-muted-foreground">Get notified via email</p>
                  </div>
                  <Switch defaultChecked />
                </div>

                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <Label>Critical Alerts Only</Label>
                    <p className="text-sm text-muted-foreground">Only critical vulnerabilities</p>
                  </div>
                  <Switch />
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="space-y-6">
            <Card className="glass-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Database className="h-5 w-5 text-primary" />
                  Tools Status
                </CardTitle>
                <CardDescription>Integrated security tools</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {[
                  { name: "SQLMap", status: "Active" },
                  { name: "Nmap", status: "Active" },
                  { name: "OWASP ZAP", status: "Active" },
                  { name: "Metasploit", status: "Active" },
                ].map((tool) => (
                  <div key={tool.name} className="flex items-center justify-between">
                    <span className="text-sm font-medium">{tool.name}</span>
                    <span className="text-xs text-secondary">{tool.status}</span>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Button className="w-full glow-primary">Save Settings</Button>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Settings;
