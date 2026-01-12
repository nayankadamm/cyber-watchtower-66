import Header from "@/components/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { TestTube } from "lucide-react";

const TestCases = () => {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto px-4 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight flex items-center gap-3">
            <TestTube className="h-10 w-10 text-primary" />
            Security Test Cases
          </h1>
          <p className="text-muted-foreground text-lg">
            AI-generated security test cases from threat models
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Test Case Generator</CardTitle>
            <CardDescription>Coming soon - Generate penetration testing and security test cases</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-muted-foreground">
              This feature will automatically generate security test cases based on threat models.
              Test cases will be generated when you run threat analysis with the "Generate Test Cases" option.
            </p>
          </CardContent>
        </Card>
      </main>
    </div>
  );
};

export default TestCases;
