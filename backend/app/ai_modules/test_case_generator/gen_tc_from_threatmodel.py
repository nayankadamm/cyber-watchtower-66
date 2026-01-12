#!/usr/bin/env python3
"""
Security Test Case Generator using Ollama or LM Studio + Local LLMs
Generates penetration testing & security test cases from threat models.
Supports both Ollama and LM Studio as AI providers.
"""

import argparse
import json
import textwrap
from pathlib import Path
from typing import Dict, Any
import subprocess
import sys
import requests
from urllib.parse import urljoin

# Default configuration - easy to change
DEFAULT_MODEL = "llama3.1:8b"  # Change to: llama3.1:70b, phi3, mistral, gemma2, etc.
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_TOKENS = 4000
DEFAULT_PROVIDER = "ollama"  # "ollama" or "lmstudio"
DEFAULT_LMSTUDIO_URL = "http://localhost:1234"  # Default LM Studio server URL

# Powerful system prompt for high-quality, structured output
SYSTEM_PROMPT = textwrap.dedent("""\
You are a senior penetration tester and application security expert with 15+ years of experience.
Your task is to generate a comprehensive, realistic, and actionable list of security and penetration test cases based on the provided threat model and analysis.

Rules:
- Cover ALL identified threats and attack vectors
- Include both positive and negative test cases
- Prioritize high-risk areas
- Use STRIDE, OWASP Top 10, MITRE ATT&CK where relevant
- Make test cases specific, repeatable, and verifiable
- Include expected results and success criteria
- Cover edge cases, boundary conditions, and abuse scenarios

Output Format (strict JSON):
{
  "test_cases": [
    {
      "id": "TC-001",
      "title": "Short descriptive title",
      "threat_id": "T1" or "N/A",
      "category": "Authentication | Authorization | Input Validation | etc.",
      "risk_level": "Critical | High | Medium | Low",
      "objective": "What are we testing?",
      "preconditions": ["User is logged in", "API key valid", ...],
      "steps": [
        "1. Navigate to /login",
        "2. Submit username: admin",
        "3. Submit password: [blank or weak]"
      ],
      "expected_result": "Login should fail with proper message",
      "tools": ["Burp Suite", "curl", "Manual"],
      "references": ["OWASP ASVS 2.1.1", "CWE-287"]
    }
  ],
  "summary": {
    "total_tests": 42,
    "by_risk": {"Critical": 5, "High": 12, "Medium": 20, "Low": 5},
    "coverage": ["Authentication", "Authorization", "Session Management", ...]
  }
}
""").strip()


def check_ollama_running() -> bool:
    """Check if Ollama is running and accessible"""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def pull_model_if_needed(model: str):
    """Pull the model if not already available"""
    print(f"Checking if model '{model}' is available...")
    result = subprocess.run(
        ["ollama", "list"],
        capture_output=True,
        text=True
    )
    
    if model.split(":")[0] not in result.stdout:
        print(f"Model '{model}' not found locally. Pulling now... (this may take a while)")
        subprocess.run(["ollama", "pull", model.split(":")[0]], check=True)
        print("Model pulled successfully!")


def check_lmstudio_running(base_url: str) -> bool:
    """Check if LM Studio server is running and accessible"""
    try:
        health_url = urljoin(base_url, "/v1/models")
        response = requests.get(health_url, timeout=10)
        return response.status_code == 200
    except (requests.RequestException, requests.Timeout):
        return False


def get_lmstudio_models(base_url: str) -> list:
    """Get available models from LM Studio"""
    try:
        models_url = urljoin(base_url, "/v1/models")
        response = requests.get(models_url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            return [model["id"] for model in data.get("data", [])]
        return []
    except requests.RequestException:
        return []


def generate_test_cases_ollama(
    markdown_content: str,
    model: str,
    temperature: float,
    max_tokens: int
) -> Dict[Any, Any]:
    """
    Send threat model to Ollama and get structured test cases
    """
    user_prompt = textwrap.dedent(f"""\
    Here is the complete threat model and security analysis in Markdown format:

    --- THREAT MODEL START ---
    {markdown_content.strip()}
    --- THREAT MODEL END ---

    Based on the above threat model, generate a comprehensive set of penetration testing and security test cases.
    Focus on exploitable vulnerabilities, attack paths, and abuse cases.
    Be thorough, creative, and practical.

    Return ONLY valid JSON in the exact format specified. No explanations outside the JSON.
    """)

    print(f"Generating test cases using Ollama with {model}... (this may take 1-3 minutes)")

    cmd = [
        "ollama", "run", model,
        "--verbose" if "--verbose" in sys.argv else ""
    ]

    # Build the full prompt
    full_prompt = f"""<|begin_of_text|><|start_header_id|>system<|end_header_id|>

{SYSTEM_PROMPT}<|eot_id|><|start_header_id|>user<|end_header_id|>

{user_prompt}<|eot_id|><|start_header_id|>assistant<|end_header_id|>
"""

    try:
        result = subprocess.run(
            cmd,
            input=full_prompt,
            text=True,
            capture_output=True,
            timeout=600  # 10 minutes max
        )

        if result.returncode != 0:
            print(f"Error running Ollama: {result.stderr}")
            sys.exit(1)

        return _parse_model_output(result.stdout.strip())

    except subprocess.TimeoutExpired:
        print("Ollama timed out. Try with a smaller model or increase --max-tokens")
        sys.exit(1)


def generate_test_cases_lmstudio(
    markdown_content: str,
    model: str,
    temperature: float,
    max_tokens: int,
    base_url: str
) -> Dict[Any, Any]:
    """
    Send threat model to LM Studio and get structured test cases
    """
    user_prompt = textwrap.dedent(f"""\
    Here is the complete threat model and security analysis in Markdown format:

    --- THREAT MODEL START ---
    {markdown_content.strip()}
    --- THREAT MODEL END ---

    Based on the above threat model, generate a comprehensive set of penetration testing and security test cases.
    Focus on exploitable vulnerabilities, attack paths, and abuse cases.
    Be thorough, creative, and practical.

    Return ONLY valid JSON in the exact format specified. No explanations outside the JSON.
    """)

    print(f"Generating test cases using LM Studio with {model}... (this may take 1-3 minutes)")

    # LM Studio API request
    api_url = urljoin(base_url, "/v1/chat/completions")
    
    headers = {
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    try:
        response = requests.post(
            api_url,
            headers=headers,
            json=payload,
            timeout=600  # 10 minutes max
        )

        if response.status_code != 200:
            print(f"Error from LM Studio API: {response.status_code}")
            print(f"Response: {response.text}")
            sys.exit(1)

        response_data = response.json()
        raw_output = response_data["choices"][0]["message"]["content"]
        
        return _parse_model_output(raw_output)

    except requests.RequestException as e:
        print(f"Error connecting to LM Studio: {e}")
        sys.exit(1)


def _parse_model_output(raw_output: str) -> Dict[Any, Any]:
    """
    Parse the raw model output and extract JSON
    """
    # Try to extract JSON from output (LLMs sometimes add extra text)
    json_start = raw_output.find("{")
    json_end = raw_output.rfind("}") + 1
    
    if json_start == -1 or json_end == 0:
        print("No JSON found in model output")
        print("Raw output:")
        print(raw_output[:2000])
        sys.exit(1)

    json_str = raw_output[json_start:json_end]

    try:
        parsed = json.loads(json_str)
        print(f"Successfully generated {len(parsed.get('test_cases', []))} test cases!")
        return parsed
    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON: {e}")
        print("Attempted JSON:")
        print(json_str[:1000])
        sys.exit(1)


def generate_test_cases(
    markdown_content: str,
    model: str = DEFAULT_MODEL,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    provider: str = DEFAULT_PROVIDER,
    lmstudio_url: str = DEFAULT_LMSTUDIO_URL
) -> Dict[Any, Any]:
    """
    Generate test cases using the specified provider (Ollama or LM Studio)
    """
    if provider == "ollama":
        return generate_test_cases_ollama(markdown_content, model, temperature, max_tokens)
    elif provider == "lmstudio":
        return generate_test_cases_lmstudio(markdown_content, model, temperature, max_tokens, lmstudio_url)
    else:
        print(f"Unsupported provider: {provider}")
        sys.exit(1)


def save_outputs(data: Dict, output_dir: Path, timestamp: str | None = None):
    """Save both Markdown and JSON reports in timestamp directory"""
    # Create timestamp directory structure: test_cases/{timestamp}/
    if timestamp is None:
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Get script directory and create test_cases dir in parent
    script_dir = Path(__file__).resolve().parent
    test_cases_dir = script_dir.parent / "test_cases" / timestamp
    test_cases_dir.mkdir(parents=True, exist_ok=True)

    # JSON Report
    json_path = test_cases_dir / "security_test_cases.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    # Markdown Report
    md_path = test_cases_dir / "security_test_cases.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# Security & Penetration Test Cases\n\n")
        f.write(f"**Generated on:** {__import__('datetime').datetime.now():%Y-%m-%d %H:%M}\n")
        f.write(f"**Provider:** {args.provider.capitalize()}\n")
        f.write(f"**Model used:** {args.model}\n\n")

        summary = data.get("summary", {})
        f.write("## Summary\n")
        f.write(f"- Total Test Cases: {summary.get('total_tests', len(data.get('test_cases', [])))}\n")
        if "by_risk" in summary:
            f.write("- By Risk Level:\n")
            for level, count in summary["by_risk"].items():
                f.write(f"  - {level}: {count}\n")

        f.write("\n## Detailed Test Cases\n\n")
        for tc in data.get("test_cases", []):
            f.write(f"### {tc.get('id', 'TC-XXX')}: {tc.get('title', 'No title')}\n")
            f.write(f"- **Risk Level**: {tc.get('risk_level', 'Unknown')}\n")
            f.write(f"- **Category**: {tc.get('category', 'General')}\n")
            if tc.get('threat_id'):
                f.write(f"- **Threat ID**: {tc['threat_id']}\n")
            f.write(f"- **Objective**: {tc.get('objective', 'N/A')}\n\n")
            if tc.get('preconditions'):
                f.write("**Preconditions**:\n")
                for pc in tc['preconditions']:
                    f.write(f"- {pc}\n")
                f.write("\n")

            f.write("**Test Steps**:\n")
            for step in tc.get('steps', []):
                f.write(f"{step}\n")
            f.write("\n")

            f.write(f"**Expected Result**:\n{tc.get('expected_result', 'N/A')}\n\n")
            if tc.get('tools'):
                f.write(f"**Tools**: {', '.join(tc['tools'])}\n")
            if tc.get('references'):
                f.write(f"**References**: {', '.join(tc['references'])}\n")
            f.write("\n---\n\n")

    print(f"Reports saved to: {test_cases_dir.resolve()}")
    print(f"   → {json_path.name}")
    print(f"   → {md_path.name}")
    return test_cases_dir


def main():
    parser = argparse.ArgumentParser(
        description="Generate penetration test cases from threat model using Ollama",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s threat_model.md
  %(prog)s analysis.md --model llama3.1:70b --output my_tests
  %(prog)s report.md --temperature 0.1 --max-tokens 8000
  %(prog)s threat_model.md --provider lmstudio --model "llama-3.1-8b-instruct"
  %(prog)s analysis.md --provider lmstudio --lmstudio-url http://localhost:1234
        """.strip()
    )
    parser.add_argument("input", help="Path to threat model Markdown file")
    parser.add_argument("--provider", choices=["ollama", "lmstudio"], default=DEFAULT_PROVIDER,
                        help=f"AI provider to use (default: {DEFAULT_PROVIDER})")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Model to use (default: {DEFAULT_MODEL})")
    parser.add_argument("--lmstudio-url", default=DEFAULT_LMSTUDIO_URL,
                        help=f"LM Studio server URL (default: {DEFAULT_LMSTUDIO_URL})")
    parser.add_argument("--output", "-o", default="test_cases_output",
                        help="Output directory (default: test_cases_output)")
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)

    global args
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)

    print(f"{args.provider.capitalize()} Security Test Case Generator")
    print("="*50)

    # Provider-specific setup and checks
    if args.provider == "ollama":
        if not check_ollama_running():
            print("Error: Ollama is not running!")
            print("Start it with: ollama serve")
            sys.exit(1)
        pull_model_if_needed(args.model)
        
    elif args.provider == "lmstudio":
        if not check_lmstudio_running(args.lmstudio_url):
            print(f"Error: LM Studio is not running at {args.lmstudio_url}!")
            print("Start LM Studio and ensure the server is running.")
            sys.exit(1)
        
        # List available models for user reference
        available_models = get_lmstudio_models(args.lmstudio_url)
        if available_models:
            print(f"Available models: {', '.join(available_models)}")
            if args.model not in available_models:
                print(f"Warning: Model '{args.model}' not found in available models.")
                print("Make sure the model is loaded in LM Studio.")
        else:
            print("Could not retrieve available models. Proceeding anyway...")

    print(f"Reading threat model from: {input_path}")
    markdown_content = input_path.read_text(encoding="utf-8")
    print(f"Loaded {len(markdown_content):,} characters")

    # Generate test cases
    result = generate_test_cases(
        markdown_content,
        model=args.model,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        provider=args.provider,
        lmstudio_url=args.lmstudio_url
    )

    # Save results
    save_outputs(result, Path(args.output), timestamp=None)


if __name__ == "__main__":
    main()
