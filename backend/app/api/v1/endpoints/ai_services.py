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
    if COPILOT_TOKEN:
        HAS_COPILOT = True
    else:
        print("⚠️  GitHub Models: GITHUB_TOKEN env var not set (PAT needs 'models:read' permission)")
except ImportError:
    print("⚠️  Copilot SDK not available (install: openai)")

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
    
    - **service_type**: "ollama", "lmstudio", "huggingface", or "copilot"
    """
    if service_type not in ["ollama", "lmstudio", "huggingface", "copilot"]:
        raise HTTPException(status_code=400, detail="Invalid service type. Use 'ollama', 'lmstudio', 'huggingface', or 'copilot'")
    
    if service_type == "huggingface":
        # Hugging Face runs locally, no server needed
        return {
            "available": HAS_HUGGINGFACE,
            "message": "Hugging Face Transformers available" if HAS_HUGGINGFACE else "Hugging Face not installed (pip install transformers torch accelerate)",
            "url": None
        }
    
    if service_type == "copilot":
        # Copilot SDK uses GitHub token, cloud-based
        return {
            "available": HAS_COPILOT,
            "message": "GitHub Models API available via GitHub token" if HAS_COPILOT else "GitHub Models not available. Set GITHUB_TOKEN env var (PAT with 'models:read' permission) and install openai package.",
            "url": None
        }
    
    health = ai_service.check_service_health(service_type)
    return health


@router.get("/models/{service_type}", response_model=ModelsResponse)
async def get_available_models(service_type: str):
    """
    Get list of available AI models from Ollama, LMStudio, or Hugging Face
    
    - **service_type**: "ollama", "lmstudio", "huggingface", or "copilot"
    """
    if service_type not in ["ollama", "lmstudio", "huggingface", "copilot"]:
        raise HTTPException(status_code=400, detail="Invalid service type. Use 'ollama', 'lmstudio', 'huggingface', or 'copilot'")
    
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
        if service_type not in ["ollama", "lmstudio", "huggingface", "copilot"]:
            raise HTTPException(status_code=400, detail="Invalid service type")
        
        # Check service health
        if service_type == "huggingface":
            if not HAS_HUGGINGFACE:
                raise HTTPException(
                    status_code=503,
                    detail="Hugging Face Transformers not installed. Run: pip install transformers torch accelerate"
                )
            # Default model for Hugging Face if not specified
            if not model:
                model = "meta-llama/Llama-3.2-1B-Instruct"
        elif service_type == "copilot":
            if not HAS_COPILOT:
                raise HTTPException(
                    status_code=503,
                    detail="GitHub Models not available. Set GITHUB_TOKEN env var (PAT with 'models:read' permission) and install openai package."
                )
            # Default model for Copilot if not specified
            if not model:
                model = "openai/gpt-4o"
        else:
            health = ai_service.check_service_health(service_type)
            if not health.get("available"):
                raise HTTPException(
                    status_code=503, 
                    detail=f"{service_type.capitalize()} service is not available: {health.get('message')}"
                )
            
            # If model not specified, get first available model
            if not model:
                models_response = ai_service.get_available_models(service_type)
                if not models_response.get("success") or not models_response.get("models"):
                    raise HTTPException(
                        status_code=503,
                        detail=f"No models available for {service_type}"
                    )
                model = models_response["models"][0]["id"]
            
            # Validate model availability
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
            if not HAS_HUGGINGFACE:
                raise HTTPException(
                    status_code=503,
                    detail="Hugging Face dependencies not installed"
                )
            threat_modeler = UniversalThreatModeler(
                model=model,
                backend="huggingface"
            )
            # Load the HuggingFace model
            if not threat_modeler.load_model():
                raise HTTPException(
                    status_code=500,
                    detail="Failed to load Hugging Face model"
                )
        elif service_type == "copilot":
            if not HAS_COPILOT:
                raise HTTPException(
                    status_code=503,
                    detail="Copilot SDK not available"
                )
            threat_modeler = UniversalThreatModeler(
                model=model,
                backend="copilot",
                copilot_token=COPILOT_TOKEN
            )
            # Initialize Copilot client
            if not threat_modeler.load_model():
                raise HTTPException(
                    status_code=500,
                    detail="Failed to initialize GitHub Models client. Check GITHUB_TOKEN has 'models:read' permission."
                )
        else:
            # Ollama or LMStudio
            threat_modeler = UniversalThreatModeler(
                model=model,
                backend=service_type
            )
        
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
        if service_type not in ["ollama", "lmstudio", "huggingface", "copilot"]:
            raise HTTPException(status_code=400, detail="Invalid service type")
        
        # Check service health
        if service_type == "huggingface":
            if not HAS_HUGGINGFACE:
                raise HTTPException(status_code=503, detail="Hugging Face not installed. Run: pip install transformers torch accelerate")
            if not model:
                model = "meta-llama/Llama-3.2-1B-Instruct"
        elif service_type == "copilot":
            if not HAS_COPILOT:
                raise HTTPException(status_code=503, detail="GitHub Models not available. Set GITHUB_TOKEN env var (PAT with 'models:read' permission) and install openai package.")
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
            threat_modeler = UniversalThreatModeler(model=model, backend="copilot", copilot_token=COPILOT_TOKEN)
            if not threat_modeler.load_model():
                raise HTTPException(status_code=500, detail="Failed to init GitHub Models client. Check GITHUB_TOKEN has 'models:read' permission.")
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

                    # Phase 2: Generate matrix (non-streamed, sent as single chunk)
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
                    yield sse({"type": "error", "message": "GitHub Models not available. Set GITHUB_TOKEN."})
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
                client = _oa.OpenAI(api_key=COPILOT_TOKEN, base_url="https://models.github.ai/inference")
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
    - **service_type**: "ollama", "lmstudio", "huggingface", or "copilot"
    - **model**: Model name/ID to use
    """
    from app.ai_modules.test_case_generator.gen_tc_from_threatmodel import (
        generate_test_cases as gen_test_cases,
        check_ollama_running,
        check_lmstudio_running
    )
    from datetime import datetime
    
    try:
        # Validate service type
        if request.service_type not in ["ollama", "lmstudio", "huggingface", "copilot"]:
            raise HTTPException(status_code=400, detail="Invalid service type")
        
        # Check service availability
        if request.service_type == "ollama":
            if not check_ollama_running():
                raise HTTPException(status_code=503, detail="Ollama is not running")
        elif request.service_type == "lmstudio":
            if not check_lmstudio_running("http://localhost:1234"):
                raise HTTPException(status_code=503, detail="LMStudio is not running")
        elif request.service_type == "huggingface":
            if not HAS_HUGGINGFACE:
                raise HTTPException(
                    status_code=503,
                    detail="Hugging Face not available. Run: pip install transformers torch accelerate"
                )
        elif request.service_type == "copilot":
            if not HAS_COPILOT:
                raise HTTPException(
                    status_code=503,
                    detail="Copilot SDK not available. Set GITHUB_TOKEN env var and install openai package"
                )
            
            # Handle copilot test case generation directly via OpenAI-compatible API
            import openai
            copilot_client = openai.OpenAI(
                api_key=COPILOT_TOKEN,
                base_url="https://api.githubcopilot.com"
            )
            
            copilot_prompt = f"""You are a cybersecurity test engineer. Based on the following threat model, generate detailed security test cases.

Threat Model:
{request.threat_model[:8000]}

Generate test cases in JSON format with this structure:
{{
  "test_cases": [
    {{
      "id": "TC-001",
      "title": "Test case title",
      "threat_id": "Related threat ID",
      "category": "Category (e.g., Authentication, Authorization, Input Validation)",
      "risk_level": "Critical/High/Medium/Low",
      "objective": "What this test validates",
      "preconditions": ["precondition 1"],
      "steps": ["step 1", "step 2"],
      "expected_result": "Expected outcome",
      "tools": ["tool1"],
      "references": ["OWASP reference"]
    }}
  ],
  "summary": {{
    "total_tests": 10,
    "by_risk": {{"Critical": 2, "High": 3, "Medium": 3, "Low": 2}},
    "coverage": ["Authentication", "Authorization"]
  }}
}}

Return ONLY valid JSON, no markdown formatting."""
            
            copilot_response = copilot_client.chat.completions.create(
                model=request.model,
                messages=[
                    {"role": "system", "content": "You are a cybersecurity test case generation expert. Always respond with valid JSON."},
                    {"role": "user", "content": copilot_prompt}
                ],
                temperature=0.3,
                max_tokens=4096
            )
            
            import json
            response_text = copilot_response.choices[0].message.content
            # Try to parse JSON from response
            try:
                # Strip markdown code blocks if present
                if response_text.strip().startswith("```"):
                    response_text = response_text.strip().split("\n", 1)[1].rsplit("```", 1)[0]
                parsed = json.loads(response_text)
            except json.JSONDecodeError:
                parsed = {"test_cases": [], "summary": {"total_tests": 0, "by_risk": {}, "coverage": []}}
            
            return {
                "success": True,
                "test_cases": parsed.get("test_cases", []),
                "summary": parsed.get("summary"),
                "service_used": "copilot",
                "model_used": request.model
            }
        
        # Generate test cases
        result = gen_test_cases(
            markdown_content=request.threat_model,
            model=request.model,
            provider=request.service_type if request.service_type != "huggingface" else "ollama"  # Fallback for now
        )
        
        return {
            "success": True,
            "test_cases": result.get("test_cases", []),
            "summary": result.get("summary"),
            "meta": result.get("meta"),
            "service_used": request.service_type,
            "model_used": request.model
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Test case generation error: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Test case generation failed: {str(e)}")
