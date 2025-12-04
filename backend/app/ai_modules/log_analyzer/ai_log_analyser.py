#!/usr/bin/env python3
"""
Powered by Ollama and a smart model for intelligent log analysis
"""

import argparse
import json
import sys
import os
import re
import subprocess
from datetime import datetime
from typing import Dict, List, Optional
import requests

class LogAnalyzer:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "llama3.1:latest"):
        self.ollama_url = ollama_url
        self.model = model

    def check_ollama_connection(self) -> bool:
        """Check if Ollama is running and accessible"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def get_running_models(self) -> List[str]:
        """Get list of currently running models"""
        try:
            response = requests.get(f"{self.ollama_url}/api/ps", timeout=5)
            if response.status_code == 200:
                data = response.json()
                running_models = []
                for model_info in data.get('models', []):
                    model_name = model_info.get('name', '')
                    if model_name:
                        running_models.append(model_name)
                return running_models
            return []
        except requests.RequestException:
            return []

    def check_and_handle_running_models(self) -> bool:
        """Check for running models and handle user interaction"""
        running_models = self.get_running_models()
        
        if not running_models:
            return True  # No running models, proceed
        
        if self.model in running_models:
            print(f"✅ Model {self.model} is already running", file=sys.stderr)
            return True  # Our target model is already running
        
        # Other models are running
        print(f"⚠️ Warning: The following models are currently running:", file=sys.stderr)
        for model in running_models:
            print(f"  - {model}", file=sys.stderr)
        print(f"", file=sys.stderr)
        print(f"Starting {self.model} may consume additional resources.", file=sys.stderr)
        
        # Ask for user permission
        try:
            response = input(f"Do you want to continue and start {self.model}? (y/N): ").strip().lower()
            if response in ['y', 'yes']:
                print(f"✅ Proceeding to start {self.model}...", file=sys.stderr)
                return True
            else:
                print(f"❌ Operation cancelled by user", file=sys.stderr)
                return False
        except (EOFError, KeyboardInterrupt):
            print(f"\n❌ Operation cancelled by user", file=sys.stderr)
            return False

    def stop_other_models(self, exclude_current: bool = True) -> bool:
        """Stop other running models to free resources"""
        running_models = self.get_running_models()
        stopped_any = False
        
        for model in running_models:
            if exclude_current and model == self.model:
                continue
                
            try:
                # Try to stop the model
                result = subprocess.run(['ollama', 'stop', model],
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"🛑 Stopped model: {model}", file=sys.stderr)
                    stopped_any = True
                else:
                    print(f"⚠️ Warning: Could not stop model {model}: {result.stderr}", file=sys.stderr)
            except Exception as e:
                print(f"⚠️ Warning: Error stopping model {model}: {e}", file=sys.stderr)
        
        return stopped_any

    def ensure_model_available(self) -> bool:
        """Ensure the required model is available"""
        # First check for running models and get user permission
        if not self.check_and_handle_running_models():
            return False
            
        try:
            response = requests.get(f"{self.ollama_url}/api/tags")
            if response.status_code == 200:
                models = response.json().get('models', [])
                for model in models:
                    if model.get('name') == self.model:
                        return True

            # Try to pull the model if not available
            print(f"Model {self.model} not found. Attempting to pull...", file=sys.stderr)
            result = subprocess.run(['ollama', 'pull', self.model],
                                  capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            print(f"Error checking model availability: {e}", file=sys.stderr)
            return False

    def preprocess_log_content(self, content: str) -> str:
        """Preprocess log content to extract relevant information"""
        lines = content.strip().split('\n')

        # Filter out empty lines and very long lines that might be noise
        filtered_lines = []
        for line in lines:
            line = line.strip()
            if line and len(line) < 1000:  # Skip extremely long lines
                filtered_lines.append(line)

        # If too many lines, take a sample
        if len(filtered_lines) > 100:
            # Take first 50 and last 50 lines
            filtered_lines = filtered_lines[:50] + ["... (truncated) ..."] + filtered_lines[-50:]

        return '\n'.join(filtered_lines)

    def analyze_logs(self, log_content: str) -> Dict:
        """Analyze log content using Ollama"""
        if not self.check_ollama_connection():
            return {"error": "Cannot connect to Ollama. Make sure Ollama is running."}

        if not self.ensure_model_available():
            return {"error": f"Model {self.model} is not available."}

        preprocessed_content = self.preprocess_log_content(log_content)

        prompt = f"""
You are an expert Linux system administrator. Analyze the following log entries and provide a clear, human-readable summary.

Please provide your analysis in the following format:

## SUMMARY
Brief overview of what's happening in the logs

## ISSUES IDENTIFIED
List critical issues, warnings, and errors found

## SEVERITY ASSESSMENT
- Critical: Issues requiring immediate attention
- Warning: Issues that should be monitored
- Info: Normal operational messages

## RECOMMENDATIONS
Specific actions the system administrator should take

## PATTERNS OBSERVED
Any recurring patterns or trends in the logs

Here are the log entries to analyze:

{preprocessed_content}

Please be concise but thorough in your analysis.
"""

        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=300
            )

            if response.status_code == 200:
                result = response.json()
                return {
                    "success": True,
                    "analysis": result.get("response", "No response generated"),
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {"error": f"API request failed with status {response.status_code}"}

        except requests.RequestException as e:
            return {"error": f"Request failed: {str(e)}"}

    def format_output(self, analysis_result: Dict, format_type: str = "text") -> str:
        """Format the analysis output"""
        if "error" in analysis_result:
            return f"❌ Error: {analysis_result['error']}"

        if format_type == "json":
            return json.dumps(analysis_result, indent=2)

        # Text format
        output = []
        output.append("🔍 AI LOG ANALYSIS REPORT")
        output.append("=" * 50)
        output.append(f"📅 Generated: {analysis_result.get('timestamp', 'Unknown')}")
        output.append(f"🤖 Model: {self.model}")
        output.append("")
        output.append(analysis_result.get('analysis', 'No analysis available'))
        output.append("")
        output.append("=" * 50)
        output.append(f"Generated by AI Log Analyzer using Ollama + {self.model}")

        return "\n".join(output)

    def stop_model(self) -> bool:
        """Stop the model to free up resources"""
        try:
            # First try using Ollama API to unload the model
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "keep_alive": 0  # This unloads the model immediately
                },
                timeout=30
            )
            
            if response.status_code == 200:
                print(f"🛑 Model {self.model} stopped successfully", file=sys.stderr)
                return True
            else:
                # Fallback to command line method
                result = subprocess.run(['ollama', 'stop', self.model],
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"🛑 Model {self.model} stopped successfully", file=sys.stderr)
                    return True
                else:
                    print(f"⚠️ Warning: Could not stop model {self.model}: {result.stderr}", file=sys.stderr)
                    return False
                    
        except Exception as e:
            print(f"⚠️ Warning: Error stopping model {self.model}: {e}", file=sys.stderr)
            return False

    def cleanup(self, stop_model_after_use: bool = False):
        """Cleanup resources after analysis"""
        if stop_model_after_use:
            self.stop_model()

def main():
    parser = argparse.ArgumentParser(
        description="AI-powered log analysis tool for Linux system administration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s -f /var/log/syslog
  %(prog)s -f /var/log/apache2/error.log --format json --model llama3.2:latest
  tail -n 100 /var/log/auth.log | %(prog)s --stdin --model mistral:latest
  %(prog)s -f /var/log/nginx/access.log -o analysis_report.txt --model codellama:latest --stop-model
  %(prog)s -f /var/log/syslog --stop-others  # Stop other running models first
        """
    )

    parser.add_argument('-f', '--file', help='Log file to analyze')
    parser.add_argument('--stdin', action='store_true',
                       help='Read log content from stdin')
    parser.add_argument('-o', '--output', help='Output file (default: stdout)')
    parser.add_argument('--format', choices=['text', 'json'], default='text',
                       help='Output format (default: text)')
    parser.add_argument('--lines', type=int, default=0,
                       help='Number of lines to analyze from the end of file (0 = all)')
    parser.add_argument('--url', default='http://localhost:11434',
                       help='Ollama API URL (default: http://localhost:11434)')
    parser.add_argument('--model', '-m', default='llama3.1:latest',
                       help='AI model to use (default: llama3.1:latest)')
    parser.add_argument('--stop-model', action='store_true',
                       help='Stop the model after analysis to free up resources')
    parser.add_argument('--stop-others', action='store_true',
                       help='Stop other running models before starting analysis')
    parser.add_argument('--force', action='store_true',
                       help='Skip confirmation prompts and proceed automatically')

    args = parser.parse_args()

    # Validate arguments
    if not args.file and not args.stdin:
        parser.error("Must specify either --file or --stdin")

    if args.file and args.stdin:
        parser.error("Cannot specify both --file and --stdin")

    # Read log content
    try:
        if args.stdin:
            log_content = sys.stdin.read()
        else:
            if not os.path.exists(args.file):
                print(f"❌ Error: File '{args.file}' not found", file=sys.stderr)
                sys.exit(1)

            with open(args.file, 'r', encoding='utf-8', errors='ignore') as f:
                if args.lines > 0:
                    # Read last N lines
                    lines = f.readlines()
                    log_content = ''.join(lines[-args.lines:])
                else:
                    log_content = f.read()

    except Exception as e:
        print(f"❌ Error reading log content: {e}", file=sys.stderr)
        sys.exit(1)

    if not log_content.strip():
        print("❌ Error: No log content to analyze", file=sys.stderr)
        sys.exit(1)

    # Analyze logs
    print(f"🔄 Analyzing logs with AI using {args.model}...", file=sys.stderr)
    analyzer = LogAnalyzer(args.url, args.model)
    
    # Handle force mode (skip user prompts)
    if args.force:
        # Monkey patch the check method to always return True
        analyzer.check_and_handle_running_models = lambda: True
    
    # Stop other models if requested
    if args.stop_others:
        print("🛑 Stopping other running models...", file=sys.stderr)
        analyzer.stop_other_models()
    
    try:
        result = analyzer.analyze_logs(log_content)

        # Format and output result
        formatted_output = analyzer.format_output(result, args.format)

        if args.output:
            try:
                with open(args.output, 'w', encoding='utf-8') as f:
                    f.write(formatted_output)
                print(f"✅ Analysis saved to {args.output}", file=sys.stderr)
            except Exception as e:
                print(f"❌ Error writing output file: {e}", file=sys.stderr)
                sys.exit(1)
        else:
            print(formatted_output)
    
    finally:
        # Always cleanup, optionally stopping the model
        analyzer.cleanup(args.stop_model)

if __name__ == "__main__":
    main()

