"""
AI Services API Endpoints
Handles threat modeling, log analysis, and test case generation
"""
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Optional, List
from pydantic import BaseModel
import tempfile
import os
from pathlib import Path

from app.services.ai_service import ai_service
from app.ai_modules.threat_modeler.threat_modeler_universal import UniversalThreatModeler
from app.ai_modules.threat_modeler.architecture_validator import ArchitectureValidator
from app.ai_modules.threat_modeler.diagram_parser import DiagramConverter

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
    service_type: str  # "ollama" or "lmstudio"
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
    Check if Ollama or LMStudio service is available
    
    - **service_type**: "ollama" or "lmstudio"
    """
    if service_type not in ["ollama", "lmstudio"]:
        raise HTTPException(status_code=400, detail="Invalid service type. Use 'ollama' or 'lmstudio'")
    
    health = ai_service.check_service_health(service_type)
    return health


@router.get("/models/{service_type}", response_model=ModelsResponse)
async def get_available_models(service_type: str):
    """
    Get list of available AI models from Ollama or LMStudio
    
    - **service_type**: "ollama" or "lmstudio"
    """
    if service_type not in ["ollama", "lmstudio"]:
        raise HTTPException(status_code=400, detail="Invalid service type. Use 'ollama' or 'lmstudio'")
    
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
    service_type: str = "ollama",
    model: str = None,
    analysis_mode: str = "basic",
    domain: str = "general",
    compliance: str = "",  # Comma-separated list
    background_tasks: BackgroundTasks = None
):
    """
    Generate threat model from uploaded architecture file
    
    - **file**: Architecture file (MD, TXT, YAML, VSDX, DrawIO)
    - **service_type**: "ollama" or "lmstudio"
    - **model**: Model name/ID
    - **analysis_mode**: "basic", "comprehensive", "matrix", "diagram"
    - **domain**: Application domain (finance, healthcare, etc.)
    - **compliance**: Comma-separated compliance frameworks
    """
    try:
        # Validate service type
        if service_type not in ["ollama", "lmstudio"]:
            raise HTTPException(status_code=400, detail="Invalid service type")
        
        # Check service health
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
        
        # Initialize threat modeler
        use_lmstudio = (service_type == "lmstudio")
        threat_modeler = UniversalThreatModeler(
            model=model,
            use_lmstudio=use_lmstudio
        )
        
        # Generate threat analysis
        if analysis_mode == "matrix":
            result = threat_modeler.generate_threat_matrix(architecture_content)
            if result.get("success"):
                threat_analysis = threat_modeler.format_threat_matrix(result, format_type="markdown")
            else:
                raise HTTPException(status_code=500, detail=result.get("error"))
        else:
            # Basic or comprehensive analysis
            result = threat_modeler.analyze_threats(
                architecture_content=architecture_content,
                domain=domain if domain != "general" else None,
                compliance=compliance_list if compliance_list else None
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
