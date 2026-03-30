"""
AI Services API Endpoints
Handles threat modeling, log analysis, and test case generation
"""
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends, BackgroundTasks, Form
from fastapi.responses import JSONResponse, StreamingResponse
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
import tempfile
import os
import sys
import json
from pathlib import Path
from datetime import datetime

from app.services.ai_service import ai_service
from app.ai_modules.threat_modeler.threat_modeler_universal import UniversalThreatModeler
from app.ai_modules.threat_modeler.architecture_validator import ArchitectureValidator
from app.ai_modules.threat_modeler.diagram_parser import DiagramConverter

# Check for Hugging Face dependencies
HAS_HUGGINGFACE = False
try:
    import torch
    from transformers import AutoModelForCausalLM
    HAS_HUGGINGFACE = True
except ImportError:
    print("⚠️  Hugging Face dependencies not available (install: transformers torch accelerate)")

# Check for Copilot SDK (GitHub Copilot via OpenAI-compatible API)
HAS_COPILOT = False
COPILOT_TOKEN = os.environ.get("GITHUB_TOKEN", "")
try:
    import openai
    HAS_COPILOT = True  # SDK available; key provided at request time
    if not COPILOT_TOKEN:
        print("⚠️  GitHub Models: GITHUB_TOKEN env var not set (can still use API key field in UI)")
except ImportError:
    print("⚠️  Copilot SDK not available (install: openai)")

# Check for Anthropic SDK
HAS_ANTHROPIC = False
try:
    import anthropic as _anthropic_check  # noqa: F401
    HAS_ANTHROPIC = True
except ImportError:
    print("⚠️  Anthropic SDK not available (install: anthropic)")

# Check for Google Generative AI SDK
HAS_GEMINI = False
try:
    import google.generativeai  # noqa: F401
    HAS_GEMINI = True
except ImportError:
    print("⚠️  Google Generative AI SDK not available (install: google-generativeai)")

VALID_SERVICE_TYPES = [
    "ollama", "lmstudio", "huggingface", "copilot",
    "openai", "anthropic", "gemini", "azure", "openrouter"
]

router = APIRouter()


# Request/Response Models
class AIServiceHealthResponse(BaseModel):
    available: bool
    message: str
    url: Optional[str] = None


class Model(BaseModel):
    id: str
    name: str
    size: Optional[str] = None
    status: Optional[str] = None


class ModelsResponse(BaseModel):
    success: bool
    service: str
    models: List[Model]
    count: int
    error: Optional[str] = None


class ThreatModelRequest(BaseModel):
    service_type: str  # "ollama", "lmstudio", "huggingface", or "copilot"
    model: str
    analysis_mode: str = "basic"  # "basic", "comprehensive", "matrix", "diagram"
    domain: Optional[str] = "general"
    compliance: Optional[List[str]] = []


class ValidationResult(BaseModel):
    score: int
    found_sections: List[str]
    missing_sections: List[str]
    recommendations: List[str]


class ThreatModelResponse(BaseModel):
    success: bool
    threat_model: Optional[str] = None
    validation: Optional[ValidationResult] = None
    error: Optional[str] = None
    service_used: Optional[str] = None
    model_used: Optional[str] = None
    timestamp: Optional[str] = None


# Endpoints
@router.get("/health/{service_type}", response_model=AIServiceHealthResponse)
async def check_ai_service_health(service_type: str):
    """
    Check if AI service is available
    """
    if service_type not in VALID_SERVICE_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid service type. Use one of: {', '.join(VALID_SERVICE_TYPES)}")

    if service_type == "huggingface":
        return {
            "available": HAS_HUGGINGFACE,
            "message": "Hugging Face Transformers available" if HAS_HUGGINGFACE else "Hugging Face not installed (pip install transformers torch accelerate)",
            "url": None
        }

    if service_type == "copilot":
        return {
            "available": HAS_COPILOT,
            "message": "GitHub Models API available (provide API key in UI or set GITHUB_TOKEN env var)" if HAS_COPILOT else "OpenAI SDK not installed (pip install openai)",
            "url": None
        }

    if service_type == "openai":
        return {
            "available": HAS_COPILOT,  # uses openai package
            "message": "OpenAI SDK available — provide API key in UI" if HAS_COPILOT else "OpenAI SDK not installed (pip install openai)",
            "url": None
        }

    if service_type == "anthropic":
        return {
            "available": HAS_ANTHROPIC,
            "message": "Anthropic SDK available — provide API key in UI" if HAS_ANTHROPIC else "Anthropic SDK not installed (pip install anthropic)",
            "url": None
        }

    if service_type == "gemini":
        return {
            "available": HAS_GEMINI,
            "message": "Google Generative AI SDK available — provide API key in UI" if HAS_GEMINI else "google-generativeai not installed (pip install google-generativeai)",
            "url": None
        }

    if service_type == "azure":
        return {
            "available": HAS_COPILOT,  # uses openai package
            "message": "Azure OpenAI via OpenAI SDK — provide API key and endpoint in UI" if HAS_COPILOT else "OpenAI SDK not installed (pip install openai)",
            "url": None
        }

    if service_type == "openrouter":
        return {
            "available": HAS_COPILOT,  # uses openai package
            "message": "OpenRouter via OpenAI SDK — provide API key in UI" if HAS_COPILOT else "OpenAI SDK not installed (pip install openai)",
            "url": None
        }

    health = ai_service.check_service_health(service_type)
    return health


@router.get("/models/{service_type}", response_model=ModelsResponse)
async def get_available_models(service_type: str):
    """
    Get list of available AI models
    """
    if service_type not in VALID_SERVICE_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid service type. Use one of: {', '.join(VALID_SERVICE_TYPES)}")

    if service_type == "openai":
        openai_models = [
            {"id": "gpt-4o", "name": "GPT-4o", "size": "Cloud"},
            {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "size": "Cloud"},
            {"id": "gpt-4-turbo", "name": "GPT-4 Turbo", "size": "Cloud"},
            {"id": "o3-mini", "name": "o3-mini", "size": "Cloud"},
            {"id": "o1", "name": "o1", "size": "Cloud"},
            {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo", "size": "Cloud"},
        ]
        return {"success": True, "service": "openai", "models": openai_models, "count": len(openai_models), "error": None}

    if service_type == "anthropic":
        anthropic_models = [
            {"id": "claude-opus-4-5-20251101", "name": "Claude Opus 4.5", "size": "Cloud"},
            {"id": "claude-sonnet-4-5-20251101", "name": "Claude Sonnet 4.5", "size": "Cloud"},
            {"id": "claude-haiku-4-5-20251001", "name": "Claude Haiku 4.5", "size": "Cloud"},
            {"id": "claude-3-5-sonnet-20241022", "name": "Claude 3.5 Sonnet", "size": "Cloud"},
        ]
        return {"success": True, "service": "anthropic", "models": anthropic_models, "count": len(anthropic_models), "error": None}

    if service_type == "gemini":
        gemini_models = [
            {"id": "gemini-2.0-flash", "name": "Gemini 2.0 Flash", "size": "Cloud"},
            {"id": "gemini-1.5-pro", "name": "Gemini 1.5 Pro", "size": "Cloud"},
            {"id": "gemini-1.5-flash", "name": "Gemini 1.5 Flash", "size": "Cloud"},
        ]
        return {"success": True, "service": "gemini", "models": gemini_models, "count": len(gemini_models), "error": None}

    if service_type == "azure":
        azure_models = [
            {"id": "gpt-4o", "name": "GPT-4o (deployment name)", "size": "Cloud"},
            {"id": "gpt-4-turbo", "name": "GPT-4 Turbo (deployment name)", "size": "Cloud"},
            {"id": "gpt-35-turbo", "name": "GPT-3.5 Turbo (deployment name)", "size": "Cloud"},
        ]
        return {"success": True, "service": "azure", "models": azure_models, "count": len(azure_models), "error": None}

    if service_type == "openrouter":
        openrouter_models = [
            {"id": "openai/gpt-4o", "name": "OpenAI GPT-4o", "size": "Cloud"},
            {"id": "anthropic/claude-3.5-sonnet", "name": "Anthropic Claude 3.5 Sonnet", "size": "Cloud"},
            {"id": "google/gemini-2.0-flash", "name": "Google Gemini 2.0 Flash", "size": "Cloud"},
            {"id": "meta-llama/llama-3.1-405b-instruct", "name": "Meta Llama 3.1 405B", "size": "Cloud"},
            {"id": "mistralai/mistral-large", "name": "Mistral Large", "size": "Cloud"},
            {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1", "size": "Cloud"},
        ]
        return {"success": True, "service": "openrouter", "models": openrouter_models, "count": len(openrouter_models), "error": None}

    if service_type == "huggingface":
        # Return list of supported Hugging Face models
        hf_models = [
            {"id": "meta-llama/Llama-3.2-1B-Instruct", "name": "Llama 3.2 1B Instruct", "size": "~2.5GB"},
            {"id": "meta-llama/Llama-3.2-3B-Instruct", "name": "Llama 3.2 3B Instruct", "size": "~6GB"},
            {"id": "TinyLlama/TinyLlama-1.1B-Chat-v1.0", "name": "TinyLlama 1.1B Chat", "size": "~2GB"},
            {"id": "microsoft/phi-2", "name": "Microsoft Phi-2", "size": "~5GB"},
            {"id": "google/gemma-2b-it", "name": "Google Gemma 2B Instruct", "size": "~5GB"},
        ]
        return {
            "success": True,
            "service": "huggingface",
            "models": hf_models,
            "count": len(hf_models),
            "error": None
        }
    
    if service_type == "copilot":
        # Return list of GitHub Models API models
        copilot_models = [
            {"id": "openai/gpt-4o", "name": "GPT-4o", "size": "Cloud"},
            {"id": "openai/gpt-4o-mini", "name": "GPT-4o Mini", "size": "Cloud"},
            {"id": "meta/Meta-Llama-3.1-405B-Instruct", "name": "Llama 3.1 405B Instruct", "size": "Cloud"},
            {"id": "mistral-ai/Mistral-Large-2", "name": "Mistral Large 2", "size": "Cloud"},
            {"id": "deepseek/DeepSeek-R1", "name": "DeepSeek R1", "size": "Cloud"},
        ]
        return {
            "success": True,
            "service": "copilot",
            "models": copilot_models,
            "count": len(copilot_models),
            "error": None
        }
    
    models_result = ai_service.get_available_models(service_type)
    
    if not models_result.get("success"):
        raise HTTPException(status_code=503, detail=models_result.get("error", "Service unavailable"))
    
    return models_result


class FixDiagramRequest(BaseModel):
    mermaid_code: str
    service_type: str
    model: str
    api_key: Optional[str] = None
    server_url: Optional[str] = None
    parse_error: Optional[str] = None
    output_format: Optional[str] = "mermaid"  # "mermaid" or "reactflow"


def _extract_mermaid_code(text: str) -> str:
    """Strip markdown fences from LLM response, returning just the diagram code."""
    import re
    text = text.strip()
    match = re.search(r"```(?:mermaid)?\s*\n([\s\S]*?)```", text)
    if match:
        return match.group(1).strip()
    # Remove any lone fence lines
    lines = [l for l in text.splitlines() if not l.strip().startswith("```")]
    return "\n".join(lines).strip()


def _extract_reactflow_json(text: str) -> dict | None:
    """Extract a React Flow JSON object from LLM response text."""
    import re, json
    text = text.strip()
    # Try to extract from markdown json/code fences first
    match = re.search(r"```(?:json)?\s*\n([\s\S]*?)```", text)
    if match:
        text = match.group(1).strip()
    # Find the outermost { ... } block
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    end = start
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    try:
        data = json.loads(text[start:end])
        # Validate minimum structure
        if isinstance(data, dict) and "nodes" in data and "edges" in data:
            return data
        return None
    except (json.JSONDecodeError, ValueError):
        return None


@router.post("/fix-diagram")
async def fix_mermaid_diagram(request: FixDiagramRequest):
    """
    Send broken Mermaid code to an LLM to get a corrected version.

    - **mermaid_code**: The broken diagram code
    - **service_type**: AI provider to use for the fix
    - **model**: Model ID
    - **api_key**: API key (required for cloud providers)
    - **server_url**: Server URL (required for ollama / lmstudio / azure)
    """
    error_section = f"\nParse error message:\n{request.parse_error}\n" if request.parse_error else ""

    if request.output_format == "reactflow":
        fix_prompt = f"""Convert this architecture diagram into a JSON object for React Flow rendering.

The following Mermaid code describes the architecture (it may have syntax errors — ignore the syntax, focus on the structure):
{request.mermaid_code}
{error_section}
Return a JSON object with this EXACT structure:
{{
  "nodes": [
    {{ "id": "uniqueId", "data": {{ "label": "Node Label" }}, "position": {{ "x": 0, "y": 0 }}, "style": {{ "background": "#1e293b", "color": "#e2e8f0", "border": "1px solid #3b82f6", "borderRadius": "8px", "padding": "10px 16px", "fontSize": "13px", "minWidth": "120px", "textAlign": "center" }} }}
  ],
  "edges": [
    {{ "id": "e1", "source": "sourceNodeId", "target": "targetNodeId", "label": "optional label", "type": "smoothstep", "style": {{ "stroke": "#94a3b8" }}, "labelStyle": {{ "fill": "#cbd5e1", "fontSize": "11px" }} }}
  ],
  "direction": "TB"
}}

Rules:
1. Every node needs a unique camelCase id, a label, and a position
2. Space nodes in a grid: 250px horizontal, 150px vertical spacing
3. Group related nodes vertically for top-down flow
4. Every edge needs a unique id (e1, e2, ...), source and target node ids
5. Include all nodes and connections from the original diagram
6. Return ONLY the JSON object — no markdown fences, no explanation"""
        system_msg = "You are a diagram layout expert. Return only valid JSON with no explanation."
    else:
        fix_prompt = f"""You are a Mermaid diagram syntax expert. The following Mermaid diagram has syntax errors. Return a corrected version.
{error_section}
Fix rules:
1. Wrap ALL node labels in double quotes: ID["label"]
2. Cylinders: ID[("label")]  |  Stadiums: ID(["label"])
3. Edge labels must be fully quoted: source -->|"label"| target  — close every opening quote before the closing pipe
4. Split comma-separated multi-source edges (A, B --> C) into separate edges
5. Node IDs must use camelCase or underscores — NEVER spaces: PowerSupply or Power_Supply, not "Power Supply"
6. Valid arrow types ONLY: --> (solid), -.-> (dotted), ==> (thick). NO spaces inside arrows, NO -->> or --->> or |>
7. Edge label pipe MUST close with | not |>: A -->|"label"| B is correct, A -->|"label"|> B is WRONG
8. Keep the same structure, nodes, and connections
9. Return ONLY the corrected Mermaid code — no markdown fences, no explanation

Broken code:
{request.mermaid_code}"""
        system_msg = "You are a Mermaid diagram syntax expert. Return only corrected Mermaid code with no explanation."

    try:
        response_text = ""

        if request.service_type in ("openai", "copilot", "azure", "openrouter"):
            import openai as _openai
            if request.service_type == "openai":
                client = _openai.OpenAI(api_key=request.api_key)
            elif request.service_type == "copilot":
                token = request.api_key or COPILOT_TOKEN
                client = _openai.OpenAI(api_key=token, base_url="https://models.github.ai")
            elif request.service_type == "azure":
                client = _openai.AzureOpenAI(
                    api_key=request.api_key,
                    azure_endpoint=request.server_url or "",
                    api_version="2024-02-01",
                )
            else:  # openrouter
                client = _openai.OpenAI(api_key=request.api_key, base_url="https://openrouter.ai/api/v1")

            resp = client.chat.completions.create(
                model=request.model,
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": fix_prompt},
                ],
                temperature=0.1,
                max_tokens=2048,
            )
            response_text = resp.choices[0].message.content or ""

        elif request.service_type == "anthropic":
            try:
                import anthropic as _anthropic
                client = _anthropic.Anthropic(api_key=request.api_key)
                resp = client.messages.create(
                    model=request.model,
                    max_tokens=2048,
                    system=system_msg,
                    messages=[{"role": "user", "content": fix_prompt}],
                )
                response_text = resp.content[0].text
            except ImportError:
                raise HTTPException(status_code=503, detail="anthropic package not installed")

        elif request.service_type == "gemini":
            try:
                import google.generativeai as genai
                genai.configure(api_key=request.api_key)
                gemini_model = genai.GenerativeModel(request.model)
                resp = gemini_model.generate_content(fix_prompt)
                response_text = resp.text
            except ImportError:
                raise HTTPException(status_code=503, detail="google-generativeai package not installed")

        elif request.service_type == "ollama":
            import requests as _req
            url = request.server_url or "http://localhost:11434"
            resp = _req.post(
                f"{url}/api/generate",
                json={"model": request.model, "prompt": fix_prompt, "stream": False},
                timeout=120,
            )
            response_text = resp.json().get("response", "")

        elif request.service_type == "lmstudio":
            import requests as _req
            url = request.server_url or "http://localhost:1234"
            resp = _req.post(
                f"{url}/v1/chat/completions",
                json={
                    "model": request.model,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": fix_prompt},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 2048,
                },
                timeout=120,
            )
            response_text = resp.json()["choices"][0]["message"]["content"]

        elif request.service_type == "huggingface":
            # HuggingFace is local — use UniversalThreatModeler
            threat_modeler = UniversalThreatModeler(model=request.model, backend="huggingface")
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to load HuggingFace model")
            result = threat_modeler.generate_analysis(fix_prompt)
            response_text = result.get("response", "")

        else:
            raise HTTPException(status_code=400, detail=f"Unsupported service type: {request.service_type}")

        if request.output_format == "reactflow":
            rf_data = _extract_reactflow_json(response_text)
            if rf_data:
                return {"success": True, "reactflow_data": rf_data}
            else:
                raise HTTPException(status_code=500, detail="Failed to parse React Flow JSON from LLM response")

        fixed_code = _extract_mermaid_code(response_text)
        return {"success": True, "fixed_code": fixed_code}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Diagram fix failed: {str(e)}")


@router.post("/validate-architecture")
async def validate_architecture(file: UploadFile = File(...)):
    """
    Validate uploaded architecture file for completeness
    
    Returns completeness score and recommendations
    """
    try:
        # Read file content
        content = await file.read()
        architecture_content = content.decode('utf-8')
        
        # Validate
        validator = ArchitectureValidator()
        result = validator.validate(architecture_content)
        
        return {
            "success": True,
            "score": result.score,
            "found_sections": result.found_sections,
            "missing_sections": result.missing_sections,
            "recommendations": result.recommendations
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Validation failed: {str(e)}")


@router.post("/threat-model", response_model=ThreatModelResponse)
async def generate_threat_model(
    file: UploadFile = File(...),
    service_type: str = Form("ollama"),
    model: str = Form(None),
    analysis_mode: str = Form("basic"),
    framework: str = Form("stride"),  # Threat modeling framework
    domain: str = Form("general"),
    compliance: str = Form(""),  # Comma-separated list
    api_key: str = Form(""),
    server_url: str = Form(""),  # Used for Azure endpoint
    background_tasks: BackgroundTasks = None
):
    """
    Generate threat model from uploaded architecture file
    
    - **file**: Architecture file (MD, TXT, YAML, VSDX, DrawIO)
    - **service_type**: "ollama", "lmstudio", "huggingface", or "copilot"
    - **model**: Model name/ID
    - **analysis_mode**: "basic", "comprehensive", "matrix", "diagram"
    - **domain**: Application domain (finance, healthcare, etc.)
    - **compliance**: Comma-separated compliance frameworks
    """
    try:
        # Validate service type
        if service_type not in VALID_SERVICE_TYPES:
            raise HTTPException(status_code=400, detail="Invalid service type")

        # Check service health / availability
        if service_type == "huggingface":
            if not HAS_HUGGINGFACE:
                raise HTTPException(
                    status_code=503,
                    detail="Hugging Face Transformers not installed. Run: pip install transformers torch accelerate"
                )
            if not model:
                model = "meta-llama/Llama-3.2-1B-Instruct"
        elif service_type == "copilot":
            effective_key = api_key or COPILOT_TOKEN
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not effective_key:
                raise HTTPException(status_code=400, detail="Copilot requires an API key or GITHUB_TOKEN env var")
            if not model:
                model = "openai/gpt-4o"
        elif service_type == "openai":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="OpenAI requires an API key")
            if not model:
                model = "gpt-4o"
        elif service_type == "anthropic":
            if not HAS_ANTHROPIC:
                raise HTTPException(status_code=503, detail="Anthropic SDK not installed (pip install anthropic)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Anthropic requires an API key")
            if not model:
                model = "claude-sonnet-4-5-20251101"
        elif service_type == "gemini":
            if not HAS_GEMINI:
                raise HTTPException(status_code=503, detail="google-generativeai not installed (pip install google-generativeai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Gemini requires an API key")
            if not model:
                model = "gemini-2.0-flash"
        elif service_type == "azure":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Azure OpenAI requires an API key")
            if not model:
                model = "gpt-4o"
        elif service_type == "openrouter":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="OpenRouter requires an API key")
            if not model:
                model = "openai/gpt-4o"
        else:
            health = ai_service.check_service_health(service_type)
            if not health.get("available"):
                raise HTTPException(
                    status_code=503,
                    detail=f"{service_type.capitalize()} service is not available: {health.get('message')}"
                )

            if not model:
                models_response = ai_service.get_available_models(service_type)
                if not models_response.get("success") or not models_response.get("models"):
                    raise HTTPException(status_code=503, detail=f"No models available for {service_type}")
                model = models_response["models"][0]["id"]

            model_check = ai_service.validate_model_availability(service_type, model)
            if not model_check.get("available"):
                raise HTTPException(status_code=400, detail=model_check.get("message"))
        
        # Save uploaded file temporarily
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, mode='wb') as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            temp_filename = tmp_file.name
        
        # Check if diagram file and convert if needed
        converter = DiagramConverter()
        if converter.is_diagram_file(temp_filename):
            architecture_content = converter.convert_to_markdown(temp_filename)
            
            # Save converted content
            with tempfile.NamedTemporaryFile(delete=False, suffix='.md', mode='w', encoding='utf-8') as md_file:
                md_file.write(architecture_content)
                temp_filename = md_file.name
        else:
            architecture_content = content.decode('utf-8')
        
        # Validate architecture
        validator = ArchitectureValidator()
        validation_result = validator.validate(architecture_content)
        
        # Parse compliance frameworks
        compliance_list = [c.strip() for c in compliance.split(",")] if compliance else []
        
        # Initialize threat modeler based on service type
        if service_type == "huggingface":
            threat_modeler = UniversalThreatModeler(model=model, backend="huggingface")
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to load Hugging Face model")
        elif service_type == "copilot":
            threat_modeler = UniversalThreatModeler(
                model=model, backend="copilot",
                copilot_token=COPILOT_TOKEN,
                api_key=api_key or COPILOT_TOKEN
            )
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to initialize GitHub Models client. Check API key / GITHUB_TOKEN.")
        elif service_type in ("openai", "anthropic", "gemini", "openrouter"):
            threat_modeler = UniversalThreatModeler(model=model, backend=service_type, api_key=api_key)
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail=f"Failed to initialize {service_type} client. Check your API key.")
        elif service_type == "azure":
            threat_modeler = UniversalThreatModeler(
                model=model, backend="azure",
                api_key=api_key,
                azure_url=server_url
            )
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to initialize Azure OpenAI client. Check API key and endpoint.")
        else:
            # Ollama or LMStudio
            threat_modeler = UniversalThreatModeler(model=model, backend=service_type)
        
        # Generate threat analysis based on analysis_mode
        if analysis_mode == "matrix":
            # Generate threat matrix only
            result = threat_modeler.generate_threat_matrix(architecture_content)
            if result.get("success"):
                threat_analysis = threat_modeler.format_threat_matrix(result, format_type="markdown")
            else:
                raise HTTPException(status_code=500, detail=result.get("error"))
        
        elif analysis_mode == "diagram":
            # Generate SDL diagram only
            result = threat_modeler.generate_sdl_diagram(architecture_content)
            if result.get("success"):
                threat_analysis = threat_modeler.format_sdl_diagram(result)
            else:
                raise HTTPException(status_code=500, detail=result.get("error", "Diagram generation failed"))
        
        elif analysis_mode == "component_wise":
            # Component/asset-wise STRIDE analysis (SDL-style per-component tables)
            result = threat_modeler.generate_component_wise_analysis(
                architecture_content,
                domain=domain if domain != "general" else None,
                compliance=compliance_list if compliance_list else None,
            )
            if result.get("success"):
                threat_analysis = result.get("threat_model")
            else:
                raise HTTPException(status_code=500, detail=result.get("error", "Component-wise analysis failed"))

        elif analysis_mode == "comprehensive":
            # Generate full analysis + matrix + diagram
            print("📊 Generating comprehensive threat analysis...", file=sys.stderr)
            
            # 1. Generate full threat analysis using selected framework
            result = threat_modeler.analyze_threats(
                architecture_content=architecture_content,
                domain=domain if domain != "general" else None,
                compliance=compliance_list if compliance_list else None,
                framework=framework
            )
            
            if not result.get("success"):
                error_msg = result.get("error", "Unknown error in threat modeling")
                raise HTTPException(status_code=500, detail=f"Threat modeling failed: {error_msg}")
            
            threat_analysis_text = result.get("threat_model")
            
            # 2. Generate threat matrix
            print("📊 Generating threat matrix...", file=sys.stderr)
            matrix_result = threat_modeler.generate_threat_matrix(architecture_content)
            matrix_output = threat_modeler.format_threat_matrix(matrix_result, format_type="markdown") if matrix_result.get("success") else ""
            
            # 3. Generate SDL diagram
            print("🏗️ Generating SDL architecture diagram...", file=sys.stderr)
            diagram_result = threat_modeler.generate_sdl_diagram(architecture_content)
            diagram_output = threat_modeler.format_sdl_diagram(diagram_result) if diagram_result.get("success") else ""
            
            # Combine all sections
            comprehensive_sections = [
                "# Comprehensive Threat Analysis Report",
                "",
                f"**Model:** {model}",
                f"**Service:** {service_type}",
                f"**Generated:** {result.get('timestamp', datetime.now().isoformat())}",
                "",
                "---",
                "",
                threat_analysis_text,
            ]
            
            if matrix_output:
                comprehensive_sections.extend([
                    "",
                    "---",
                    "",
                    "## Threat Matrix Analysis",
                    "",
                    matrix_output,
                ])
            
            if diagram_output:
                comprehensive_sections.extend([
                    "",
                    "---",
                    "",
                    diagram_output,
                ])
            
            threat_analysis = "\n".join(comprehensive_sections)
        
        else:
            # Basic analysis (default) — use selected framework
            result = threat_modeler.analyze_threats(
                architecture_content=architecture_content,
                domain=domain if domain != "general" else None,
                compliance=compliance_list if compliance_list else None,
                framework=framework
            )
            
            if not result.get("success"):
                error_msg = result.get("error", "Unknown error in threat modeling")
                raise HTTPException(status_code=500, detail=f"Threat modeling failed: {error_msg}")
            
            threat_analysis = result.get("threat_model")
        
        # Clean up temp file
        try:
            os.unlink(temp_filename)
        except:
            pass
        
        return {
            "success": True,
            "threat_model": threat_analysis,
            "validation": {
                "score": validation_result.score,
                "found_sections": validation_result.found_sections,
                "missing_sections": validation_result.missing_sections,
                "recommendations": validation_result.recommendations
            },
            "service_used": service_type,
            "model_used": model,
            "timestamp": result.get("timestamp")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        print(f"DEBUG: Threat modeling error: {error_traceback}")
        raise HTTPException(status_code=500, detail=f"Threat modeling failed: {str(e)} - {type(e).__name__}")


@router.post("/threat-model/stream")
async def generate_threat_model_stream(
    file: UploadFile = File(...),
    service_type: str = Form("ollama"),
    model: str = Form(None),
    analysis_mode: str = Form("basic"),
    framework: str = Form("stride"),  # Threat modeling framework
    domain: str = Form("general"),
    compliance: str = Form(""),
    api_key: str = Form(""),
    server_url: str = Form(""),  # Used for Azure endpoint
):
    """
    Stream threat model generation via Server-Sent Events (SSE).
    
    Returns an SSE stream with events:
    - data: {"type": "chunk", "content": "..."} — partial text
    - data: {"type": "validation", ...} — architecture validation result
    - data: {"type": "phase", "phase": "..."} — analysis phase indicator
    - data: {"type": "done", "service_used": ..., "model_used": ...} — completion
    - data: {"type": "error", "message": "..."} — error
    """
    try:
        # Validate service type
        if service_type not in VALID_SERVICE_TYPES:
            raise HTTPException(status_code=400, detail="Invalid service type")

        # Check service health / availability
        if service_type == "huggingface":
            if not HAS_HUGGINGFACE:
                raise HTTPException(status_code=503, detail="Hugging Face not installed. Run: pip install transformers torch accelerate")
            if not model:
                model = "meta-llama/Llama-3.2-1B-Instruct"
        elif service_type == "copilot":
            effective_key = api_key or COPILOT_TOKEN
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not effective_key:
                raise HTTPException(status_code=400, detail="Copilot requires an API key or GITHUB_TOKEN env var")
            if not model:
                model = "openai/gpt-4o"
        elif service_type == "openai":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="OpenAI requires an API key")
            if not model:
                model = "gpt-4o"
        elif service_type == "anthropic":
            if not HAS_ANTHROPIC:
                raise HTTPException(status_code=503, detail="Anthropic SDK not installed (pip install anthropic)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Anthropic requires an API key")
            if not model:
                model = "claude-sonnet-4-5-20251101"
        elif service_type == "gemini":
            if not HAS_GEMINI:
                raise HTTPException(status_code=503, detail="google-generativeai not installed (pip install google-generativeai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Gemini requires an API key")
            if not model:
                model = "gemini-2.0-flash"
        elif service_type == "azure":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="Azure OpenAI requires an API key")
            if not model:
                model = "gpt-4o"
        elif service_type == "openrouter":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not installed (pip install openai)")
            if not api_key:
                raise HTTPException(status_code=400, detail="OpenRouter requires an API key")
            if not model:
                model = "openai/gpt-4o"
        else:
            health = ai_service.check_service_health(service_type)
            if not health.get("available"):
                raise HTTPException(status_code=503, detail=f"{service_type} not available")
            if not model:
                models_response = ai_service.get_available_models(service_type)
                if models_response.get("success") and models_response.get("models"):
                    model = models_response["models"][0]["id"]
                else:
                    raise HTTPException(status_code=503, detail=f"No models for {service_type}")

        # Read and process uploaded file
        content = await file.read()
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, mode='wb') as tmp_file:
            tmp_file.write(content)
            temp_filename = tmp_file.name

        converter = DiagramConverter()
        if converter.is_diagram_file(temp_filename):
            architecture_content = converter.convert_to_markdown(temp_filename)
        else:
            architecture_content = content.decode('utf-8')

        # Validate architecture
        validator = ArchitectureValidator()
        validation_result = validator.validate(architecture_content)

        # Parse compliance
        compliance_list = [c.strip() for c in compliance.split(",")] if compliance else []

        # Initialize threat modeler
        if service_type == "huggingface":
            threat_modeler = UniversalThreatModeler(model=model, backend="huggingface")
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to load HuggingFace model")
        elif service_type == "copilot":
            threat_modeler = UniversalThreatModeler(
                model=model, backend="copilot",
                copilot_token=COPILOT_TOKEN,
                api_key=api_key or COPILOT_TOKEN
            )
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to init GitHub Models client. Check API key / GITHUB_TOKEN.")
        elif service_type in ("openai", "anthropic", "gemini", "openrouter"):
            threat_modeler = UniversalThreatModeler(model=model, backend=service_type, api_key=api_key)
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail=f"Failed to initialize {service_type} client. Check your API key.")
        elif service_type == "azure":
            threat_modeler = UniversalThreatModeler(
                model=model, backend="azure",
                api_key=api_key,
                azure_url=server_url
            )
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to initialize Azure OpenAI client. Check API key and endpoint.")
        else:
            threat_modeler = UniversalThreatModeler(model=model, backend=service_type)

        def sse_event(data: dict) -> str:
            return f"data: {json.dumps(data)}\n\n"

        def event_stream():
            # Send validation result first
            yield sse_event({
                "type": "validation",
                "score": validation_result.score,
                "found_sections": validation_result.found_sections,
                "missing_sections": validation_result.missing_sections,
                "recommendations": validation_result.recommendations,
            })

            try:
                if analysis_mode == "matrix":
                    yield sse_event({"type": "phase", "phase": "Generating threat matrix..."})
                    result = threat_modeler.generate_threat_matrix(architecture_content)
                    if result.get("success"):
                        text = threat_modeler.format_threat_matrix(result, format_type="markdown")
                        yield sse_event({"type": "chunk", "content": text})
                    else:
                        yield sse_event({"type": "error", "message": result.get("error", "Matrix failed")})
                        return

                elif analysis_mode == "diagram":
                    yield sse_event({"type": "phase", "phase": "Generating SDL diagram..."})
                    result = threat_modeler.generate_sdl_diagram(architecture_content)
                    if result.get("success"):
                        text = threat_modeler.format_sdl_diagram(result)
                        yield sse_event({"type": "chunk", "content": text})
                    else:
                        yield sse_event({"type": "error", "message": result.get("error", "Diagram failed")})
                        return

                elif analysis_mode == "component_wise":
                    yield sse_event({"type": "phase", "phase": "Generating component-wise STRIDE analysis..."})
                    cw_prompt = threat_modeler.create_component_wise_prompt(
                        architecture_content,
                        domain=domain if domain != "general" else None,
                        compliance=compliance_list if compliance_list else None,
                    )
                    for item in threat_modeler.generate_analysis_stream(cw_prompt):
                        if "chunk" in item:
                            yield sse_event({"type": "chunk", "content": item["chunk"]})
                        elif "error" in item:
                            yield sse_event({"type": "error", "message": item["error"]})
                            return

                elif analysis_mode == "comprehensive":
                    # Phase 1: Stream the main framework analysis
                    fw_label = threat_modeler.SUPPORTED_FRAMEWORKS.get(framework.lower(), "STRIDE")
                    yield sse_event({"type": "phase", "phase": f"Generating {fw_label} threat analysis..."})
                    prompt = threat_modeler.create_framework_prompt(
                        framework,
                        architecture_content,
                        domain=domain if domain != "general" else None,
                        compliance=compliance_list if compliance_list else None
                    )
                    for item in threat_modeler.generate_analysis_stream(prompt):
                        if "chunk" in item:
                            yield sse_event({"type": "chunk", "content": item["chunk"]})
                        elif "error" in item:
                            yield sse_event({"type": "error", "message": item["error"]})
                            return

                    # Phase 2: Generate STRIDE matrix (only for STRIDE framework)
                    if framework.lower() == "stride":
                        yield sse_event({"type": "phase", "phase": "Generating threat matrix..."})
                        matrix_result = threat_modeler.generate_threat_matrix(architecture_content)
                        if matrix_result.get("success"):
                            matrix_text = "\n\n---\n\n## Threat Matrix Analysis\n\n" + threat_modeler.format_threat_matrix(matrix_result, format_type="markdown")
                            yield sse_event({"type": "chunk", "content": matrix_text})

                    # Phase 3: Generate diagram (non-streamed, sent as single chunk)
                    yield sse_event({"type": "phase", "phase": "Generating SDL diagram..."})
                    diagram_result = threat_modeler.generate_sdl_diagram(architecture_content)
                    if diagram_result.get("success"):
                        diagram_text = "\n\n---\n\n" + threat_modeler.format_sdl_diagram(diagram_result)
                        yield sse_event({"type": "chunk", "content": diagram_text})

                else:
                    # Basic: stream the analysis using selected framework
                    fw_label = threat_modeler.SUPPORTED_FRAMEWORKS.get(framework.lower(), "STRIDE")
                    yield sse_event({"type": "phase", "phase": f"Generating {fw_label} threat analysis..."})
                    prompt = threat_modeler.create_framework_prompt(
                        framework,
                        architecture_content,
                        domain=domain if domain != "general" else None,
                        compliance=compliance_list if compliance_list else None
                    )
                    for item in threat_modeler.generate_analysis_stream(prompt):
                        if "chunk" in item:
                            yield sse_event({"type": "chunk", "content": item["chunk"]})
                        elif "error" in item:
                            yield sse_event({"type": "error", "message": item["error"]})
                            return

                # Done
                yield sse_event({
                    "type": "done",
                    "service_used": service_type,
                    "model_used": model,
                    "timestamp": datetime.now().isoformat()
                })

            except Exception as e:
                import traceback
                traceback.print_exc()
                yield sse_event({"type": "error", "message": str(e)})
            finally:
                try:
                    os.unlink(temp_filename)
                except:
                    pass

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Stream setup failed: {str(e)}")


@router.post("/analyze-logs")
async def analyze_logs(
    file: UploadFile = File(...),
    service_type: str = "ollama",
    model: str = "llama3.2:latest"
):
    """
    Analyze log files using AI for pattern recognition and threat detection
    
    - **file**: Log file to analyze
    - **service_type**: "ollama" or "lmstudio"
    - **model**: Model name/ID
    """
    try:
        # Check service health
        health = ai_service.check_service_health(service_type)
        if not health.get("available"):
            raise HTTPException(
                status_code=503,
                detail=f"{service_type.capitalize()} service is not available"
            )
        
        # Read log content
        content = await file.read()
        log_content = content.decode('utf-8')
        
        # Create analysis prompt
        prompt = f"""Analyze the following log file for security threats, anomalies, and patterns:

Log Content:
{log_content[:10000]}  # Limit to first 10k chars

Please provide:
1. Security threats detected
2. Anomalous patterns
3. Risk assessment
4. Recommendations

Format your response in markdown."""
        
        # Generate analysis
        result = ai_service.generate_completion(
            service_type=service_type,
            model=model,
            prompt=prompt
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error"))
        
        return {
            "success": True,
            "analysis": result.get("response"),
            "service_used": service_type,
            "model_used": model,
            "timestamp": result.get("timestamp")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Log analysis failed: {str(e)}")


# Test Case Generation Models
class TestCaseTool(BaseModel):
    name: str
    docker_image: Optional[str] = None
    command: Optional[List[str]] = None


class TestCaseExecution(BaseModel):
    mode: str  # "automated" | "manual"
    tool: Optional[TestCaseTool] = None
    instructions: Optional[List[str]] = None
    checklist: Optional[List[str]] = None


class TestCaseAssertion(BaseModel):
    type: str
    operator: Optional[str] = None
    expected: Optional[Any] = None
    value: Optional[str] = None
    path: Optional[str] = None
    fail_if_found: Optional[bool] = None


class TestCasePrecondition(BaseModel):
    type: Optional[str] = None
    url: Optional[str] = None
    expected_status: Optional[int] = None


class TestCaseItem(BaseModel):
    model_config = {"extra": "allow"}   # pass-through any extra fields from the LLM
    id: str
    title: str
    threat_id: Optional[str] = None
    category: Optional[str] = None
    risk_level: str
    objective: Optional[str] = None
    execution: Optional[TestCaseExecution] = None
    preconditions: Optional[List[Any]] = []
    assertions: Optional[List[TestCaseAssertion]] = []
    references: Optional[List[str]] = []
    # v1 legacy fields
    steps: Optional[List[str]] = None
    expected_result: Optional[str] = None
    tools: Optional[List[str]] = None


class TestCaseSummary(BaseModel):
    total_tests: int
    by_risk: Dict[str, int]
    coverage: Optional[List[str]] = []


class TestCaseMeta(BaseModel):
    model_config = {"extra": "allow"}
    schema_version: Optional[str] = None
    execution: Optional[Dict[str, Any]] = None


class TestCaseResponse(BaseModel):
    success: bool
    test_cases: Optional[List[TestCaseItem]] = []
    summary: Optional[TestCaseSummary] = None
    meta: Optional[TestCaseMeta] = None
    error: Optional[str] = None
    service_used: Optional[str] = None
    model_used: Optional[str] = None


class TestCaseRequest(BaseModel):
    threat_model: str
    service_type: str = "ollama"
    model: str = "llama3.2:latest"
    api_key: Optional[str] = None
    server_url: Optional[str] = None  # Used for Azure endpoint


@router.post("/generate-test-cases/stream")
async def generate_test_cases_stream(request: TestCaseRequest):
    """
    Stream test case generation via SSE.
    Events:
      {"type": "chunk",   "content": "..."}   — raw LLM text as it arrives
      {"type": "phase",   "phase":   "..."}   — status message
      {"type": "done",    "test_cases": [...], "summary": {...}, ...}
      {"type": "error",   "message": "..."}
    """
    import json as _json

    def sse(data: dict) -> str:
        return f"data: {_json.dumps(data)}\n\n"

    def event_stream():
        try:
            from app.ai_modules.test_case_generator.gen_tc_from_threatmodel import (
                SYSTEM_PROMPT,
                check_ollama_running,
                check_lmstudio_running,
                _parse_model_output,
            )
            import textwrap, requests as _req

            # --- service check ---
            if request.service_type == "ollama":
                if not check_ollama_running():
                    yield sse({"type": "error", "message": "Ollama is not running"})
                    return
            elif request.service_type == "lmstudio":
                if not check_lmstudio_running("http://localhost:1234"):
                    yield sse({"type": "error", "message": "LMStudio is not running"})
                    return
            elif request.service_type == "copilot":
                if not HAS_COPILOT:
                    yield sse({"type": "error", "message": "OpenAI SDK not available (pip install openai)"})
                    return
                effective_key = request.api_key or COPILOT_TOKEN
                if not effective_key:
                    yield sse({"type": "error", "message": "Copilot requires an API key or GITHUB_TOKEN env var"})
                    return
            elif request.service_type == "openai":
                if not HAS_COPILOT:
                    yield sse({"type": "error", "message": "OpenAI SDK not available (pip install openai)"})
                    return
                if not request.api_key:
                    yield sse({"type": "error", "message": "OpenAI requires an API key"})
                    return
            elif request.service_type == "anthropic":
                if not HAS_ANTHROPIC:
                    yield sse({"type": "error", "message": "Anthropic SDK not available (pip install anthropic)"})
                    return
                if not request.api_key:
                    yield sse({"type": "error", "message": "Anthropic requires an API key"})
                    return
            elif request.service_type == "gemini":
                if not HAS_GEMINI:
                    yield sse({"type": "error", "message": "google-generativeai not available (pip install google-generativeai)"})
                    return
                if not request.api_key:
                    yield sse({"type": "error", "message": "Gemini requires an API key"})
                    return
            elif request.service_type == "azure":
                if not HAS_COPILOT:
                    yield sse({"type": "error", "message": "OpenAI SDK not available (pip install openai)"})
                    return
                if not request.api_key:
                    yield sse({"type": "error", "message": "Azure OpenAI requires an API key"})
                    return
            elif request.service_type == "openrouter":
                if not HAS_COPILOT:
                    yield sse({"type": "error", "message": "OpenAI SDK not available (pip install openai)"})
                    return
                if not request.api_key:
                    yield sse({"type": "error", "message": "OpenRouter requires an API key"})
                    return

            user_prompt = textwrap.dedent(f"""\
Here is the complete threat model and security analysis in Markdown format:

--- THREAT MODEL START ---
{request.threat_model.strip()[:12000]}
--- THREAT MODEL END ---

Based on the above threat model, generate a comprehensive set of penetration testing and security test cases.
Focus on exploitable vulnerabilities, attack paths, and abuse cases.
Be thorough, creative, and practical.

Return ONLY valid JSON in the exact format specified in your system prompt. No explanations outside the JSON.
""")

            yield sse({"type": "phase", "phase": "Generating security test cases…"})
            accumulated = ""

            # --- Ollama streaming ---
            if request.service_type == "ollama":
                resp = _req.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": request.model,
                        "prompt": f"{SYSTEM_PROMPT}\n\n{user_prompt}",
                        "stream": True,
                        "options": {"temperature": 0.3, "num_predict": 6000, "repeat_penalty": 1.1},
                    },
                    timeout=600,
                    stream=True,
                )
                if resp.status_code != 200:
                    yield sse({"type": "error", "message": f"Ollama API error {resp.status_code}"})
                    return
                for line in resp.iter_lines():
                    if line:
                        try:
                            chunk = _json.loads(line)
                            text = chunk.get("response", "")
                            if text:
                                accumulated += text
                                yield sse({"type": "chunk", "content": text})
                            if chunk.get("done", False):
                                break
                        except _json.JSONDecodeError:
                            continue

            # --- LMStudio streaming ---
            elif request.service_type == "lmstudio":
                resp = _req.post(
                    "http://localhost:1234/v1/chat/completions",
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": request.model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 6000,
                        "stream": True,
                    },
                    timeout=600,
                    stream=True,
                )
                if resp.status_code != 200:
                    yield sse({"type": "error", "message": f"LMStudio API error {resp.status_code}"})
                    return
                for line in resp.iter_lines():
                    if line:
                        ls = line.decode("utf-8") if isinstance(line, bytes) else line
                        if ls.startswith("data: "):
                            ds = ls[6:]
                            if ds.strip() == "[DONE]":
                                break
                            try:
                                chunk = _json.loads(ds)
                                text = chunk["choices"][0]["delta"].get("content", "")
                                if text:
                                    accumulated += text
                                    yield sse({"type": "chunk", "content": text})
                            except (_json.JSONDecodeError, KeyError, IndexError):
                                continue

            # --- Copilot streaming ---
            elif request.service_type == "copilot":
                import openai as _oa
                _copilot_key = request.api_key or COPILOT_TOKEN
                client = _oa.OpenAI(api_key=_copilot_key, base_url="https://models.github.ai/inference")
                stream = client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.3,
                    max_tokens=6000,
                    stream=True,
                )
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        text = chunk.choices[0].delta.content
                        accumulated += text
                        yield sse({"type": "chunk", "content": text})

            # --- OpenAI / Azure / OpenRouter streaming (openai-compatible) ---
            elif request.service_type in ("openai", "azure", "openrouter"):
                import openai as _oa
                if request.service_type == "openai":
                    _client = _oa.OpenAI(api_key=request.api_key, base_url="https://api.openai.com/v1")
                elif request.service_type == "azure":
                    _client = _oa.AzureOpenAI(
                        api_key=request.api_key,
                        azure_endpoint=request.server_url or "",
                        api_version="2024-02-01"
                    )
                else:  # openrouter
                    _client = _oa.OpenAI(api_key=request.api_key, base_url="https://openrouter.ai/api/v1")
                stream = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.3,
                    max_tokens=6000,
                    stream=True,
                )
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        text = chunk.choices[0].delta.content
                        accumulated += text
                        yield sse({"type": "chunk", "content": text})

            # --- Anthropic streaming ---
            elif request.service_type == "anthropic":
                import anthropic as _ant
                _ant_client = _ant.Anthropic(api_key=request.api_key)
                with _ant_client.messages.stream(
                    model=request.model,
                    max_tokens=6000,
                    system=SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}]
                ) as stream:
                    for text in stream.text_stream:
                        accumulated += text
                        yield sse({"type": "chunk", "content": text})

            # --- Gemini streaming ---
            elif request.service_type == "gemini":
                import google.generativeai as _genai
                _genai.configure(api_key=request.api_key)
                _gmodel = _genai.GenerativeModel(request.model)
                response = _gmodel.generate_content(
                    f"{SYSTEM_PROMPT}\n\n{user_prompt}",
                    stream=True
                )
                for chunk in response:
                    if chunk.text:
                        accumulated += chunk.text
                        yield sse({"type": "chunk", "content": chunk.text})

            else:
                yield sse({"type": "error", "message": f"Unsupported service: {request.service_type}"})
                return

            # --- Parse accumulated JSON ---
            yield sse({"type": "phase", "phase": "Parsing test cases…"})
            try:
                parsed = _parse_model_output(accumulated)
            except Exception as parse_err:
                yield sse({"type": "error", "message": f"JSON parse failed: {parse_err}. Raw preview: {accumulated[:300]}"})
                return

            yield sse({
                "type": "done",
                "test_cases": parsed.get("test_cases", []),
                "summary": parsed.get("summary"),
                "service_used": request.service_type,
                "model_used": request.model,
            })

        except Exception as e:
            import traceback
            traceback.print_exc()
            yield sse({"type": "error", "message": str(e)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/generate-test-cases", response_model=TestCaseResponse)
async def generate_test_cases(request: TestCaseRequest):
    """
    Generate security test cases from a threat model
    
    - **threat_model**: The threat model markdown content (output from threat analysis)
    - **service_type**: "ollama", "lmstudio", "openai", "copilot", "anthropic", "gemini", etc
    - **model**: Model name/ID to use
    """
    from app.ai_modules.test_case_generator.gen_tc_from_threatmodel import (
        generate_test_cases as gen_test_cases
    )
    
    try:
        # Validate service type
        if request.service_type not in VALID_SERVICE_TYPES:
            raise HTTPException(status_code=400, detail="Invalid service type")

        import openai as _oa
        import json as _j
        
        # Helper to normalize test case format
        def _normalize_test_cases(test_cases: list, raw_summary: dict = None) -> tuple:
            """Normalize test cases to match TestCaseItem schema"""
            normalized = []
            risk_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
            
            for idx, tc in enumerate(test_cases):
                # Ensure id is a string
                tc_id = str(tc.get("id", f"TC-{idx+1:03d}"))
                if not tc_id.startswith("TC-"):
                    tc_id = f"TC-{idx+1:03d}"
                
                # Ensure title exists
                title = tc.get("title") or tc.get("description") or f"Test Case {idx+1}"
                
                # Ensure risk_level exists
                risk = tc.get("risk_level", "Medium").capitalize()
                if risk not in risk_counts:
                    risk = "Medium"
                risk_counts[risk] += 1
                
                # Ensure execution exists for generated test cases
                execution = tc.get("execution")
                if not execution:
                    # Create default automated execution with curl command template
                    execution = {
                        "mode": "automated",
                        "tool": {
                            "name": "curl",
                            "command": [
                                "curl -X GET {{base_url}}/api/v1/health -H 'Authorization: Bearer {{token}}' -w '\\nHTTP_CODE:%{http_code}' -s"
                            ]
                        }
                    }
                
                normalized.append({
                    "id": tc_id,
                    "title": title,
                    "threat_id": tc.get("threat_id"),
                    "category": tc.get("category"),
                    "risk_level": risk,
                    "objective": tc.get("objective"),
                    "execution": execution,
                    "preconditions": tc.get("preconditions", []),
                    "assertions": tc.get("assertions", []),
                    "references": tc.get("references", []),
                    "steps": tc.get("steps", []),
                    "expected_result": tc.get("expected_result"),
                    "tools": tc.get("tools", [])
                })
            
            # Normalize summary
            summary = {
                "total_tests": len(normalized),
                "by_risk": {k: v for k, v in risk_counts.items() if v > 0},
                "coverage": raw_summary.get("coverage", []) if raw_summary else []
            }
            
            return normalized, summary
        
        # LM Studio - OpenAI-compatible API on localhost:1234
        if request.service_type == "lmstudio":
            try:
                _client = _oa.OpenAI(api_key="not-needed", base_url="http://localhost:1234/v1")
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                _normalized_tcs, _normalized_summary = _normalize_test_cases(_parsed.get("test_cases", []), _parsed.get("summary"))
                return {"success": True, "test_cases": _normalized_tcs, "summary": _normalized_summary, "service_used": "lmstudio", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"LM Studio failed: {str(e)}")

        # Ollama - OpenAI-compatible API on localhost:11434
        elif request.service_type == "ollama":
            try:
                _client = _oa.OpenAI(api_key="not-needed", base_url="http://localhost:11434/v1")
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                _normalized_tcs, _normalized_summary = _normalize_test_cases(_parsed.get("test_cases", []), _parsed.get("summary"))
                return {"success": True, "test_cases": _normalized_tcs, "summary": _normalized_summary, "service_used": "ollama", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Ollama failed: {str(e)}")

        # OpenAI - cloud API
        elif request.service_type == "openai":
            if not request.api_key:
                raise HTTPException(status_code=400, detail="OpenAI requires an API key")
            try:
                _client = _oa.OpenAI(api_key=request.api_key)
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "openai", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"OpenAI failed: {str(e)}")

        # Anthropic
        elif request.service_type == "anthropic":
            if not HAS_ANTHROPIC or not request.api_key:
                raise HTTPException(status_code=503, detail="Anthropic not available or API key missing")
            try:
                import anthropic as _ant
                _client = _ant.Anthropic(api_key=request.api_key)
                _message = _client.messages.create(
                    model=request.model,
                    max_tokens=4096,
                    system="You are a cybersecurity test case generation expert. Always respond with valid JSON.",
                    messages=[{"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}]
                )
                _text = _message.content[0].text
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "anthropic", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Anthropic failed: {str(e)}")

        # Gemini
        elif request.service_type == "gemini":
            if not HAS_GEMINI or not request.api_key:
                raise HTTPException(status_code=503, detail="Gemini not available or API key missing")
            try:
                import google.generativeai as _genai
                _genai.configure(api_key=request.api_key)
                _model = _genai.GenerativeModel(request.model)
                _resp = _model.generate_content(f"You are a cybersecurity test case generation expert. Always respond with valid JSON.\n\nGenerate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields.")
                _text = _resp.text
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "gemini", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Gemini failed: {str(e)}")

        # Copilot/GitHub Models
        elif request.service_type == "copilot":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="OpenAI SDK not available")
            try:
                _client = _oa.OpenAI(api_key=request.api_key or COPILOT_TOKEN, base_url="https://models.github.ai/inference")
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "copilot", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Copilot failed: {str(e)}")

        # Azure
        elif request.service_type == "azure":
            if not request.api_key or not request.server_url:
                raise HTTPException(status_code=400, detail="Azure requires API key and endpoint URL")
            try:
                _client = _oa.AzureOpenAI(api_key=request.api_key, azure_endpoint=request.server_url, api_version="2024-02-01")
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "azure", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Azure failed: {str(e)}")

        # OpenRouter
        elif request.service_type == "openrouter":
            if not request.api_key:
                raise HTTPException(status_code=400, detail="OpenRouter requires an API key")
            try:
                _client = _oa.OpenAI(api_key=request.api_key, base_url="https://openrouter.ai/api/v1")
                _resp = _client.chat.completions.create(
                    model=request.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                        {"role": "user", "content": f"Generate security test cases from this threat model:\n\n{request.threat_model[:8000]}\n\nReturn ONLY valid JSON with test_cases and summary fields."}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                _text = _resp.choices[0].message.content
                if _text.strip().startswith("```"):
                    _text = _text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                _parsed = _j.loads(_text) if _text.strip() else {"test_cases": [], "summary": {}}
                return {"success": True, "test_cases": _parsed.get("test_cases", []), "summary": _parsed.get("summary"), "service_used": "openrouter", "model_used": request.model}
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"OpenRouter failed: {str(e)}")

        # Fallback: Hugging Face
        elif request.service_type == "huggingface":
            result = gen_test_cases(markdown_content=request.threat_model, model=request.model, provider="huggingface")
            return {"success": True, "test_cases": result.get("test_cases", []), "summary": result.get("summary"), "meta": result.get("meta"), "service_used": "huggingface", "model_used": request.model}

        else:
            raise HTTPException(status_code=400, detail=f"Unsupported service type: {request.service_type}")
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Test case generation error: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
