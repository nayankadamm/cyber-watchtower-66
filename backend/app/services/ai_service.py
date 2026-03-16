"""
AI Service Manager - Handles Ollama and LMStudio integrations
"""
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class AIServiceManager:
    """Manages connections to Ollama and LMStudio AI services"""
    
    def __init__(
        self, 
        ollama_url: str = "http://localhost:11434",
        lmstudio_url: str = "http://localhost:1234"
    ):
        self.ollama_url = ollama_url
        self.lmstudio_url = lmstudio_url
        self.timeout = 600  # 5 minutes for AI generation
    
    def check_service_health(self, service_type: str, server_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Check if the specified AI service is running and accessible

        Args:
            service_type: "ollama" or "lmstudio"
            server_url: Optional URL override; falls back to instance default.

        Returns:
            Dict with 'available' (bool) and 'message' (str)
        """
        ollama_url = server_url if (server_url and service_type == "ollama") else self.ollama_url
        lmstudio_url = server_url if (server_url and service_type == "lmstudio") else self.lmstudio_url
        try:
            if service_type == "ollama":
                response = requests.get(
                    f"{ollama_url}/api/tags",
                    timeout=5
                )
                if response.status_code == 200:
                    return {
                        "available": True,
                        "message": "Ollama service is running",
                        "url": ollama_url
                    }
                else:
                    return {
                        "available": False,
                        "message": f"Ollama returned status {response.status_code}"
                    }
                    
            elif service_type == "lmstudio":
                response = requests.get(
                    f"{lmstudio_url}/v1/models",
                    timeout=5
                )
                if response.status_code == 200:
                    return {
                        "available": True,
                        "message": "LMStudio service is running",
                        "url": lmstudio_url
                    }
                else:
                    return {
                        "available": False,
                        "message": f"LMStudio returned status {response.status_code}"
                    }
            else:
                return {
                    "available": False,
                    "message": f"Unknown service type: {service_type}"
                }
                
        except requests.RequestException as e:
            logger.error(f"Error checking {service_type} health: {e}")
            return {
                "available": False,
                "message": f"Cannot connect to {service_type}: {str(e)}"
            }
    
    def get_available_models(self, service_type: str, server_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Get list of available models from the specified service

        Args:
            service_type: "ollama" or "lmstudio"
            server_url: Optional URL override; falls back to instance default.

        Returns:
            Dict with 'models' list and service info
        """
        ollama_url = server_url if (server_url and service_type == "ollama") else self.ollama_url
        lmstudio_url = server_url if (server_url and service_type == "lmstudio") else self.lmstudio_url
        try:
            if service_type == "ollama":
                response = requests.get(
                    f"{ollama_url}/api/tags",
                    timeout=10
                )
                if response.status_code == 200:
                    data = response.json()
                    models = []
                    for model in data.get("models", []):
                        models.append({
                            "id": model.get("name"),
                            "name": model.get("name"),
                            "size": str(model.get("size", "Unknown")),
                            "modified_at": model.get("modified_at"),
                        })
                    return {
                        "success": True,
                        "service": "ollama",
                        "models": models,
                        "count": len(models)
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Ollama API returned status {response.status_code}"
                    }
                    
            elif service_type == "lmstudio":
                response = requests.get(
                    f"{lmstudio_url}/v1/models",
                    timeout=10
                )
                if response.status_code == 200:
                    data = response.json()
                    models = []
                    for model in data.get("data", []):
                        models.append({
                            "id": model.get("id"),
                            "name": model.get("id"),
                            "status": "Available",
                            "object": model.get("object"),
                        })
                    return {
                        "success": True,
                        "service": "lmstudio",
                        "models": models,
                        "count": len(models)
                    }
                else:
                    return {
                        "success": False,
                        "error": f"LMStudio API returned status {response.status_code}"
                    }
            else:
                return {
                    "success": False,
                    "error": f"Unknown service type: {service_type}"
                }
                
        except requests.RequestException as e:
            logger.error(f"Error fetching models from {service_type}: {e}")
            return {
                "success": False,
                "error": f"Failed to fetch models: {str(e)}"
            }
    
    def generate_completion(
        self, 
        service_type: str,
        model: str,
        prompt: str,
        max_tokens: int = 4000,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        Generate AI completion using specified service and model
        
        Args:
            service_type: "ollama" or "lmstudio"
            model: Model name/ID
            prompt: Input prompt for the AI
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature (0.0-1.0)
            
        Returns:
            Dict with 'success' (bool), 'response' (str), and metadata
        """
        try:
            if service_type == "ollama":
                response = requests.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature
                        }
                    },
                    timeout=self.timeout
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return {
                        "success": True,
                        "response": result.get("response", ""),
                        "model": model,
                        "service": "ollama",
                        "timestamp": datetime.now().isoformat(),
                        "metrics": {
                            "total_duration": result.get("total_duration"),
                            "load_duration": result.get("load_duration"),
                            "prompt_eval_count": result.get("prompt_eval_count"),
                            "eval_count": result.get("eval_count"),
                        }
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Ollama API failed with status {response.status_code}: {response.text}"
                    }
                    
            elif service_type == "lmstudio":
                # LMStudio uses OpenAI-compatible chat completions API
                response = requests.post(
                    f"{self.lmstudio_url}/v1/chat/completions",
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "max_tokens": max_tokens,
                        "temperature": temperature
                    },
                    timeout=self.timeout
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return {
                        "success": True,
                        "response": result["choices"][0]["message"]["content"],
                        "model": model,
                        "service": "lmstudio",
                        "timestamp": datetime.now().isoformat(),
                        "metrics": {
                            "prompt_tokens": result.get("usage", {}).get("prompt_tokens"),
                            "completion_tokens": result.get("usage", {}).get("completion_tokens"),
                            "total_tokens": result.get("usage", {}).get("total_tokens"),
                        }
                    }
                else:
                    return {
                        "success": False,
                        "error": f"LMStudio API failed with status {response.status_code}: {response.text}"
                    }
            else:
                return {
                    "success": False,
                    "error": f"Unknown service type: {service_type}"
                }
                
        except requests.Timeout:
            logger.error(f"Timeout generating completion with {service_type}")
            return {
                "success": False,
                "error": "Request timed out. Try with a shorter prompt or simpler analysis."
            }
        except requests.RequestException as e:
            logger.error(f"Error generating completion with {service_type}: {e}")
            return {
                "success": False,
                "error": f"Request failed: {str(e)}"
            }
    
    def validate_model_availability(
        self,
        service_type: str,
        model: str
    ) -> Dict[str, Any]:
        """
        Validate that a specific model is available in the service
        
        Args:
            service_type: "ollama" or "lmstudio"
            model: Model name to validate
            
        Returns:
            Dict with 'available' (bool) and 'message' (str)
        """
        models_result = self.get_available_models(service_type)
        
        if not models_result.get("success"):
            return {
                "available": False,
                "message": models_result.get("error", "Failed to fetch models")
            }
        
        models = models_result.get("models", [])
        model_ids = [m.get("id") or m.get("name") for m in models]
        
        if model in model_ids:
            return {
                "available": True,
                "message": f"Model '{model}' is available in {service_type}"
            }
        else:
            return {
                "available": False,
                "message": f"Model '{model}' not found. Available models: {', '.join(model_ids[:5])}"
            }


# Singleton instance
ai_service = AIServiceManager()
