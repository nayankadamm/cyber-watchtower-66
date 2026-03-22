#!/usr/bin/env python3
"""
tc_agent.py — Goal-oriented Reflexion Agent Pipeline for Security Test Case Generation

Three independent agents following a generate → validate → repair loop:
  ThreatModelAgent      — produces a validated Markdown threat model
  TestCaseAgent         — produces validated JSON test cases from a threat model
  ScanResultParserAgent — normalises raw scanner JSON to the common envelope schema

Each agent integrates with AIJobManager so it can be tracked as an independent async job.
Backend-agnostic: uses the same multi-backend LLM dispatch as UniversalThreatModeler.

CLI usage:
  python tc_agent.py threat-model architecture.md --backend ollama --model llama3.1:8b
  python tc_agent.py test-cases threat_model.md   --backend ollama -o test_cases.json
  python tc_agent.py parse-scan <scan_id>          --backend ollama
"""

import abc
import json
import re
import textwrap
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, field_validator, model_validator
from typing import Literal

# ─────────────────────────────────────────────────────────────────────────────
# Optional cloud-SDK guards — same pattern as UniversalThreatModeler
# ─────────────────────────────────────────────────────────────────────────────

HAS_OPENAI = False
try:
    import openai as _openai_lib        # type: ignore
    HAS_OPENAI = True
except ImportError:
    pass

HAS_ANTHROPIC = False
try:
    import anthropic as _anthropic_lib  # type: ignore
    HAS_ANTHROPIC = True
except ImportError:
    pass

HAS_GEMINI = False
try:
    import google.generativeai as _genai_lib  # type: ignore
    HAS_GEMINI = True
except ImportError:
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Pydantic validation schemas
# ─────────────────────────────────────────────────────────────────────────────

class _TCTool(BaseModel):
    name: str
    docker_image: Optional[str] = None
    command: Optional[List[str]] = None


class _TCExecution(BaseModel):
    mode: Literal["automated", "manual"]
    tool: Optional[_TCTool] = None
    instructions: Optional[List[str]] = None
    checklist: Optional[List[str]] = None


class _TCAssertion(BaseModel):
    type: str
    operator: Optional[str] = None
    expected: Optional[Any] = None
    value: Optional[Any] = None
    fail_if_found: Optional[bool] = None


class _TCPrecondition(BaseModel):
    type: str
    url: Optional[str] = None
    expected_status: Optional[int] = None


class TestCaseSchema(BaseModel):
    id: str
    title: str
    risk_level: Literal["Critical", "High", "Medium", "Low"]
    execution: _TCExecution
    assertions: List[_TCAssertion] = []
    preconditions: List[_TCPrecondition] = []
    category: str = "General"
    objective: str = ""
    threat_id: Optional[str] = None
    references: List[str] = []

    @model_validator(mode="after")
    def automated_must_have_command(self) -> "TestCaseSchema":
        if (
            self.execution.mode == "automated"
            and (
                self.execution.tool is None
                or not self.execution.tool.command
            )
        ):
            raise ValueError(
                f"Test case {self.id}: mode=automated must have execution.tool.command[]"
            )
        return self


class _ScanVulnerability(BaseModel):
    severity: Literal["critical", "high", "medium", "low", "info"]
    title: str
    description: str = ""
    recommendation: str = ""
    port: Optional[int] = None
    service: Optional[str] = None
    cve_id: Optional[str] = None

    @field_validator("severity", mode="before")
    @classmethod
    def normalise_severity(cls, v: str) -> str:
        return str(v).lower()

    @field_validator("cve_id", mode="before")
    @classmethod
    def validate_cve(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if re.match(r"CVE-\d{4}-\d{4,}", str(v)):
            return v
        return None  # clear malformed CVE IDs silently


class ScanResultSchema(BaseModel):
    scan_id: str
    target: str
    scan_type: str
    status: str
    vulnerabilities: List[_ScanVulnerability] = []
    summary: Dict[str, Any] = {}


# ─────────────────────────────────────────────────────────────────────────────
# BaseReflectionAgent
# ─────────────────────────────────────────────────────────────────────────────

class BaseReflectionAgent(abc.ABC):
    """
    Abstract base implementing the Reflexion loop:

        generate → validate → (on errors) build_repair_prompt → generate → …

    Up to max_retries attempts. Each retry posts a targeted repair prompt so
    only the failing elements are addressed, keeping token cost low.
    Backend-agnostic: delegates to _call_llm() which mirrors UniversalThreatModeler.
    """

    def __init__(
        self,
        backend: str = "ollama",
        model: str = "llama3.1:8b",
        ollama_url: str = "http://localhost:11434",
        lmstudio_url: str = "http://localhost:1234",
        api_key: str = "",
        azure_url: str = "",
        max_retries: int = 3,
        temperature: float = 0.3,
        max_tokens: int = 8000,
        job_id: Optional[str] = None,
    ):
        self.backend = backend.lower()
        self.model = model
        self.ollama_url = ollama_url
        self.lmstudio_url = lmstudio_url
        self.api_key = api_key
        self.azure_url = azure_url
        self.max_retries = max_retries
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.job_id = job_id  # Optional — for AIJobManager progress updates

        # Lazy-init cloud SDK clients
        self._openai_client = None
        self._anthropic_client = None
        self._gemini_model_obj = None

    # ── Abstract interface ─────────────────────────────────────────────────────

    @abc.abstractmethod
    def _generate(self, input_data: Any) -> str:
        """Call the LLM and return raw string output."""

    @abc.abstractmethod
    def _validate(self, output: str) -> List[str]:
        """
        Validate the output. Returns a list of error strings.
        An empty list means the output is valid.
        """

    @abc.abstractmethod
    def _build_repair_prompt(self, previous_output: str, errors: List[str]) -> str:
        """
        Build a targeted repair prompt given the previous output and error list.
        Should ask the LLM to fix ONLY the failing parts.
        """

    @abc.abstractmethod
    def _parse_final(self, output: str) -> Any:
        """Convert the validated raw string into the final structured result."""

    # ── Reflexion loop ──────────────────────────────────────────────────────────

    def run(self, input_data: Any) -> Dict[str, Any]:
        """
        Execute the reflexion loop. Returns:
            { "success": bool, "result": <parsed>, "retries": int,
              "errors": [...last_errors], "agent": str }

        Posts retry diagnostics to AIJobManager partial_content if job_id is set.
        """
        last_output = ""
        last_errors: List[str] = []
        first_attempt_raw: str = ""  # preserved for manual repair / re-upload

        for attempt in range(1, self.max_retries + 1):
            self._log(f"Attempt {attempt}/{self.max_retries}")

            if attempt == 1:
                raw = self._generate(input_data)
                first_attempt_raw = raw  # capture before any repair loop
            else:
                repair_prompt = self._build_repair_prompt(last_output, last_errors)
                self._progress(
                    f"Retry {attempt - 1}/{self.max_retries - 1}: "
                    + "; ".join(last_errors[:3])
                    + (f" (+{len(last_errors) - 3} more)" if len(last_errors) > 3 else "")
                )
                raw = self._call_llm(repair_prompt)

            last_output = raw
            errors = self._validate(raw)

            if not errors:
                self._log(f"Validated on attempt {attempt}")
                self._progress(f"Completed after {attempt} attempt(s)")
                return {
                    "success": True,
                    "result": self._parse_final(raw),
                    "retries": attempt - 1,
                    "errors": [],
                    "agent": self.__class__.__name__,
                    "raw_output": first_attempt_raw,
                }

            last_errors = errors
            self._log(f"Validation failed ({len(errors)} errors): {errors[:3]}")

        # All retries exhausted — return best-effort parse
        self._progress("Max retries reached — returning best-effort result")
        try:
            best_effort = self._parse_final(last_output)
        except Exception:
            best_effort = None

        return {
            "success": False,
            "result": best_effort,
            "retries": self.max_retries,
            "errors": last_errors,
            "agent": self.__class__.__name__,
            "raw_output": first_attempt_raw,
        }

    # ── Unified LLM caller ──────────────────────────────────────────────────────

    def _call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Backend-agnostic LLM call with automatic <think> block stripping."""
        return self._strip_think_blocks(self._dispatch_llm(prompt, system_prompt))

    def _dispatch_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Backend-agnostic LLM call. Mirrors the dispatch of
        UniversalThreatModeler.generate_analysis() so the same backends are
        supported without duplicating configuration logic.
        """
        import requests  # noqa: PLC0415 — local import keeps module lightweight

        if self.backend == "ollama":
            full = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            resp = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": self.temperature,
                        "num_predict": self.max_tokens,
                    },
                },
                timeout=600,
            )
            resp.raise_for_status()
            return resp.json().get("response", "")

        elif self.backend == "lmstudio":
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            payload: Dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "stream": False,
            }
            # LMStudio uses json_schema (not json_object like OpenAI).
            # We pass a permissive {"type":"object"} schema so the model
            # is grammar-constrained to output a valid JSON object without
            # needing to enumerate every property.
            if getattr(self, "_json_mode", False):
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "result",
                        "strict": False,
                        "schema": {"type": "object"},
                    },
                }
            resp = requests.post(
                f"{self.lmstudio_url}/v1/chat/completions",
                json=payload,
                # Use a (connect, read) tuple — large read timeout prevents
                # "Client disconnected" when LMStudio is still ingesting a big
                # prompt before it starts generating tokens.
                timeout=(30, 900),
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

        elif self.backend == "openai":
            if not HAS_OPENAI:
                raise RuntimeError("openai package not installed (pip install openai)")
            if self._openai_client is None:
                self._openai_client = _openai_lib.OpenAI(api_key=self.api_key)
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            kwargs_extra: Dict[str, Any] = {}
            if getattr(self, "_json_mode", False):
                kwargs_extra["response_format"] = {"type": "json_object"}
            resp = self._openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                **kwargs_extra,
            )
            return resp.choices[0].message.content

        elif self.backend == "anthropic":
            if not HAS_ANTHROPIC:
                raise RuntimeError("anthropic package not installed (pip install anthropic)")
            if self._anthropic_client is None:
                self._anthropic_client = _anthropic_lib.Anthropic(api_key=self.api_key)
            kwargs: Dict[str, Any] = {}
            if system_prompt:
                kwargs["system"] = system_prompt
            resp = self._anthropic_client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": prompt}],
                **kwargs,
            )
            return resp.content[0].text

        elif self.backend == "gemini":
            if not HAS_GEMINI:
                raise RuntimeError("google-generativeai package not installed")
            if self._gemini_model_obj is None:
                _genai_lib.configure(api_key=self.api_key)
                self._gemini_model_obj = _genai_lib.GenerativeModel(self.model)
            full = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            resp = self._gemini_model_obj.generate_content(full)
            return resp.text

        elif self.backend in ("azure", "openrouter", "copilot"):
            if not HAS_OPENAI:
                raise RuntimeError("openai package not installed (pip install openai)")
            base_url_map = {
                "openrouter": "https://openrouter.ai/api/v1",
                "copilot": "https://models.inference.ai.azure.com",
            }
            base_url = (
                self.azure_url
                if self.backend == "azure"
                else base_url_map.get(self.backend)
            )
            if self._openai_client is None:
                self._openai_client = _openai_lib.OpenAI(
                    api_key=self.api_key, base_url=base_url
                )
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            resp = self._openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            return resp.choices[0].message.content

        else:
            raise ValueError(f"Unsupported backend: {self.backend!r}")

    # ── Helpers ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _strip_think_blocks(text: str) -> str:
        """Remove <think>…</think> reasoning traces (Qwen/DeepSeek/etc.).

        Handles:
        - Complete pairs: <think>…</think>
        - Orphaned opening tag (model output was cut off mid-thought)
        - Case-insensitive tag names
        """
        # Complete blocks
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
        # Orphaned opening tag with no closing tag (truncated generation)
        text = re.sub(r"<think>.*$", "", text, flags=re.DOTALL | re.IGNORECASE)
        return text.strip()

    def _log(self, msg: str) -> None:
        print(f"[{self.__class__.__name__}] {msg}", flush=True)

    def _progress(self, msg: str) -> None:
        """Post a progress note to AIJobManager if a job_id is set."""
        try:
            from app.services.ai_job_manager import ai_job_manager  # noqa: PLC0415
            if self.job_id:
                ai_job_manager.append_job_partial(self.job_id, f"\n\n[agent] {msg}")
        except ImportError:
            pass  # Running standalone outside the FastAPI application context
        self._log(msg)


# ─────────────────────────────────────────────────────────────────────────────
# ThreatModelAgent  (Stage 1)
# ─────────────────────────────────────────────────────────────────────────────

_TM_REQUIRED_SECTIONS = [
    "SPOOFING",
    "TAMPERING",
    "REPUDIATION",
    "INFORMATION DISCLOSURE",
    "DENIAL OF SERVICE",
    "ELEVATION OF PRIVILEGE",
    "MITIGATION",
]

_TM_SYSTEM_PROMPT = textwrap.dedent("""\
    You are an expert cybersecurity architect and threat modeling specialist.
    Produce a comprehensive STRIDE threat model in Markdown format.

    Required sections:
    ## ARCHITECTURE OVERVIEW
    ## STRIDE THREAT ANALYSIS
      ### SPOOFING THREATS
      ### TAMPERING THREATS
      ### REPUDIATION THREATS
      ### INFORMATION DISCLOSURE THREATS
      ### DENIAL OF SERVICE THREATS
      ### ELEVATION OF PRIVILEGE THREATS
    ## TOP PRIORITY THREATS
    ## MITIGATION STRATEGIES
    ## SECURITY REQUIREMENTS

    Assign explicit risk levels (High / Medium / Low) to each threat.
    Be specific to the provided architecture — no generic advice.
""").strip()


class ThreatModelAgent(BaseReflectionAgent):
    """
    Stage 1 — Generate and validate a STRIDE threat model Markdown report.

    Input:  architecture description string (or a pre-built framework prompt)
    Output: validated Markdown threat model string

    When skip_system_prompt=True the input_data is treated as a fully-formed
    prompt (built by UniversalThreatModeler.create_framework_prompt) and no
    system prompt is prepended.

    analysis_mode controls which validation rules apply:
      - "matrix"   : checks for ≥3 Component: lines
      - "diagram"  : checks for Mermaid graph code
      - all others : checks for risk-level mentions
    """

    def __init__(self, skip_system_prompt: bool = False, analysis_mode: str = "comprehensive", **kwargs):
        super().__init__(**kwargs)
        self._skip_system_prompt = skip_system_prompt
        self._analysis_mode = analysis_mode

    def _generate(self, input_data: str) -> str:
        sp = None if self._skip_system_prompt else _TM_SYSTEM_PROMPT
        return self._call_llm(input_data, system_prompt=sp)

    def _validate(self, output: str) -> List[str]:
        errors = []

        if self._analysis_mode == "matrix":
            # Expect at least 3 Component: lines
            component_lines = re.findall(r"^Component:", output, re.MULTILINE)
            if len(component_lines) < 3:
                errors.append(
                    f"Too few component rows (found {len(component_lines)}, need ≥ 3). "
                    "Each line must start with 'Component:'"
                )

        elif self._analysis_mode == "diagram":
            # Expect a Mermaid code block or bare graph/flowchart keyword
            if not re.search(r"```mermaid|graph\s+[A-Z]{1,2}|flowchart\s+[A-Z]{1,2}", output, re.IGNORECASE):
                errors.append("No Mermaid diagram found. Output must contain a ```mermaid code block.")

        else:
            if not self._skip_system_prompt:
                upper = output.upper()
                for section in _TM_REQUIRED_SECTIONS:
                    if section not in upper:
                        errors.append(f"Missing section: {section}")

            # Broad risk-level check: match both 'High risk' and 'Risk: High' variants
            risk_matches = re.findall(
                r"\b(?:high|medium|low)\s+risk\b|\bRisk:\s*(?:High|Medium|Low)\b",
                output, re.IGNORECASE
            )
            if len(risk_matches) < 3:
                errors.append(
                    f"Too few risk-level mentions (found {len(risk_matches)}, need ≥ 3)"
                )

        return errors

    def _build_repair_prompt(self, previous_output: str, errors: List[str]) -> str:
        error_list = "\n".join(f"  - {e}" for e in errors)
        if self._analysis_mode == "matrix":
            return textwrap.dedent(f"""\
                The threat matrix output is INCOMPLETE. Fix the issues below.
                Each line MUST follow this exact format:
                Component: [Name], Threats: [S,T,R,I,D,E letters], Risk: [High/Medium/Low]

                Issues:
                {error_list}

                Previous output:
                {previous_output}

                Return ONLY the Component lines, one per line.
            """).strip()
        elif self._analysis_mode == "diagram":
            return textwrap.dedent(f"""\
                The Mermaid security diagram is INVALID. Fix the issues below.

                Issues:
                {error_list}

                Previous output:
                {previous_output}

                Return ONLY a valid ```mermaid code block, nothing else.
            """).strip()
        else:
            return textwrap.dedent(f"""\
                The following threat model is INCOMPLETE. Fix ONLY the listed issues and
                return the full corrected Markdown document.

                Issues to fix:
                {error_list}

                Previous (incomplete) threat model:
                {previous_output}

                Return the complete, corrected Markdown threat model.
            """).strip()

    def _parse_final(self, output: str) -> str:
        if self._analysis_mode == "matrix":
            return self._format_matrix_markdown(output)
        elif self._analysis_mode == "diagram":
            return self._format_diagram_markdown(output)
        return output.strip()

    @staticmethod
    def _format_matrix_markdown(raw: str) -> str:
        """Parse Component: lines from LLM output and render a Markdown table."""
        components = []
        for line in raw.splitlines():
            line = line.strip()
            if "Component:" in line and "Threats:" in line and "Risk:" in line:
                try:
                    name = line.split("Component:")[1].split(",")[0].strip()
                    threats_section = line.split("Threats:")[1].split("Risk:")[0]
                    threat_letters = [c for c in ["S","T","R","I","D","E"] if c in threats_section]
                    risk_text = line.split("Risk:")[1].strip().split()[0].rstrip(",")
                    components.append({"name": name, "threats": threat_letters, "risk": risk_text})
                except (IndexError, ValueError):
                    continue
        if not components:
            return raw.strip()
        lines = [
            "## 📊 THREAT MATRIX (STRIDE vs Components)", "",
            "| Component | S | T | R | I | D | E | Risk |",
            "|-----------|---|---|---|---|---|---|------|",
        ]
        for c in components:
            row = f"| {c['name']} |"
            for cat in ["S","T","R","I","D","E"]:
                row += f" {'✓' if cat in c['threats'] else '·'} |"
            row += f" {c['risk']} |"
            lines.append(row)
        lines += ["", "**Legend:** S=Spoofing, T=Tampering, R=Repudiation, I=Info Disclosure, D=DoS, E=Elevation"]
        return "\n".join(lines)

    @staticmethod
    def _format_diagram_markdown(raw: str) -> str:
        """Extract mermaid code from LLM output and wrap with a section header."""
        import re as _re
        m = _re.search(r"```mermaid\n(.*?)\n```", raw, _re.DOTALL)
        if m:
            code = m.group(1).strip()
        elif _re.search(r"graph\s+[A-Z]{1,2}|flowchart\s+[A-Z]{1,2}", raw, _re.IGNORECASE):
            code = raw.strip()
        else:
            return raw.strip()
        return f"## 🏗️ SECURITY ARCHITECTURE DIAGRAM\n\n```mermaid\n{code}\n```"


# ─────────────────────────────────────────────────────────────────────────────
# TestCaseAgent  (Stage 2)
# ─────────────────────────────────────────────────────────────────────────────

_TC_SYSTEM_PROMPT = textwrap.dedent("""\
    You are a senior penetration tester and application security expert with 15+ years of experience.
    Your task is to generate a comprehensive, realistic, and machine-executable list of security and
    penetration test cases based on the provided threat model.

    Rules:
    - Cover ALL identified threats and attack vectors
    - Assign execution.mode: "automated" for tests that can run via a tool command, "manual" for others
    - For automated tests include the tool name, docker_image, and command array
      (use {{base_url}} as placeholder for target URL)
    - For manual tests include step-by-step instructions and a checklist
    - preconditions must be structured objects, not plain strings
    - assertions must specify type, operator, and expected value — no free-text
    - Use STRIDE, OWASP Top 10, MITRE ATT&CK where relevant

    Output ONLY valid JSON matching this exact schema (no markdown, no explanations):
    {
      "meta": {
        "schema_version": "2.0",
        "execution": {"parallel": false, "timeout_per_test_seconds": 120, "network": "isolated"}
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
              "name": "sqlmap",
              "docker_image": "sqlmap/sqlmap:latest",
              "command": ["sqlmap", "-u", "{{base_url}}", "--batch", "--output-dir", "/results"]
            }
          },
          "preconditions": [
            {"type": "http_check", "url": "{{base_url}}/health", "expected_status": 200}
          ],
          "assertions": [
            {"type": "exit_code", "operator": "eq", "expected": 0}
          ],
          "references": ["OWASP ASVS 2.1.1", "CWE-89"]
        }
      ],
      "summary": {
        "total_tests": 1,
        "by_risk": {"Critical": 0, "High": 1, "Medium": 0, "Low": 0},
        "coverage": ["Authentication"]
      }
    }
""").strip()


class TestCaseAgent(BaseReflectionAgent):
    """
    Stage 2 — Generate and validate JSON test cases from a threat model.

    Input:  threat model Markdown string
    Output: validated test-cases dict (mirrors gen_tc_from_threatmodel schema v2.0)
    """

    # Signal to _call_llm that JSON-mode enforcement should be requested
    _json_mode = True

    def _generate(self, input_data: str) -> str:
        user_prompt = textwrap.dedent(f"""\
            Here is the complete threat model:

            --- THREAT MODEL START ---
            {input_data.strip()}
            --- THREAT MODEL END ---

            Generate a comprehensive set of penetration testing and security test cases.
            Return ONLY valid JSON in the exact format specified. No explanations outside the JSON.
        """)
        return self._call_llm(user_prompt, system_prompt=_TC_SYSTEM_PROMPT)

    def _validate(self, output: str) -> List[str]:
        errors = []
        try:
            data = self._extract_json(output)
        except (ValueError, json.JSONDecodeError) as exc:
            return [f"JSON parse error: {exc}"]

        test_cases = data.get("test_cases")
        if not test_cases:
            return ["test_cases array is missing or empty"]

        for tc in test_cases:
            tc_id = tc.get("id", "UNKNOWN")
            try:
                TestCaseSchema(**tc)
            except Exception as exc:
                errors.append(f"{tc_id}: {exc}")

        return errors

    def _build_repair_prompt(self, previous_output: str, errors: List[str]) -> str:
        error_list = "\n".join(f"  - {e}" for e in errors)

        # Extract the affected TC IDs so the LLM knows exactly what to fix
        affected_ids = sorted(
            {e.split(":")[0].strip() for e in errors if re.match(r"TC-", e)}
        )
        id_hint = (
            f"Only fix test cases: {', '.join(affected_ids)}. "
            "Keep all other test cases exactly as they are."
            if affected_ids
            else "Review and fix the entire test_cases array."
        )

        return textwrap.dedent(f"""\
            The following JSON test cases have validation errors. {id_hint}

            Errors:
            {error_list}

            Previous JSON output (may be truncated or partially invalid):
            {previous_output}

            Return ONLY the corrected, complete JSON object matching the schema.
            Do not include any explanations outside the JSON.
        """).strip()

    def _parse_final(self, output: str) -> Dict[str, Any]:
        return self._extract_json(output)

    @staticmethod
    def _extract_json(text: str) -> Dict[str, Any]:
        """
        Full 5-fallback JSON extraction pipeline (mirrors gen_tc_from_threatmodel):
        1. Strip <think> blocks and ``` fences
        2. Find + parse outermost JSON object
        3. Try direct json.loads after stripping control chars
        4. Attempt truncation repair (_repair_json)
        5. Last resort: regex-based partial TC extraction (_extract_partial)
        """
        # 1. Strip <think>…</think>
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        # Strip ```json … ``` fences
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if fence:
            text = fence.group(1).strip()

        # 2. Find outermost { … }
        start = text.find("{")
        if start == -1:
            raise ValueError("No JSON object found in output")

        depth = 0
        end = -1
        in_str = False
        esc = False
        for i, ch in enumerate(text[start:], start=start):
            if esc:          esc = False;  continue
            if ch == "\\" and in_str: esc = True; continue
            if ch == '"':    in_str = not in_str; continue
            if in_str:       continue
            if ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0: end = i + 1; break

        json_str = text[start:end] if end != -1 else text[start:]

        # 3. Strip control chars + direct parse
        json_str = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", json_str)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        # 4. Truncation repair
        repaired = TestCaseAgent._repair_json(json_str)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            pass

        # 5. Partial extraction
        partials = TestCaseAgent._extract_partial(json_str)
        if partials:
            return {
                "meta": {"schema_version": "2.0", "partial": True},
                "test_cases": partials,
                "summary": {
                    "total_tests": len(partials),
                    "by_risk": {},
                    "coverage": [],
                    "note": "Partial extraction — model output was truncated",
                },
            }

        raise ValueError(f"All JSON parse strategies failed. Preview: {json_str[:300]}")

    @staticmethod
    def _repair_json(s: str) -> str:
        """Repair truncated JSON: close open strings, remove trailing noise, balance braces."""
        # Close open string
        in_str = False
        esc = False
        for ch in s:
            if esc:      esc = False; continue
            if ch == "\\": esc = True; continue
            if ch == '"': in_str = not in_str
        if in_str:
            s += '"'

        # Strip trailing partial key/value noise (walk back to last valid closer)
        s = s.rstrip()
        while s and s[-1] not in ']}"}0123456789truefalsn':
            s = s[:-1].rstrip()

        # Remove trailing commas
        s = re.sub(r",\s*([}\]])", r"\1", s)
        s = re.sub(r",\s*$", "", s)

        # Balance brackets
        stack: List[str] = []
        in_str2 = esc2 = False
        for ch in s:
            if esc2:       esc2 = False; continue
            if ch == "\\" and in_str2: esc2 = True; continue
            if ch == '"':  in_str2 = not in_str2; continue
            if in_str2:    continue
            if ch == "{": stack.append("}")
            elif ch == "[": stack.append("]")
            elif ch in "}]":
                if stack and stack[-1] == ch: stack.pop()
        s += "".join(reversed(stack))
        return s

    @staticmethod
    def _extract_partial(raw: str) -> List[Dict]:
        """Depth-aware fallback: extract complete TC objects from corrupted JSON."""
        results: List[Dict] = []
        tc_start = raw.find('"test_cases"')
        arr_start = raw.find("[", tc_start) if tc_start != -1 else -1
        if arr_start == -1:
            return results

        i = arr_start + 1
        while i < len(raw):
            while i < len(raw) and raw[i] in " \t\n\r,": i += 1
            if i >= len(raw) or raw[i] == "]":
                break
            if raw[i] != "{":
                i += 1
                continue
            obj_start = i
            depth2 = 0
            in_s = esc3 = False
            obj_end = -1
            for j in range(i, len(raw)):
                ch = raw[j]
                if esc3:        esc3 = False; continue
                if ch == "\\" and in_s: esc3 = True; continue
                if ch == '"':   in_s = not in_s; continue
                if in_s:        continue
                if ch == "{": depth2 += 1
                elif ch == "}":
                    depth2 -= 1
                    if depth2 == 0: obj_end = j + 1; break
            if obj_end != -1:
                try:
                    obj = json.loads(raw[obj_start:obj_end])
                    if isinstance(obj, dict) and "id" in obj:
                        obj.setdefault("risk_level", "Medium")
                        obj.setdefault("category", "General")
                        obj.setdefault("title", obj.get("id", "Unknown"))
                        results.append(obj)
                except json.JSONDecodeError:
                    pass
                i = obj_end
            else:
                # truncated object — try to repair just this one
                try:
                    obj = json.loads(TestCaseAgent._repair_json(raw[obj_start:]))
                    if isinstance(obj, dict) and "id" in obj:
                        obj.setdefault("risk_level", "Medium")
                        obj.setdefault("category", "General")
                        obj.setdefault("title", obj.get("id", "Unknown"))
                        results.append(obj)
                except Exception:
                    pass
                break
        return results


# ─────────────────────────────────────────────────────────────────────────────
# ScanResultParserAgent  (Stage 3)
# ─────────────────────────────────────────────────────────────────────────────

_SCAN_REPAIR_SYSTEM_PROMPT = textwrap.dedent("""\
    You are a security data normalization engine.
    Your task is to fix and normalize a JSON scan result to conform exactly to this schema:

    Required top-level fields: scan_id, target, scan_type, status, vulnerabilities, summary
    Each vulnerability must have:
      - severity: one of critical | high | medium | low | info  (lowercase)
      - title: non-empty string
      - description: string (may be empty)
      - recommendation: non-empty string
      - cve_id: must match CVE-YYYY-NNNNN format or be null
    summary must contain: total_ports_scanned, open_ports, vulnerabilities_found,
      high, medium, low, critical, info  (all integers)

    Return ONLY the corrected JSON object. No explanations.
""").strip()


class ScanResultParserAgent(BaseReflectionAgent):
    """
    Stage 3 — Validate and normalise a raw scanner result JSON.

    Input:  Path to {scan_id}_results.json, or a dict already loaded from it
    Output: validated and normalised scan result dict
    """

    def _generate(self, input_data: Any) -> str:
        """Load the raw scan JSON and ask the LLM to normalise it."""
        if isinstance(input_data, (str, Path)):
            path = Path(input_data)
            if not path.exists():
                raise FileNotFoundError(f"Scan result file not found: {path}")
            raw = path.read_text(encoding="utf-8")
        elif isinstance(input_data, dict):
            raw = json.dumps(input_data, indent=2)
        else:
            raise TypeError(f"Unsupported input type: {type(input_data)}")

        prompt = f"Normalize this scan result JSON to the required schema:\n\n{raw}"
        return self._call_llm(prompt, system_prompt=_SCAN_REPAIR_SYSTEM_PROMPT)

    def _validate(self, output: str) -> List[str]:
        errors = []
        try:
            data = json.loads(output) if isinstance(output, str) else output
        except json.JSONDecodeError as exc:
            return [f"JSON parse error: {exc}"]

        # Required top-level fields
        for field in ("scan_id", "target", "scan_type", "status", "vulnerabilities"):
            if field not in data:
                errors.append(f"Missing top-level field: {field}")

        # Validate each vulnerability entry
        for i, v in enumerate(data.get("vulnerabilities", [])):
            label = f"vuln[{i}] '{v.get('title', '?')}'"
            try:
                _ScanVulnerability(**v)
            except Exception as exc:
                errors.append(f"{label}: {exc}")

        # Summary completeness
        summary = data.get("summary", {})
        for key in ("total_ports_scanned", "open_ports", "vulnerabilities_found"):
            if key not in summary:
                errors.append(f"summary missing field: {key}")

        return errors

    def _build_repair_prompt(self, previous_output: str, errors: List[str]) -> str:
        error_list = "\n".join(f"  - {e}" for e in errors)
        return textwrap.dedent(f"""\
            The following scan result JSON has validation errors.
            Fix ONLY the listed issues and return the complete corrected JSON.

            Errors:
            {error_list}

            Previous JSON:
            {previous_output}

            Return ONLY the corrected complete JSON object.
        """).strip()

    def _parse_final(self, output: str) -> Dict[str, Any]:
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            start = output.find("{")
            if start == -1:
                raise ValueError("No JSON object found in output")
            data = json.loads(output[start:])

        # Normalise severity lowercase in-place (no LLM call needed for this)
        for v in data.get("vulnerabilities", []):
            if "severity" in v:
                v["severity"] = str(v["severity"]).lower()

        return data

    @classmethod
    def from_scan_id(
        cls,
        scan_id: str,
        output_base: str = "/tmp/scan_output",
        **kwargs: Any,
    ) -> Tuple["ScanResultParserAgent", Path]:
        """
        Convenience factory: creates the agent and resolves the results file path.

        Usage:
            agent, path = ScanResultParserAgent.from_scan_id("abc123", backend="ollama", ...)
            result = agent.run(path)
        """
        results_file = Path(output_base) / scan_id / f"{scan_id}_results.json"
        agent = cls(**kwargs)
        return agent, results_file


# ─────────────────────────────────────────────────────────────────────────────
# Standalone CLI
# ─────────────────────────────────────────────────────────────────────────────

def _cli_run_agent(agent_class, input_arg: Any, label: str, **agent_kwargs: Any) -> Dict:
    agent = agent_class(**agent_kwargs)
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"  Backend : {agent.backend} / Model: {agent.model}")
    print(f"  Retries : up to {agent.max_retries}")
    print("=" * 60)
    result = agent.run(input_arg)
    status = "✓  SUCCESS" if result["success"] else f"✗  BEST-EFFORT (after {result['retries']} retries)"
    print(f"\n{status}")
    if result.get("errors"):
        print(f"Remaining validation errors:\n  " + "\n  ".join(result["errors"]))
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Reflexion agent pipeline for security test case generation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python tc_agent.py threat-model architecture.md --backend ollama
              python tc_agent.py test-cases threat_model.md   --backend lmstudio --model "llama-3.1-8b"
              python tc_agent.py parse-scan abc123            --backend ollama
              python tc_agent.py parse-scan /tmp/scan_output/abc123/abc123_results.json --backend ollama
        """),
    )
    sub = parser.add_subparsers(dest="mode", required=True)

    tm_p = sub.add_parser("threat-model", help="Validate/repair a STRIDE threat model")
    tm_p.add_argument("input", help="Path to architecture .md/.txt file")
    tm_p.add_argument("--output", "-o", help="Save output Markdown to file")

    tc_p = sub.add_parser("test-cases", help="Generate validated JSON test cases from a threat model")
    tc_p.add_argument("input", help="Path to threat model .md file")
    tc_p.add_argument("--output", "-o", help="Save output JSON to file")

    ps_p = sub.add_parser("parse-scan", help="Validate/normalise a scanner result JSON")
    ps_p.add_argument("input", help="Path to {scan_id}_results.json or bare scan_id")
    ps_p.add_argument("--scan-output-base", default="/tmp/scan_output",
                      help="Base directory for scan outputs (default: /tmp/scan_output)")
    ps_p.add_argument("--output", "-o", help="Save normalised JSON to file")

    # Common LLM args applied to all sub-commands
    for p in (tm_p, tc_p, ps_p):
        p.add_argument("--backend", default="ollama",
                       choices=["ollama", "lmstudio", "openai", "anthropic",
                                "gemini", "azure", "openrouter", "copilot"])
        p.add_argument("--model", default="llama3.1:8b")
        p.add_argument("--ollama-url", default="http://localhost:11434")
        p.add_argument("--lmstudio-url", default="http://localhost:1234")
        p.add_argument("--api-key", default="")
        p.add_argument("--azure-url", default="")
        p.add_argument("--max-retries", type=int, default=3)
        p.add_argument("--temperature", type=float, default=0.3)
        p.add_argument("--max-tokens", type=int, default=8000)

    args = parser.parse_args()

    agent_kwargs: Dict[str, Any] = dict(
        backend=args.backend,
        model=args.model,
        ollama_url=args.ollama_url,
        lmstudio_url=args.lmstudio_url,
        api_key=args.api_key,
        azure_url=args.azure_url,
        max_retries=args.max_retries,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )

    input_path = Path(args.input)

    if args.mode == "threat-model":
        architecture_text = input_path.read_text(encoding="utf-8")
        result = _cli_run_agent(ThreatModelAgent, architecture_text, "ThreatModelAgent", **agent_kwargs)
        if args.output and result.get("result"):
            Path(args.output).write_text(result["result"], encoding="utf-8")
            print(f"Saved to {args.output}")

    elif args.mode == "test-cases":
        threat_model_text = input_path.read_text(encoding="utf-8")
        result = _cli_run_agent(TestCaseAgent, threat_model_text, "TestCaseAgent", **agent_kwargs)
        if args.output and result.get("result"):
            Path(args.output).write_text(
                json.dumps(result["result"], indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(f"Saved to {args.output}")

    elif args.mode == "parse-scan":
        if input_path.exists():
            scan_input: Any = input_path
        else:
            scan_id = args.input
            scan_input = Path(args.scan_output_base) / scan_id / f"{scan_id}_results.json"
            if not scan_input.exists():
                print(f"Error: {scan_input} not found", file=sys.stderr)
                sys.exit(1)

        result = _cli_run_agent(
            ScanResultParserAgent, scan_input, "ScanResultParserAgent", **agent_kwargs
        )
        if args.output and result.get("result"):
            Path(args.output).write_text(
                json.dumps(result["result"], indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(f"Saved to {args.output}")
