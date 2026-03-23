#!/usr/bin/env python3
"""
Security Test Case Generator using Ollama or LM Studio + Local LLMs
Generates penetration testing & security test cases from threat models.
Supports both Ollama and LM Studio as AI providers.

.. deprecated::
    This module is superseded by the LangGraph-based pipeline introduced in
    ``tc_graph.py`` / ``tc_runner.py``.  It is retained for backward
    compatibility but will be removed in a future release.

    Prefer::

        from app.ai_modules.test_case_generator.tc_runner import TestCaseRunner
        runner = TestCaseRunner(llm_config=LLMConfig(...))
        result = runner.run(input_report=report)   # or raw_markdown=...
"""

import warnings

warnings.warn(
    "gen_tc_from_threatmodel is deprecated and will be removed in a future release. "
    "Use app.ai_modules.test_case_generator.tc_runner.TestCaseRunner instead.",
    DeprecationWarning,
    stacklevel=2,
)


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
DEFAULT_MAX_TOKENS = 8000
DEFAULT_PROVIDER = "ollama"  # "ollama" or "lmstudio"
DEFAULT_LMSTUDIO_URL = "http://localhost:1234"  # Default LM Studio server URL

# Powerful system prompt for high-quality, machine-executable structured output
SYSTEM_PROMPT = textwrap.dedent("""\
You are a senior penetration tester and application security expert with 15+ years of experience.
Your task is to generate a comprehensive, realistic, and machine-executable list of security and penetration test cases based on the provided threat model.

Rules:
- Cover ALL identified threats and attack vectors
- Assign execution.mode: "automated" for tests that can run via a tool command, "manual" for others
- For automated tests include the tool name, docker_image, and command array (use {{base_url}} as placeholder for target URL)
- For manual tests include step-by-step instructions and a checklist
- preconditions must be structured objects, not plain strings
- assertions must specify type, operator, and expected value — no free-text
- Use STRIDE, OWASP Top 10, MITRE ATT\&CK where relevant
- Cover edge cases, boundary conditions, and abuse scenarios

Output ONLY valid JSON matching this exact schema (no markdown, no explanations):
{
  "meta": {
    "schema_version": "2.0",
    "execution": {
      "parallel": false,
      "timeout_per_test_seconds": 120,
      "network": "isolated"
    }
  },
  "test_cases": [
    {
      "id": "TC-001",
      "title": "Short descriptive title",
      "threat_id": "T1",
      "category": "Authentication | Authorization | Input Validation | etc.",
      "risk_level": "Critical | High | Medium | Low",
      "objective": "What are we testing and why it matters",
      "execution": {
        "mode": "automated",
        "tool": {
          "name": "sqlmap | curl | nmap | nikto | burpsuite | etc.",
          "docker_image": "tool/image:tag",
          "command": ["tool", "--flag", "{{base_url}}/path", "--output-dir", "/results"]
        }
      },
      "preconditions": [
        {"type": "http_check", "url": "{{base_url}}/health", "expected_status": 200}
      ],
      "assertions": [
        {"type": "exit_code", "operator": "eq", "expected": 0},
        {"type": "output_contains", "value": "not injectable", "fail_if_found": false},
        {"type": "http_response_code", "operator": "not_in", "expected": [500]}
      ],
      "references": ["OWASP ASVS 2.1.1", "CWE-89"]
    },
    {
      "id": "TC-M01",
      "title": "Manual Verification - example",
      "threat_id": "T2",
      "category": "Configuration",
      "risk_level": "Medium",
      "objective": "Verify a control that requires human judgment",
      "execution": {
        "mode": "manual",
        "instructions": ["Step 1...", "Step 2..."],
        "checklist": ["Item to verify 1", "Item to verify 2"]
      },
      "preconditions": [],
      "assertions": [],
      "references": ["CWE-16"]
    }
  ],
  "summary": {
    "total_tests": 10,
    "by_risk": {"Critical": 2, "High": 4, "Medium": 3, "Low": 1},
    "coverage": ["Authentication", "Authorization", "Input Validation"]
  }
}
""").strip()


def check_ollama_running() -> bool:
    """Check if Ollama is running and accessible via HTTP (works in Docker / without CLI)"""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def pull_model_if_needed(model: str):
    """Check if model is available via Ollama HTTP API (no CLI required)"""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = [m["name"] for m in response.json().get("models", [])]
            base = model.split(":")[0]
            if not any(base in m for m in models):
                print(f"Warning: model '{model}' not found in Ollama. Available: {models}")
    except Exception as e:
        print(f"Could not check Ollama models: {e}")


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
    Send threat model to Ollama HTTP API and get structured test cases.
    Uses the REST API — no CLI binary required (works in Docker).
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

    print(f"Generating test cases using Ollama HTTP API with {model}...")

    payload = {
        "model": model,
        "prompt": f"{SYSTEM_PROMPT}\n\n{user_prompt}",
        "stream": False,
        "format": "json",   # Ollama JSON-mode: forces valid JSON output (works with most models)
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            "repeat_penalty": 1.1,
        }
    }

    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json=payload,
            timeout=600
        )
        if response.status_code != 200:
            raise RuntimeError(f"Ollama API returned {response.status_code}: {response.text[:500]}")

        raw_output = response.json().get("response", "")
        return _parse_model_output(raw_output)

    except requests.RequestException as e:
        raise RuntimeError(f"Ollama HTTP request failed: {e}") from e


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
            timeout=600
        )

        if response.status_code != 200:
            raise RuntimeError(f"LM Studio API returned {response.status_code}: {response.text[:500]}")

        response_data = response.json()
        raw_output = response_data["choices"][0]["message"]["content"]

        return _parse_model_output(raw_output)

    except requests.RequestException as e:
        raise RuntimeError(f"Error connecting to LM Studio: {e}") from e


def _parse_model_output(raw_output: str) -> Dict[Any, Any]:
    """
    Parse the raw model output and extract JSON.
    Handles markdown code fences, <think> blocks, and stray text around the JSON.
    """
    import re

    text = raw_output

    # 1. Strip <think>...</think> blocks (Qwen-style reasoning)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)

    # 2. Extract content from ```json ... ``` or ``` ... ``` fences
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence_match:
        text = fence_match.group(1).strip()

    # 3. Find the outermost JSON object (handles text before/after)
    #    Walk forward to find first '{', then track depth to find matching '}'
    start = text.find("{")
    if start == -1:
        print(f"[parse] No JSON object found. Raw preview:\n{raw_output[:600]}")
        raise ValueError(f"No JSON object found in model output. Preview: {raw_output[:300]}")

    depth = 0
    end = -1
    in_string = False
    escape_next = False
    for i, ch in enumerate(text[start:], start=start):
        if escape_next:
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end == -1:
        # Truncated JSON — attempt repair instead of failing
        print(f"[parse] Unbalanced JSON braces (truncated output). Attempting repair...")
        json_str = text[start:]  # take everything from first '{' to end
    else:
        json_str = text[start:end]

    # 4. Strip control characters
    json_str = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", json_str)

    # 5. Attempt direct parse
    try:
        parsed = json.loads(json_str)
        print(f"Successfully generated {len(parsed.get('test_cases', []))} test cases!")
        return parsed
    except json.JSONDecodeError:
        pass

    # 6. Repair truncated JSON
    repaired = _repair_truncated_json(json_str)
    try:
        parsed = json.loads(repaired)
        tc_count = len(parsed.get("test_cases", []))
        print(f"Successfully generated {tc_count} test cases (after truncation repair)!")
        return parsed
    except json.JSONDecodeError as e:
        print(f"[parse] JSON decode failed after repair: {e}")

    # 7. Last resort: extract individual test case objects via regex
    tc_objects = _extract_partial_test_cases(json_str)
    if tc_objects:
        print(f"Successfully extracted {len(tc_objects)} partial test cases via regex fallback!")
        return {
            "meta": {"schema_version": "2.0", "partial": True},
            "test_cases": tc_objects,
            "summary": {
                "total_tests": len(tc_objects),
                "by_risk": {},
                "coverage": [],
                "note": "Partial extraction — model output was truncated"
            }
        }

    print(f"[parse] All parse attempts failed. Raw preview:\n{json_str[:800]}")
    raise ValueError(
        f"Failed to parse JSON from model output (even after repair). "
        f"Preview: {json_str[:300]}"
    )


def _repair_truncated_json(s: str) -> str:
    """
    Attempt to repair truncated JSON by:
    1. Closing any open string literal
    2. Removing trailing incomplete key-value pairs
    3. Removing trailing commas
    4. Closing open brackets and braces in the correct order
    """
    import re as _re

    # --- Step 1: close any dangling open string ---
    # Count unescaped quotes
    in_str = False
    escape = False
    last_quote_pos = -1
    for i, ch in enumerate(s):
        if escape:
            escape = False
            continue
        if ch == '\\':
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            last_quote_pos = i
    if in_str:
        # We're inside an unclosed string. Close it.
        s += '"'

    # --- Step 2: strip trailing partial key-value noise ---
    # e.g.  ..."title": "Some incompl
    # After closing the string above, we might have:  ..."title": "Some incompl"
    # Remove any trailing pair that looks incomplete (a key without a value, etc.)
    # A simple heuristic: strip trailing content after a trailing comma
    stripped = s.rstrip()

    # Remove trailing characters that aren't valid JSON closers
    # Walk backwards and remove until we hit something structurally valid
    while stripped and stripped[-1] not in ']}"0123456789truefalsn':
        stripped = stripped[:-1].rstrip()

    if stripped:
        s = stripped

    # --- Step 3: remove trailing commas ---
    s = _re.sub(r',\s*([}\]])', r'\1', s)
    # Also remove a trailing comma at the very end before we add closers
    s = _re.sub(r',\s*$', '', s)

    # --- Step 4: balance brackets and braces ---
    stack = []
    in_str2 = False
    esc2 = False
    for ch in s:
        if esc2:
            esc2 = False
            continue
        if ch == '\\' and in_str2:
            esc2 = True
            continue
        if ch == '"':
            in_str2 = not in_str2
            continue
        if in_str2:
            continue
        if ch == '{':
            stack.append('}')
        elif ch == '[':
            stack.append(']')
        elif ch in '}]':
            if stack and stack[-1] == ch:
                stack.pop()

    # Close everything that's still open (in reverse order)
    s += ''.join(reversed(stack))

    return s


def _extract_partial_test_cases(raw: str) -> list:
    """
    Last-resort extractor: use regex to find complete test-case JSON objects
    even if the surrounding structure is broken.
    """
    import re as _re
    results = []

    # Find patterns like {"id": "TC-...", ... } that look like test case objects
    # We look for objects that have at least 'id' and 'title' fields
    pattern = _re.compile(r'\{[^{}]*"id"\s*:\s*"TC-\d+[^{}]*"title"\s*:[^{}]*\}', _re.DOTALL)

    for match in pattern.finditer(raw):
        try:
            obj = json.loads(match.group())
            if "id" in obj and "title" in obj:
                # Ensure required fields
                obj.setdefault("risk_level", "Medium")
                obj.setdefault("category", "General")
                obj.setdefault("objective", "")
                results.append(obj)
        except json.JSONDecodeError:
            continue

    # If simple regex didn't work, try a depth-aware approach for nested objects
    if not results:
        results = _extract_nested_test_cases(raw)

    return results


def _extract_nested_test_cases(raw: str) -> list:
    """
    Depth-aware extraction: find objects in the `test_cases` array
    even when they contain nested objects/arrays.
    """
    results = []
    # Find the start of the test_cases array
    tc_start = raw.find('"test_cases"')
    if tc_start == -1:
        return results

    arr_start = raw.find('[', tc_start)
    if arr_start == -1:
        return results

    # Walk through and extract each top-level object in the array
    i = arr_start + 1
    while i < len(raw):
        # Skip whitespace and commas
        while i < len(raw) and raw[i] in ' \t\n\r,':
            i += 1
        if i >= len(raw) or raw[i] == ']':
            break
        if raw[i] != '{':
            i += 1
            continue

        # Found start of an object — track depth
        obj_start = i
        depth = 0
        in_s = False
        esc = False
        obj_end = -1
        for j in range(i, len(raw)):
            ch = raw[j]
            if esc:
                esc = False
                continue
            if ch == '\\' and in_s:
                esc = True
                continue
            if ch == '"':
                in_s = not in_s
                continue
            if in_s:
                continue
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    obj_end = j + 1
                    break

        if obj_end != -1:
            obj_str = raw[obj_start:obj_end]
            try:
                obj = json.loads(obj_str)
                if isinstance(obj, dict) and "id" in obj:
                    obj.setdefault("risk_level", "Medium")
                    obj.setdefault("category", "General")
                    obj.setdefault("title", obj.get("id", "Unknown"))
                    results.append(obj)
            except json.JSONDecodeError:
                pass
            i = obj_end
        else:
            # This object was also truncated — try to repair just this one
            obj_str = raw[obj_start:]
            repaired_obj = _repair_truncated_json(obj_str)
            # Only take the first object from repaired
            try:
                first_brace = repaired_obj.find('}')
                # Actually re-parse with our repair
                obj = json.loads(repaired_obj)
                if isinstance(obj, dict) and "id" in obj:
                    obj.setdefault("risk_level", "Medium")
                    obj.setdefault("category", "General")
                    obj.setdefault("title", obj.get("id", "Unknown"))
                    results.append(obj)
            except (json.JSONDecodeError, Exception):
                pass
            break  # No more complete objects after a truncated one

    return results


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
