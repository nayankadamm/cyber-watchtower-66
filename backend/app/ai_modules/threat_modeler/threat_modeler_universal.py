#!/usr/bin/env python3
"""
Universal Threat Modeler that supports Ollama, LMStudio, Hugging Face, and Copilot APIs
Test with: python threat_modeler_universal.py -f test_architecture.md --model llama3.2:1b --ollama
"""

import argparse
import json
import sys
import os
import re
import subprocess
import requests
from datetime import datetime
from typing import Dict, List, Optional, Any

# Try to import Hugging Face dependencies
HAS_HUGGINGFACE = False
try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline, BitsAndBytesConfig
    from huggingface_hub import login, HfFolder
    HAS_HUGGINGFACE = True
except ImportError:
    pass

# Try to import OpenAI for Copilot SDK and cloud providers
HAS_OPENAI = False
try:
    import openai
    HAS_OPENAI = True
except ImportError:
    pass

# Try to import Anthropic SDK
HAS_ANTHROPIC = False
try:
    import anthropic as _anthropic_sdk
    HAS_ANTHROPIC = True
except ImportError:
    pass

# Try to import Google Generative AI SDK
HAS_GEMINI = False
try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    pass

# Import architecture validator
HAS_VALIDATOR = False
try:
    from .architecture_validator import ArchitectureValidator
    HAS_VALIDATOR = True
except ImportError:
    try:
        from architecture_validator import ArchitectureValidator
        HAS_VALIDATOR = True
    except ImportError:
        print("⚠️  Architecture validator not available", file=sys.stderr)
        ArchitectureValidator = None

# Import diagram converter
HAS_DIAGRAM_CONVERTER = False
try:
    from .diagram_parser import DiagramConverter
    HAS_DIAGRAM_CONVERTER = True
except ImportError:
    try:
        from diagram_parser import DiagramConverter
        HAS_DIAGRAM_CONVERTER = True
    except ImportError:
        print("⚠️  Diagram parser not available", file=sys.stderr)
        DiagramConverter = None


class UniversalThreatModeler:
    def __init__(self, model: str = "llama3.2:1b", backend: str = "ollama",
                 ollama_url: str = "http://localhost:11434",
                 lmstudio_url: str = "http://localhost:1234",
                 copilot_token: Optional[str] = None,
                 hf_token: Optional[str] = None,
                 api_key: Optional[str] = None,
                 azure_url: str = "",
                 device: str = "auto",
                 load_in_8bit: bool = False,
                 load_in_4bit: bool = False,
                 max_new_tokens: int = 4096,
                 cache_dir: Optional[str] = None,
                 use_lmstudio: bool = False):  # Legacy support
        """
        Initialize Universal Threat Modeler with multiple backend support
        
        Args:
            model: Model name/ID
            backend: Backend type - "ollama", "lmstudio", "huggingface", "copilot",
                     "openai", "anthropic", "gemini", "azure", or "openrouter"
            ollama_url: Ollama server URL
            lmstudio_url: LMStudio server URL
            copilot_token: GitHub token for Copilot API
            hf_token: Hugging Face API token (for gated models)
            api_key: Generic API key for cloud providers (OpenAI, Anthropic, Gemini, Azure, OpenRouter)
            azure_url: Azure OpenAI endpoint URL
            device: Device for HF models ("auto", "cuda", "cpu", "mps")
            load_in_8bit: Use 8-bit quantization for HF models
            load_in_4bit: Use 4-bit quantization for HF models
            max_new_tokens: Max tokens to generate
            cache_dir: Cache directory for HF models
            use_lmstudio: Legacy parameter (deprecated, use backend="lmstudio")
        """
        self.model = model

        # Handle legacy use_lmstudio parameter
        if use_lmstudio:
            backend = "lmstudio"

        self.backend = backend.lower()
        self.ollama_url = ollama_url
        self.lmstudio_url = lmstudio_url
        self.copilot_token = copilot_token or os.environ.get("GITHUB_TOKEN")
        self.hf_token = hf_token or os.environ.get("HF_TOKEN")
        self.api_key = api_key  # generic key for cloud providers
        self.azure_url = azure_url
        self.device = device
        self.load_in_8bit = load_in_8bit
        self.load_in_4bit = load_in_4bit
        self.max_new_tokens = max_new_tokens
        self.cache_dir = cache_dir or os.path.expanduser("~/.cache/huggingface/hub")

        # Legacy support
        self.use_lmstudio = (backend == "lmstudio")

        # HuggingFace-specific attributes
        self.hf_model = None
        self.hf_tokenizer = None
        self.hf_pipe = None

        # Copilot client
        self.copilot_client = None

        # Cloud provider clients
        self.openai_client = None
        self.anthropic_client = None
        self.gemini_model = None
        self.stride_categories = {
            "S": "Spoofing",
            "T": "Tampering", 
            "R": "Repudiation",
            "I": "Information Disclosure",
            "D": "Denial of Service",
            "E": "Elevation of Privilege"
        }
        self.domains = {
            "general": "General Purpose",
            "finance": "Financial Services",
            "healthcare": "Healthcare & Medical",
            "ecommerce": "E-Commerce & Retail",
            "government": "Government & Public Sector",
            "education": "Education",
            "manufacturing": "Manufacturing & Industrial",
            "technology": "Technology & SaaS",
            "energy": "Energy & Utilities",
            "cloud": "Cloud Infrastructure",
            "mobile": "Mobile Applications",
            "api": "API Services",
            "blockchain": "Blockchain & Crypto",
            "gaming": "Gaming",
            "automotive": "Automotive & Mobility",
            "industrial": "Industrial Control Systems",
            "embedded": "Embedded Systems",
            "iot": "IoT & Edge",
            "robotics": "Robotics & Automation",
            "aerospace": "Aerospace & Avionics"
        }
        self.compliance_frameworks = {
            "pci-dss": "PCI-DSS (Payment Card Industry Data Security Standard)",
            "hipaa": "HIPAA (Health Insurance Portability and Accountability Act)",
            "gdpr": "GDPR (General Data Protection Regulation)",
            "soc2": "SOC 2 (Service Organization Control 2)",
            "iso27001": "ISO 27001 (Information Security Management)",
            "nist": "NIST Cybersecurity Framework",
            "owasp": "OWASP (Open Web Application Security Project)",
            "fedramp": "FedRAMP (Federal Risk and Authorization Management Program)",
            "ccpa": "CCPA (California Consumer Privacy Act)",
            "sox": "SOX (Sarbanes-Oxley Act)",
            "fisma": "FISMA (Federal Information Security Management Act)",
            "iso21434": "ISO 21434 (Road vehicles — cybersecurity engineering)",
            "iso26262": "ISO 26262 (Road vehicles — functional safety)",
            "unr155": "UN R155 (UNECE vehicle cybersecurity regulation)",
            "iec62443": "IEC 62443 (Industrial automation and control systems security)",
            "iso22301": "ISO 22301 (Business continuity management)",
            "none": "No specific compliance requirements"
        }
        
        # Initialize diagram converter if available
        self.diagram_converter = (
            DiagramConverter() if HAS_DIAGRAM_CONVERTER and DiagramConverter is not None else None
        )
    
    def load_model(self) -> bool:
        """
        Load model for backends that require it (HuggingFace)
        For API-based backends (Ollama/LMStudio/Copilot), this is a no-op
        
        Returns:
            True if model loaded successfully or not needed
        """
        if self.backend == "huggingface":
            if not HAS_HUGGINGFACE:
                print("❌ Hugging Face dependencies not installed", file=sys.stderr)
                print("   Run: pip install transformers torch accelerate huggingface_hub", file=sys.stderr)
                return False
            
            try:
                print(f"🔄 Loading Hugging Face model: {self.model}", file=sys.stderr)
                print(f"   Cache directory: {self.cache_dir}", file=sys.stderr)
                
                # Authenticate if token provided
                if self.hf_token:
                    login(token=self.hf_token)
                    print("✅ Authenticated with Hugging Face Hub", file=sys.stderr)
                
                # Determine device
                if self.device == "auto":
                    if torch.cuda.is_available():
                        device_map = "auto"
                        print("   Using CUDA GPU", file=sys.stderr)
                    elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                        device_map = "mps"
                        print("   Using Apple MPS", file=sys.stderr)
                    else:
                        device_map = "cpu"
                        print("   Using CPU (this will be slow)", file=sys.stderr)
                else:
                    device_map = self.device
                
                # Configure quantization
                quantization_config = None
                torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
                
                if self.load_in_4bit:
                    print("   Using 4-bit quantization", file=sys.stderr)
                    quantization_config = BitsAndBytesConfig(
                        load_in_4bit=True,
                        bnb_4bit_compute_dtype=torch.float16,
                        bnb_4bit_use_double_quant=True,
                        bnb_4bit_quant_type="nf4"
                    )
                elif self.load_in_8bit:
                    print("   Using 8-bit quantization", file=sys.stderr)
                    quantization_config = BitsAndBytesConfig(load_in_8bit=True)
                
                # Load tokenizer
                print("   Loading tokenizer...", file=sys.stderr)
                self.hf_tokenizer = AutoTokenizer.from_pretrained(
                    self.model,
                    cache_dir=self.cache_dir,
                    trust_remote_code=True
                )
                
                if self.hf_tokenizer.pad_token is None:
                    self.hf_tokenizer.pad_token = self.hf_tokenizer.eos_token
                
                # Load model
                print("   Loading model weights...", file=sys.stderr)
                model_kwargs = {
                    "cache_dir": self.cache_dir,
                    "trust_remote_code": True,
                    "torch_dtype": torch_dtype,
                }
                
                if quantization_config:
                    model_kwargs["quantization_config"] = quantization_config
                else:
                    model_kwargs["device_map"] = device_map
                
                self.hf_model = AutoModelForCausalLM.from_pretrained(
                    self.model,
                    **model_kwargs
                )
                
                # Create pipeline
                self.hf_pipe = pipeline(
                    "text-generation",
                    model=self.hf_model,
                    tokenizer=self.hf_tokenizer,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9,
                    repetition_penalty=1.2
                )
                
                print("✅ Model loaded successfully!", file=sys.stderr)
                return True
                
            except Exception as e:
                print(f"❌ Failed to load model: {e}", file=sys.stderr)
                import traceback
                traceback.print_exc(file=sys.stderr)
                return False
        
        elif self.backend == "copilot":
            if not HAS_OPENAI:
                print("❌ OpenAI package not installed", file=sys.stderr)
                print("   Run: pip install openai", file=sys.stderr)
                return False

            effective_token = self.api_key or self.copilot_token
            if not effective_token:
                print("❌ GITHUB_TOKEN not set. Create a PAT with 'models:read' permission.", file=sys.stderr)
                return False

            try:
                self.copilot_client = openai.OpenAI(
                    api_key=effective_token,
                    base_url="https://models.github.ai"
                )
                print("✅ GitHub Models client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize Copilot: {e}", file=sys.stderr)
                return False

        elif self.backend == "openai":
            if not HAS_OPENAI:
                print("❌ OpenAI package not installed", file=sys.stderr)
                return False
            if not self.api_key:
                print("❌ OpenAI API key not provided", file=sys.stderr)
                return False
            try:
                self.openai_client = openai.OpenAI(
                    api_key=self.api_key,
                    base_url="https://api.openai.com/v1"
                )
                print("✅ OpenAI client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize OpenAI: {e}", file=sys.stderr)
                return False

        elif self.backend == "anthropic":
            if not HAS_ANTHROPIC:
                print("❌ Anthropic package not installed. Run: pip install anthropic", file=sys.stderr)
                return False
            if not self.api_key:
                print("❌ Anthropic API key not provided", file=sys.stderr)
                return False
            try:
                self.anthropic_client = _anthropic_sdk.Anthropic(api_key=self.api_key)
                print("✅ Anthropic client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize Anthropic: {e}", file=sys.stderr)
                return False

        elif self.backend == "gemini":
            if not HAS_GEMINI:
                print("❌ google-generativeai package not installed. Run: pip install google-generativeai", file=sys.stderr)
                return False
            if not self.api_key:
                print("❌ Gemini API key not provided", file=sys.stderr)
                return False
            try:
                genai.configure(api_key=self.api_key)
                self.gemini_model = genai.GenerativeModel(self.model)
                print("✅ Gemini client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize Gemini: {e}", file=sys.stderr)
                return False

        elif self.backend == "azure":
            if not HAS_OPENAI:
                print("❌ OpenAI package not installed", file=sys.stderr)
                return False
            if not self.api_key:
                print("❌ Azure OpenAI API key not provided", file=sys.stderr)
                return False
            if not self.azure_url:
                print("❌ Azure OpenAI endpoint URL not provided", file=sys.stderr)
                return False
            try:
                self.openai_client = openai.AzureOpenAI(
                    api_key=self.api_key,
                    azure_endpoint=self.azure_url,
                    api_version="2024-02-01"
                )
                print("✅ Azure OpenAI client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize Azure OpenAI: {e}", file=sys.stderr)
                return False

        elif self.backend == "openrouter":
            if not HAS_OPENAI:
                print("❌ OpenAI package not installed", file=sys.stderr)
                return False
            if not self.api_key:
                print("❌ OpenRouter API key not provided", file=sys.stderr)
                return False
            try:
                self.openai_client = openai.OpenAI(
                    api_key=self.api_key,
                    base_url="https://openrouter.ai/api/v1"
                )
                print("✅ OpenRouter client initialized", file=sys.stderr)
                return True
            except Exception as e:
                print(f"❌ Failed to initialize OpenRouter: {e}", file=sys.stderr)
                return False

        # For Ollama/LMStudio, no model loading needed
        return True
    
    def check_connection(self) -> bool:
        """Check if the selected AI service is running"""
        if self.backend == "huggingface":
            return self.hf_pipe is not None
        elif self.backend == "copilot":
            return self.copilot_client is not None
        
        try:
            if self.backend == "lmstudio":
                response = requests.get(f"{self.lmstudio_url}/v1/models", timeout=5)
                return response.status_code == 200
            else:  # ollama
                response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
                return response.status_code == 200
        except requests.RequestException:
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        if self.backend in ["huggingface", "copilot"]:
            # These backends don't use model listing
            return []
        
        try:
            if self.backend == "lmstudio":
                response = requests.get(f"{self.lmstudio_url}/v1/models", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    return [model["id"] for model in data.get("data", [])]
            else:  # ollama
                response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    return [model["name"] for model in data.get("models", [])]
            return []
        except requests.RequestException:
            return []

    def generate_analysis(self, prompt: str) -> Dict:
        """Generate threat analysis using configured backend"""
        print(f"🔍 DEBUG generate_analysis: backend={self.backend}, model={self.model}, prompt_len={len(prompt)}", file=sys.stderr)
        try:
            if self.backend == "huggingface":
                # Use Hugging Face Transformers
                if self.hf_pipe is None:
                    return {"success": False, "error": "Model not loaded. Call load_model() first."}
                
                # Format as chat message for instruction-tuned models
                if "Instruct" in self.model or "Chat" in self.model or "-it" in self.model:
                    messages = [{"role": "user", "content": prompt}]
                    
                    if hasattr(self.hf_tokenizer, 'apply_chat_template'):
                        formatted_prompt = self.hf_tokenizer.apply_chat_template(
                            messages, 
                            tokenize=False, 
                            add_generation_prompt=True
                        )
                    else:
                        formatted_prompt = f"User: {prompt}\n\nAssistant:"
                else:
                    formatted_prompt = prompt
                
                result = self.hf_pipe(
                    formatted_prompt,
                    return_full_text=False,
                    pad_token_id=self.hf_tokenizer.eos_token_id
                )
                
                response_text = result[0]["generated_text"]
                return {"success": True, "response": response_text}
            
            elif self.backend == "copilot":
                # Use GitHub Copilot via OpenAI-compatible API
                if self.copilot_client is None:
                    return {"success": False, "error": "Copilot not initialized. Call load_model() first."}

                copilot_response = self.copilot_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity threat modeling expert."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )

                content = copilot_response.choices[0].message.content
                return {"success": True, "response": content}

            elif self.backend in ("openai", "azure", "openrouter"):
                if self.openai_client is None:
                    return {"success": False, "error": f"{self.backend} client not initialized. Call load_model() first."}

                response = self.openai_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity threat modeling expert."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=4096
                )
                content = response.choices[0].message.content
                return {"success": True, "response": content}

            elif self.backend == "anthropic":
                if self.anthropic_client is None:
                    return {"success": False, "error": "Anthropic client not initialized. Call load_model() first."}

                message = self.anthropic_client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system="You are a cybersecurity threat modeling expert.",
                    messages=[{"role": "user", "content": prompt}]
                )
                content = message.content[0].text
                return {"success": True, "response": content}

            elif self.backend == "gemini":
                if self.gemini_model is None:
                    return {"success": False, "error": "Gemini client not initialized. Call load_model() first."}

                response = self.gemini_model.generate_content(
                    f"You are a cybersecurity threat modeling expert.\n\n{prompt}"
                )
                content = response.text
                return {"success": True, "response": content}

            elif self.backend == "lmstudio":
                # Use OpenAI-compatible API for LMStudio
                response = requests.post(
                    f"{self.lmstudio_url}/v1/chat/completions",
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "max_tokens": 4096,
                        "temperature": 0.7,
                        "top_p": 0.9,
                        "frequency_penalty": 0.3,
                        "presence_penalty": 0.3,
                        "repeat_penalty": 1.2,
                        "stop": ["\n\n\n\n", "---END---"]
                    },
                    timeout=300
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    return {"success": True, "response": content}
                else:
                    return {"success": False, "error": f"LMStudio API failed: {response.status_code}"}
            
            else:  # ollama (default)
                # Use Ollama API
                response = requests.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.7,
                            "num_predict": 4096,
                            "repeat_penalty": 1.2,
                            "repeat_last_n": 128,
                            "top_p": 0.9,
                            "stop": ["\n\n\n\n", "---END---"]
                        }
                    },
                    timeout=300
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return {"success": True, "response": result.get("response", "")}
                else:
                    return {"success": False, "error": f"Ollama API failed: {response.status_code}"}
                    
        except requests.RequestException as e:
            return {"success": False, "error": f"Request failed: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Analysis failed: {str(e)}"}

    def generate_analysis_stream(self, prompt: str):
        """Generate threat analysis with streaming - yields text chunks as they arrive"""
        import json as _json
        
        try:
            if self.backend == "ollama":
                # Ollama supports streaming natively
                response = requests.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": True,
                        "options": {
                            "temperature": 0.7,
                            "num_predict": 4096,
                            "repeat_penalty": 1.2,
                            "repeat_last_n": 128,
                            "top_p": 0.9,
                            "stop": ["\n\n\n\n", "---END---"]
                        }
                    },
                    timeout=300,
                    stream=True
                )
                
                if response.status_code != 200:
                    yield {"error": f"Ollama API failed: {response.status_code}"}
                    return
                
                for line in response.iter_lines():
                    if line:
                        try:
                            chunk = _json.loads(line)
                            text = chunk.get("response", "")
                            if text:
                                yield {"chunk": text}
                            if chunk.get("done", False):
                                return
                        except _json.JSONDecodeError:
                            continue
            
            elif self.backend == "lmstudio":
                # LMStudio supports OpenAI-compatible streaming
                response = requests.post(
                    f"{self.lmstudio_url}/v1/chat/completions",
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "max_tokens": 4096,
                        "temperature": 0.7,
                        "top_p": 0.9,
                        "frequency_penalty": 0.3,
                        "presence_penalty": 0.3,
                        "repeat_penalty": 1.2,
                        "stop": ["\n\n\n\n", "---END---"],
                        "stream": True
                    },
                    timeout=300,
                    stream=True
                )
                
                if response.status_code != 200:
                    yield {"error": f"LMStudio API failed: {response.status_code}"}
                    return
                
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode("utf-8") if isinstance(line, bytes) else line
                        if line_str.startswith("data: "):
                            data_str = line_str[6:]
                            if data_str.strip() == "[DONE]":
                                return
                            try:
                                chunk = _json.loads(data_str)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                text = delta.get("content", "")
                                if text:
                                    yield {"chunk": text}
                            except _json.JSONDecodeError:
                                continue
            
            elif self.backend == "copilot":
                # Copilot via OpenAI SDK with streaming
                if self.copilot_client is None:
                    yield {"error": "Copilot not initialized. Call load_model() first."}
                    return

                stream = self.copilot_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity threat modeling expert."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=4096,
                    stream=True
                )

                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield {"chunk": chunk.choices[0].delta.content}

            elif self.backend in ("openai", "azure", "openrouter"):
                if self.openai_client is None:
                    yield {"error": f"{self.backend} client not initialized. Call load_model() first."}
                    return

                stream = self.openai_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a cybersecurity threat modeling expert."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=4096,
                    stream=True
                )

                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield {"chunk": chunk.choices[0].delta.content}

            elif self.backend == "anthropic":
                if self.anthropic_client is None:
                    yield {"error": "Anthropic client not initialized. Call load_model() first."}
                    return

                with self.anthropic_client.messages.stream(
                    model=self.model,
                    max_tokens=4096,
                    system="You are a cybersecurity threat modeling expert.",
                    messages=[{"role": "user", "content": prompt}]
                ) as stream:
                    for text in stream.text_stream:
                        yield {"chunk": text}

            elif self.backend == "gemini":
                if self.gemini_model is None:
                    yield {"error": "Gemini client not initialized. Call load_model() first."}
                    return

                # Gemini streaming
                response = self.gemini_model.generate_content(
                    f"You are a cybersecurity threat modeling expert.\n\n{prompt}",
                    stream=True
                )
                for chunk in response:
                    if chunk.text:
                        yield {"chunk": chunk.text}

            elif self.backend == "huggingface":
                # HuggingFace Transformers doesn't support true streaming easily,
                # so we fall back to non-streaming and yield the full result
                result = self.generate_analysis(prompt)
                if result["success"]:
                    # Yield in chunks to simulate streaming for large responses
                    text = result["response"]
                    chunk_size = 50  # characters per chunk
                    for i in range(0, len(text), chunk_size):
                        yield {"chunk": text[i:i + chunk_size]}
                else:
                    yield {"error": result["error"]}
            
            else:
                yield {"error": f"Unknown backend: {self.backend}"}
                
        except requests.RequestException as e:
            yield {"error": f"Request failed: {str(e)}"}
        except Exception as e:
            yield {"error": f"Streaming failed: {str(e)}"}

    def create_stride_prompt(self, architecture_content: str, focus_areas: Optional[List[str]] = None, 
                            domain: Optional[str] = None, compliance: Optional[List[str]] = None) -> str:
        """Create STRIDE-based threat modeling prompt"""
        focus_filter = ""
        if focus_areas:
            focus_filter = f"\nFocus particularly on these STRIDE categories: {', '.join([f'{cat} ({self.stride_categories[cat]})' for cat in focus_areas])}\n"

        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain Context:** This system operates in the {self.domains[domain]} domain. Consider domain-specific threats, security best practices, and common attack vectors relevant to {self.domains[domain]}.\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [f"{self.compliance_frameworks.get(c, c)}" for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance & Regulatory Requirements:** This system must comply with: {', '.join(frameworks)}. Identify threats related to compliance violations, data protection requirements, audit controls, and regulatory penalties.\n"

        prompt = f"""
You are an expert cybersecurity architect and threat modeling specialist. Analyze the following system architecture and create a comprehensive threat model using the STRIDE methodology.

{focus_filter}{domain_context}{compliance_context}

Please provide your analysis in this structured format:

## 🏗️ ARCHITECTURE OVERVIEW
Brief summary of the system architecture and key components

## 🛡️ STRIDE THREAT ANALYSIS

### 🎭 SPOOFING THREATS
- Threat scenarios where attackers impersonate users/systems
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 🔧 TAMPERING THREATS  
- Threat scenarios involving unauthorized data/system modification
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 📝 REPUDIATION THREATS
- Threat scenarios where users deny performing actions
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 📊 INFORMATION DISCLOSURE THREATS
- Threat scenarios involving unauthorized access to sensitive data
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 🚫 DENIAL OF SERVICE THREATS
- Threat scenarios that could make systems unavailable
- Affected components and attack vectors
- Risk level (High/Medium/Low)

### 👑 ELEVATION OF PRIVILEGE THREATS
- Threat scenarios where attackers gain unauthorized higher privileges
- Affected components and attack vectors
- Risk level (High/Medium/Low)

## 🎯 TOP PRIORITY THREATS
List the 5 most critical threats ranked by risk

## 🛠️ MITIGATION STRATEGIES
Specific security controls for high-priority threats, please be specific to the exact places in the architecture.

## 📋 SECURITY REQUIREMENTS
Recommended security requirements to implement, please be specific to the exact places in the architecture.

## ⚖️ COMPLIANCE & REGULATORY CONSIDERATIONS
{f"Specific threats and controls related to {compliance_context.split(': ')[1] if compliance_context else 'N/A'}" if compliance_context else ""}
- Data protection and privacy requirements
- Audit and logging requirements
- Access control and authentication requirements
- Encryption and data handling requirements
- Incident response and breach notification requirements

Architecture to analyze:
{architecture_content}

Don't give generic advice, guidelines, or best practices.
Please be thorough and specific based on the actual architecture provided.
"""
        return prompt

    # ─────────────────────────────────────────────────────────────
    # PASTA  (Process for Attack Simulation & Threat Analysis)
    # ─────────────────────────────────────────────────────────────

    def create_pasta_prompt(self, architecture_content: str,
                            domain: Optional[str] = None,
                            compliance: Optional[List[str]] = None) -> str:
        """Create PASTA 7-stage threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance Requirements:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect. Analyze the following system architecture using the PASTA (Process for Attack Simulation and Threat Analysis) methodology — a risk-centric, attacker-focused 7-stage framework.
{domain_context}{compliance_context}

Produce a structured PASTA threat model covering all 7 stages:

## Stage I — Define Objectives
- Business objectives and security objectives
- Risk appetite and tolerance
- Key assets requiring protection

## Stage II — Define Technical Scope
- Application components, services, and dependencies
- Data flows, trust boundaries, and network topology
- Technologies and platforms involved

## Stage III — Application Decomposition
- Enumerate all components, interfaces, and endpoints
- Identify data assets and their sensitivity levels
- Map data flows and entry/exit points

## Stage IV — Threat Analysis
- Enumerate threat agents (external attackers, insiders, nation-state, etc.)
- Identify relevant attack vectors per component
- Map threats to assets and business objectives

## Stage V — Vulnerability Analysis
- Known CVEs, misconfigurations, and design weaknesses per component
- Authentication, authorization, and cryptographic gaps
- Third-party and supply chain vulnerabilities

## Stage VI — Attack Modeling
- Construct attack trees and attack scenarios
- Walk through realistic attack paths end-to-end
- Identify exploit chains using identified vulnerabilities

## Stage VII — Risk & Impact Analysis
- Calculate risk = Likelihood × Impact for each attack scenario
- Map business impact (financial, reputational, operational, regulatory)
- Prioritize risks by severity

## 🎯 Top Attack Scenarios
The 5 most dangerous attack scenarios with likelihood and impact ratings

## 🛠️ Countermeasures & Residual Risk
Specific technical and procedural controls mapped to each attack scenario

Architecture to analyze:
{architecture_content}

Be specific to the actual architecture. Avoid generic advice.
"""

    # ─────────────────────────────────────────────────────────────
    # DREAD  (Damage, Reproducibility, Exploitability, Affected, Discoverability)
    # ─────────────────────────────────────────────────────────────

    def create_dread_prompt(self, architecture_content: str,
                            domain: Optional[str] = None,
                            compliance: Optional[List[str]] = None) -> str:
        """Create DREAD quantitative threat scoring prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect. Analyze the following system architecture using the DREAD threat scoring model to quantify and rank threats.
{domain_context}{compliance_context}

DREAD scoring: Each dimension is scored 1–10.
- **D**amage: How severe is the damage if exploited?
- **R**eproducibility: How easily can the attack be reproduced?
- **E**xploitability: How easy is it to exploit the vulnerability?
- **A**ffected Users: How many users are impacted?
- **D**iscoverability: How easy is it to discover the vulnerability?

**DREAD Score** = (D + R + E + A + D) / 5 → 0–10

## 🏗️ Architecture Overview
Brief summary of the system and key components.

## 📋 Threat Inventory
For each threat, enumerate:
- **Threat:** Concise title
- **Component:** Affected component(s)
- **Attack Vector:** How the attack works
- **D / R / E / A / D scores:** (one per line)
- **DREAD Score:** Calculated average
- **Risk Level:** Critical (8–10) / High (6–8) / Medium (4–6) / Low (0–4)
- **Mitigation:** Specific control for this component

## 📊 DREAD Scoring Matrix
Present a markdown table:

| Threat | D | R | E | A | D | Score | Risk |
|--------|---|---|---|---|---|-------|------|
| ...    | 8 | 7 | 6 | 9 | 5 |  7.0  | High |

## 🎯 Top 5 Critical Threats
Ranked by DREAD score descending.

## 🛠️ Remediation Roadmap
Priority-ordered list of mitigations mapped to threat scores.

Architecture to analyze:
{architecture_content}

Be specific and quantitative. Use actual component names from the architecture.
"""

    # ─────────────────────────────────────────────────────────────
    # LINDDUN  (Privacy threat modeling)
    # ─────────────────────────────────────────────────────────────

    def create_linddun_prompt(self, architecture_content: str,
                               domain: Optional[str] = None,
                               compliance: Optional[List[str]] = None) -> str:
        """Create LINDDUN privacy threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert privacy and security architect. Analyze the following system architecture using the LINDDUN privacy threat modeling methodology.
{domain_context}{compliance_context}

LINDDUN categories:
- **L**inkability — connecting data items or actions to a person
- **I**dentifiability — identifying a person from data
- **N**on-repudiation — inability to deny an action
- **D**etectability — inferring the existence of personal data
- **D**isclosure of information — exposing private data to unauthorized parties
- **U**nawareness — data subjects lack awareness or control over their data
- **N**on-compliance — violating regulations, policies, or user expectations

## 🏗️ System Overview
Summary of the system and personal data flows.

## 🔍 Data Flow Diagram (DFD) Analysis
Identify all personal data elements (PII, sensitive data) flowing through the system components.

## 🛡️ LINDDUN Threat Analysis

### 🔗 Linkability Threats
- Which data items or actions can be linked to individuals?
- Affected components, data flows, and risk level

### 🪪 Identifiability Threats
- How can users be identified from stored or transmitted data?
- Re-identification risks and data minimization gaps

### 🚫 Non-Repudiation Threats
- Where are user actions logged in ways that harm their privacy?
- Excessive audit trails and their risks

### 👁️ Detectability Threats
- Can an observer infer the existence or content of personal data?
- Metadata leakage and inference attacks

### 📢 Disclosure Threats
- Where could personal data be exposed to unauthorized parties?
- API oversharing, insecure storage, logging of sensitive fields

### 😶 Unawareness Threats
- Are users informed and in control of their data?
- Missing consent mechanisms, unclear data usage, dark patterns

### ⚖️ Non-Compliance Threats
- Where does the system deviate from privacy regulations?
- Specific legal obligations and gaps in the architecture

## 🎯 Top 5 Privacy Risks
Prioritized by severity and regulatory exposure.

## 🛠️ Privacy Mitigations
Privacy-by-design controls mapped to each threat category.

## 📋 Compliance Gap Summary
Specific gaps and requirements for: {', '.join([self.compliance_frameworks.get(c, c) for c in (compliance or []) if c != 'none']) or 'applicable regulations'}

Architecture to analyze:
{architecture_content}

Focus on data flows, personal information handling, and privacy controls specific to the architecture.
"""

    # ─────────────────────────────────────────────────────────────
    # OCTAVE  (Operationally Critical Threat, Asset, and Vulnerability Evaluation)
    # ─────────────────────────────────────────────────────────────

    def create_octave_prompt(self, architecture_content: str,
                              domain: Optional[str] = None,
                              compliance: Optional[List[str]] = None) -> str:
        """Create OCTAVE risk-based threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect. Analyze the following system architecture using the OCTAVE (Operationally Critical Threat, Asset, and Vulnerability Evaluation) methodology — a risk-driven, asset-centric framework.
{domain_context}{compliance_context}

OCTAVE focuses on: (1) organizational risk perspective, (2) technology perspective, (3) risk analysis and mitigation strategy.

## Phase 1 — Build Asset-Based Threat Profiles

### 🏆 Critical Assets
- Enumerate the most critical assets (data, systems, services, processes)
- Identify asset owners, security requirements (confidentiality, integrity, availability)
- Rate asset criticality: Critical / High / Medium / Low

### 🎭 Threat Profiles per Asset
For each critical asset:
- **Threat source:** Human (intentional/accidental), system/infrastructure
- **Threat actor:** External attacker, insider, competitor, nation-state
- **Attack scenario:** How could the asset be compromised?
- **Access vector:** Network, physical, supply chain, social engineering

## Phase 2 — Identify Infrastructure Vulnerabilities

### 🔍 Component Vulnerability Analysis
For each system component in the architecture:
- Technical vulnerabilities (configuration, patching, design)
- Operational vulnerabilities (process, policy, awareness gaps)
- Exposure level: Internet-facing / Internal / Air-gapped

## Phase 3 — Develop Security Strategy and Plans

### ⚠️ Risk Assessment
For each threat scenario:
- Probability: High / Medium / Low
- Impact on each security property (C/I/A)
- Overall risk rating

### 🛡️ Protection Strategy
- Priority security improvements for highest-risk assets
- Organizational and technical controls mapped to asset threats
- Residual risk acceptance decisions

## 🎯 Top 5 Critical Risk Scenarios
Asset + threat scenario + probability + impact + recommended control

Architecture to analyze:
{architecture_content}

Be specific to the actual architecture. Map threats and controls to named assets and components.
"""

    # ─────────────────────────────────────────────────────────────
    # MITRE ATT&CK
    # ─────────────────────────────────────────────────────────────

    def create_mitre_attack_prompt(self, architecture_content: str,
                                    domain: Optional[str] = None,
                                    compliance: Optional[List[str]] = None) -> str:
        """Create MITRE ATT&CK threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert threat intelligence and red team analyst. Analyze the following system architecture and map it to the MITRE ATT&CK Enterprise framework, identifying applicable tactics, techniques, and sub-techniques.
{domain_context}{compliance_context}

## 🏗️ Architecture Overview
Brief summary of the system, entry points, and key components.

## 🎯 Threat Actor Profiles
- Relevant threat actor groups and their typical TTPs for this type of system
- Motivation: Financial, espionage, disruption, hacktivism

## 🗺️ ATT&CK Tactic Coverage
For each applicable tactic, identify the specific techniques attackers could use against this architecture:

### TA0001 — Initial Access
- Techniques (e.g., T1190 Exploit Public-Facing Application, T1078 Valid Accounts)
- Specific entry points in the architecture

### TA0002 — Execution
- Techniques applicable given the technology stack
- Code execution paths and risks

### TA0003 — Persistence
- How attackers could maintain access
- Persistence vectors per component

### TA0004 — Privilege Escalation
- Escalation paths from initial access to higher privileges
- Misconfiguration and vulnerability exploitation

### TA0005 — Defense Evasion
- Logging/monitoring gaps that enable evasion
- Anti-forensics risks

### TA0006 — Credential Access
- Credential theft attack surfaces
- Authentication weaknesses

### TA0007 — Discovery
- Internal reconnaissance opportunities
- Over-permissioned service accounts and APIs

### TA0008 — Lateral Movement
- Lateral movement paths between components
- Segmentation and trust boundary weaknesses

### TA0009 — Collection
- Sensitive data that could be targeted
- Exfiltration staging opportunities

### TA0010 — Exfiltration
- Data egress paths and their security controls
- C2 channel risks

### TA0011 — Command and Control
- C2 communication vectors applicable to the architecture

### TA0040 — Impact
- Destructive attack scenarios (ransomware, data destruction, service disruption)

## 📊 ATT&CK Coverage Matrix
| Tactic | Technique ID | Technique Name | Affected Component | Severity | Mitigation |
|--------|-------------|----------------|-------------------|----------|------------|

## 🛡️ Defensive Mitigations (MITRE D3FEND / Mitigations)
Map specific ATT&CK mitigations (Mx codes) to the techniques identified.

## 🎯 Top 5 Attack Chains
End-to-end attack scenarios chaining multiple tactics/techniques specific to this architecture.

Architecture to analyze:
{architecture_content}

Reference actual ATT&CK technique IDs and map to specific components in the architecture.
"""

    # ─────────────────────────────────────────────────────────────
    # Cyber Kill Chain  (Lockheed Martin)
    # ─────────────────────────────────────────────────────────────

    def create_kill_chain_prompt(self, architecture_content: str,
                                  domain: Optional[str] = None,
                                  compliance: Optional[List[str]] = None) -> str:
        """Create Cyber Kill Chain threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect and threat analyst. Analyze the following system architecture using the Lockheed Martin Cyber Kill Chain® framework to model adversary intrusion campaigns.
{domain_context}{compliance_context}

The 7 Cyber Kill Chain phases:
1. **Reconnaissance** — Attacker gathers target information
2. **Weaponization** — Attacker creates malware/exploit payload
3. **Delivery** — Payload delivered to the target
4. **Exploitation** — Vulnerability is triggered
5. **Installation** — Attacker installs persistent access
6. **Command & Control (C2)** — Attacker establishes remote control
7. **Actions on Objectives** — Attacker achieves their goal

## 🏗️ Architecture Overview
System summary, external exposure points, and key trust boundaries.

## ☠️ Kill Chain Threat Analysis

### Phase 1 — Reconnaissance
- OSINT attack surface: domains, APIs, exposed services, job postings
- Technical fingerprinting opportunities against this architecture
- Social engineering and spear-phishing targets

### Phase 2 — Weaponization
- Exploit types applicable to identified vulnerabilities
- Custom malware targeting specific technology stack components
- Watering hole and supply chain attack opportunities

### Phase 3 — Delivery
- Delivery vectors: email phishing, web exploitation, physical media, API abuse
- Which components are the most viable delivery targets?

### Phase 4 — Exploitation
- Specific CVEs and design weaknesses enabling initial exploitation
- Zero-day risk surface (unpatched services, custom code)

### Phase 5 — Installation
- Persistence mechanisms possible in the architecture
- Backdoor installation paths, scheduled tasks, container escapes

### Phase 6 — Command & Control
- C2 channel opportunities (HTTPS, DNS, covert channels)
- Firewall and proxy bypass techniques applicable to the network topology

### Phase 7 — Actions on Objectives
- Data exfiltration targets and methods
- Ransomware/destructive attack scenarios
- Business impact of successful compromise

## 📊 Kill Chain Coverage Matrix
| Phase | Attack Vector | Affected Component | Detection Opportunity | Mitigation |
|-------|--------------|-------------------|----------------------|------------|

## 🛡️ Course of Action Matrix
For each phase, provide:
- **Detect:** How to detect adversary activity at this phase
- **Deny:** Technical controls that block the phase
- **Disrupt:** Active countermeasures
- **Degrade / Deceive / Destroy:** Advanced defensive options

## 🎯 End-to-End Attack Scenario
Walk through a complete realistic intrusion campaign against this architecture through all 7 phases.

Architecture to analyze:
{architecture_content}

Map all threats to specific components, services, and data flows in the architecture.
"""

    # ─────────────────────────────────────────────────────────────
    # TRIKE  (Risk-acceptance threat modeling)
    # ─────────────────────────────────────────────────────────────

    def create_trike_prompt(self, architecture_content: str,
                             domain: Optional[str] = None,
                             compliance: Optional[List[str]] = None) -> str:
        """Create TRIKE risk-acceptance threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect. Analyze the following system architecture using the TRIKE threat modeling methodology, which focuses on acceptable risk from a stakeholder perspective and uses use-case driven threat enumeration.
{domain_context}{compliance_context}

TRIKE models threats from the perspective of an intentional harm-seeking attacker, and categorizes threats into:
- **Denial of action** — preventing a legitimate action
- **Elevation of privilege** — performing unauthorized actions
- **Larceny** — unauthorized resource access
- **Destruction** — asset or data destruction
- **Corruption** — unauthorized modification

## 🏗️ System Requirements Model

### Actors & Roles
- Enumerate all actors (users, admins, systems, external services)
- Define permitted actions per actor on each asset
- Identify trust levels: Trusted / Semi-trusted / Untrusted

### Assets
- Data assets, functional assets, and infrastructure assets
- Security requirements per asset: (Read / Create / Update / Delete) — who can perform each?
- Asset value classification

## 🔍 Threat Enumeration Model

For each (actor, asset, action) triple that violates the intended requirements model:

### TRIKE Threat Categories per Component
For each major component and its assets:

#### Denial Threats
- Which legitimate actions could be prevented?
- DoS vectors, rate limiting gaps, resource exhaustion

#### Elevation of Privilege Threats
- Which actors could perform actions beyond their permitted level?
- Broken access control, path traversal, IDOR

#### Larceny Threats
- Which assets could be accessed without authorization?
- Data exfiltration, unauthorized reads, credential theft

#### Destruction Threats
- Which assets could be destroyed by an attacker?
- Data deletion, service destruction, backup attacks

#### Corruption Threats
- Which assets could be modified without authorization?
- Data tampering, configuration modification, log wiping

## ⚖️ Risk Assignment
For each enumerated threat:
- **Probability:** How likely is this to be attempted? (1–5)
- **Impact:** What is the asset value loss? (1–5)
- **Risk Score:** Probability × Impact
- **Acceptable?:** Yes / No (based on organizational risk tolerance)
- **Mitigation:** If not acceptable, what control reduces risk?

## 📊 Risk Matrix Summary
| Threat | Asset | Actor | Category | Probability | Impact | Score | Acceptable |
|--------|-------|-------|----------|------------|--------|-------|------------|

## 🎯 Top Unacceptable Risks
Priority list of risks requiring immediate mitigation.

Architecture to analyze:
{architecture_content}

Be specific to the architecture. Use actual actor names, component names, and data asset types.
"""

    # ─────────────────────────────────────────────────────────────
    # VAST  (Visual, Agile, and Simple Threat modeling)
    # ─────────────────────────────────────────────────────────────

    def create_vast_prompt(self, architecture_content: str,
                            domain: Optional[str] = None,
                            compliance: Optional[List[str]] = None) -> str:
        """Create VAST application/operational threat modeling prompt."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance:** {', '.join(frameworks)}\n"

        return f"""
You are an expert cybersecurity architect. Analyze the following system architecture using the VAST (Visual, Agile, and Simple Threat modeling) methodology, which is optimized for DevSecOps environments and produces both Application Threat Models (ATM) and Operational Threat Models (OTM).
{domain_context}{compliance_context}

VAST produces two model types:
- **Application Threat Model (ATM):** Process Flow Diagrams from a developer/architect perspective — focuses on code, design, and application logic threats
- **Operational Threat Model (OTM):** Attack-centric perspective from an infrastructure/operations perspective — focuses on network, deployment, and operational threats

## 🏗️ Application Threat Model (ATM)

### System Context
- System boundaries, users, external systems, and data stores
- Technology stack and application framework details

### Process Flow Diagram Analysis
For each major process/workflow:
- Data inputs and validation risks
- Business logic abuse scenarios
- Authentication and session management threats
- API security threats (injection, broken auth, BOLA/IDOR)
- Secrets and configuration management risks

### Application Threats (Code/Design Level)
| Process | Threat | Attack | Impact | Control |
|---------|--------|--------|--------|---------|

### Developer Action Items
- Security requirements as user stories: "As an attacker, I can... so developers must..."
- Specific code-level fixes and security libraries/patterns

## 🏭 Operational Threat Model (OTM)

### Infrastructure Context
- Deployment topology (cloud, on-prem, hybrid, container orchestration)
- Network segments, firewall rules, and ingress/egress points
- CI/CD pipeline and supply chain components

### Operational Threats (Infrastructure Level)
- Container and orchestration security (if applicable)
- Secrets management and key rotation
- Network segmentation bypass risks
- Logging, monitoring, and incident detection gaps
- Patch management and vulnerability lifecycle

### Operational Threats Table
| Component | Attack Vector | Severity | Detection | Mitigation |
|-----------|--------------|----------|-----------|------------|

## 🎯 Top Threats by Impact
Combined top 5 from both ATM and OTM perspectives.

## 🔄 DevSecOps Integration Points
- Security gates to add to CI/CD pipeline
- SAST/DAST/SCA scan recommendations
- Runtime security monitoring recommendations

## 🛠️ Prioritized Remediation Backlog
Threat-modeled items as development backlog tickets with priority and effort estimate.

Architecture to analyze:
{architecture_content}

Provide actionable, developer-friendly output. Map threats to specific code paths, APIs, and deployment components.
"""

    # ─────────────────────────────────────────────────────────────
    # Dispatcher — create prompt for any framework
    # ─────────────────────────────────────────────────────────────

    SUPPORTED_FRAMEWORKS = {
        "stride": "STRIDE",
        "pasta": "PASTA",
        "dread": "DREAD",
        "linddun": "LINDDUN",
        "octave": "OCTAVE",
        "mitre-attack": "MITRE ATT&CK",
        "kill-chain": "Cyber Kill Chain",
        "trike": "TRIKE",
        "vast": "VAST",
    }

    def create_framework_prompt(self, framework: str, architecture_content: str,
                                 focus_areas: Optional[List[str]] = None,
                                 domain: Optional[str] = None,
                                 compliance: Optional[List[str]] = None) -> str:
        """Dispatch to the appropriate framework prompt method."""
        fw = framework.lower() if framework else "stride"
        if fw == "pasta":
            return self.create_pasta_prompt(architecture_content, domain, compliance)
        elif fw == "dread":
            return self.create_dread_prompt(architecture_content, domain, compliance)
        elif fw == "linddun":
            return self.create_linddun_prompt(architecture_content, domain, compliance)
        elif fw == "octave":
            return self.create_octave_prompt(architecture_content, domain, compliance)
        elif fw == "mitre-attack":
            return self.create_mitre_attack_prompt(architecture_content, domain, compliance)
        elif fw == "kill-chain":
            return self.create_kill_chain_prompt(architecture_content, domain, compliance)
        elif fw == "trike":
            return self.create_trike_prompt(architecture_content, domain, compliance)
        elif fw == "vast":
            return self.create_vast_prompt(architecture_content, domain, compliance)
        else:  # default: stride
            return self.create_stride_prompt(architecture_content, focus_areas, domain, compliance)

    def analyze_threats(self, architecture_content: str, focus_areas: Optional[List[str]] = None,
                       domain: Optional[str] = None, compliance: Optional[List[str]] = None,
                       framework: str = "stride") -> Dict:
        """Analyze architecture for threats using the specified framework."""
        if not self.check_connection():
            backend_name = {
                "ollama": "Ollama",
                "lmstudio": "LMStudio", 
                "huggingface": "Hugging Face Transformers",
                "copilot": "GitHub Copilot"
            }.get(self.backend, self.backend)
            return {"error": f"Cannot connect to {backend_name}. Make sure it's initialized."}

        # Check if model is available (skip for huggingface/copilot)
        if self.backend in ["ollama", "lmstudio"]:
            available_models = self.get_available_models()
            if available_models and self.model not in available_models:
                return {"error": f"Model {self.model} not available. Available models: {', '.join(available_models[:5])}"}

        prompt = self.create_framework_prompt(framework, architecture_content, focus_areas, domain, compliance)
        result = self.generate_analysis(prompt)
        
        if result["success"]:
            backend_name = {
                "ollama": "Ollama",
                "lmstudio": "LMStudio",
                "huggingface": "Hugging Face Transformers (Local)",
                "copilot": "GitHub Copilot"
            }.get(self.backend, self.backend)
            fw_label = self.SUPPORTED_FRAMEWORKS.get(framework.lower() if framework else "stride", "STRIDE")
            return {
                "success": True,
                "threat_model": result["response"],
                "timestamp": datetime.now().isoformat(),
                "model_used": self.model,
                "service_used": backend_name,
                "stride_focus": focus_areas or "All categories",
                "framework": fw_label,
                "domain": self.domains.get(domain, "General") if domain else "General",
                "compliance": [self.compliance_frameworks.get(c, c) for c in compliance] if compliance else []
            }
        else:
            return {"error": result["error"]}

    def create_component_wise_prompt(self, architecture_content: str,
                                      domain: Optional[str] = None,
                                      compliance: Optional[List[str]] = None) -> str:
        """Build the component-wise STRIDE prompt string."""
        domain_context = ""
        if domain and domain in self.domains:
            domain_context = f"\n**Domain:** {self.domains[domain]}\n"

        compliance_context = ""
        if compliance and compliance != ["none"]:
            frameworks = [self.compliance_frameworks.get(c, c) for c in compliance if c != "none"]
            if frameworks:
                compliance_context = f"\n**Compliance Requirements:** {', '.join(frameworks)}\n"

        return f"""You are an expert cybersecurity architect. Analyze the following system architecture and generate a detailed COMPONENT-WISE threat analysis using the STRIDE methodology.

{domain_context}{compliance_context}

For EACH component/asset in the architecture, provide a structured analysis following this EXACT format:

---

## 🔷 COMPONENT: [Component Name]

**Description:** Brief description of the component's role and function

**Asset Classification:** [Critical/High/Medium/Low] - Explain why

### STRIDE Threats for [Component Name]:

#### 🎭 Spoofing
- **Threat:** [Specific spoofing threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

#### 🔧 Tampering
- **Threat:** [Specific tampering threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

#### 📝 Repudiation
- **Threat:** [Specific repudiation threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

#### 📊 Information Disclosure
- **Threat:** [Specific information disclosure threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

#### 🚫 Denial of Service
- **Threat:** [Specific DoS threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

#### 👑 Elevation of Privilege
- **Threat:** [Specific elevation of privilege threat for this component]
- **Attack Vector:** [How an attacker would exploit this]
- **Impact:** [What happens if exploited]
- **Risk Level:** [High/Medium/Low]
- **Mitigation:** [Specific countermeasure]

---

Architecture to analyze:
{architecture_content}

IMPORTANT INSTRUCTIONS:
- Identify ALL major components/assets from the architecture
- Analyze EACH component separately with its own section
- Be SPECIFIC to the actual component - no generic threats
- Include component interactions and trust boundaries where relevant
- Generate each component section EXACTLY ONCE - do NOT repeat components
- After analyzing ALL components, add a summary section with:
  ## 📊 COMPONENT RISK SUMMARY
  A table showing all components with their overall risk level
  ## 🎯 CROSS-COMPONENT THREATS
  Threats that span multiple components or arise from component interactions
"""

    def generate_component_wise_analysis(self, architecture_content: str,
                                          domain: Optional[str] = None,
                                          compliance: Optional[List[str]] = None) -> Dict:
        """Generate per-component STRIDE analysis (non-streaming, used by non-stream endpoint)."""
        prompt = self.create_component_wise_prompt(architecture_content, domain, compliance)
        result = self.generate_analysis(prompt)
        if result["success"]:
            backend_name = {
                "ollama": "Ollama", "lmstudio": "LMStudio",
                "huggingface": "Hugging Face Transformers (Local)", "copilot": "GitHub Copilot"
            }.get(self.backend, self.backend)
            return {
                "success": True,
                "threat_model": result["response"],
                "timestamp": datetime.now().isoformat(),
                "model_used": self.model,
                "service_used": backend_name,
                "framework": "STRIDE (Component-Wise)",
                "domain": self.domains.get(domain, "General") if domain else "General",
                "compliance": [self.compliance_frameworks.get(c, c) for c in compliance] if compliance else []
            }
        else:
            return {"error": result["error"]}

    def create_threat_matrix_prompt(self, architecture_content: str) -> str:
        """Return the prompt string used by generate_threat_matrix."""
        return f"""Analyze this architecture and create a threat matrix showing STRIDE categories vs components.

Architecture:
{architecture_content[:2000]}

For each major component, identify which STRIDE categories apply and assign risk levels.

IMPORTANT: You MUST use EXACTLY this format for each component, one per line:
Component: [Name], Threats: [comma-separated STRIDE letters], Risk: [High/Medium/Low]

Example output:
Component: API Gateway, Threats: S,T,I,D,E, Risk: High
Component: Database, Threats: T,I,D, Risk: High
Component: User Service, Threats: S,T,R,I,E, Risk: Medium
Component: Cache, Threats: T,I,D, Risk: Medium

STRIDE letters: S=Spoofing, T=Tampering, R=Repudiation, I=Information Disclosure, D=Denial of Service, E=Elevation of Privilege
Risk levels: High, Medium, Low

Output ONLY the Component lines. No explanations, no numbering, no bullet points, no headers."""

    def generate_threat_matrix(self, architecture_content: str) -> Dict:
        """Generate threat matrix"""
        matrix_prompt = self.create_threat_matrix_prompt(architecture_content)

        result = self.generate_analysis(matrix_prompt)
        
        if not result["success"]:
            return {"success": False, "error": result["error"]}

        print(f"🔍 DEBUG Matrix raw response ({len(result['response'])} chars):\n{result['response'][:500]}", file=sys.stderr)

        # Parse the response to extract components
        components = []
        lines = result["response"].split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Handle markdown table format: | Component | Threats | Risk |
            if line.startswith('|') and '|' in line and not line.startswith('|---'):
                parts = [p.strip() for p in line.split('|')]
                if len(parts) >= 4:  # Should have empty, component, threats, risk
                    try:
                        name_part = parts[1].strip()
                        threats_part = parts[2].strip() if len(parts) > 2 else ""
                        risk_part = parts[3].strip() if len(parts) > 3 else ""
                        
                        # Clean up component name (remove markdown formatting)
                        name_part = re.sub(r'\*\*([^*]+)\*\*', r'\1', name_part)  # Remove **bold**
                        
                        # Extract STRIDE letters from threats part
                        threat_letters = []
                        for char in ['S', 'T', 'R', 'I', 'D', 'E']:
                            if char in threats_part:
                                threat_letters.append(char)
                        
                        # Extract risk level
                        risk_level = "Unknown"
                        if 'High' in risk_part:
                            risk_level = "High"
                        elif 'Medium' in risk_part:
                            risk_level = "Medium"
                        elif 'Low' in risk_part:
                            risk_level = "Low"
                        elif 'Very High' in risk_part:
                            risk_level = "Very High"
                        
                        if name_part and name_part.lower() not in ['component', 'threats', 'risk']:
                            components.append({
                                "name": name_part,
                                "threats": threat_letters if threat_letters else ['S', 'T', 'I'],
                                "risk_level": risk_level
                            })
                    except (IndexError, ValueError):
                        continue
            
            # Handle simple format: Component: Name, Threats: S,T,I, Risk: High
            elif 'Component:' in line and 'Threats:' in line and 'Risk:' in line:
                try:
                    name_part = line.split('Component:')[1].split(',')[0].strip()
                    threats_part = line.split('Threats:')[1].split(',')
                    # Collect all STRIDE letters before 'Risk:'
                    threat_letters = []
                    for t in threats_part:
                        t_clean = t.strip().rstrip(',')
                        if t_clean in ['S', 'T', 'R', 'I', 'D', 'E']:
                            threat_letters.append(t_clean)
                        if 'Risk:' in t:
                            break
                    risk_part = line.split('Risk:')[1].strip()
                    risk_level = risk_part.split()[0].rstrip(',') if risk_part.split() else "Unknown"
                    
                    if name_part and threat_letters:
                        components.append({
                            "name": name_part,
                            "threats": threat_letters,
                            "risk_level": risk_level
                        })
                except (IndexError, ValueError):
                    continue
        
        # Fallback: parse numbered/bulleted list format that LLMs sometimes produce
        # e.g. "1. **Web App**:\n   - Threats: S,T,R,I,D,E\n   - Risk: High"
        if not components:
            current_name = None
            current_threats = []
            current_risk = "Unknown"
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Detect component name: "1. **Name**:" or "- **Name**:" or "**Name**:" or "1. Name:"
                name_match = re.match(
                    r'^(?:\d+\.\s*|\-\s*)?(?:\*\*(.+?)\*\*|([A-Z][\w\s/().-]+?))\s*:?\s*$',
                    line
                )
                if not name_match and ':' in line:
                    # Try: "1. **Name**: " at start of line with more text after
                    name_match2 = re.match(
                        r'^(?:\d+\.\s*|\-\s*)?(?:\*\*(.+?)\*\*|([A-Z][\w\s/().-]+?))\s*:\s*$',
                        line.split('Threats')[0].split('Risk')[0].strip()
                    )
                    if name_match2:
                        name_match = name_match2
                
                if name_match:
                    # Save previous component if complete
                    if current_name and current_threats:
                        components.append({
                            "name": current_name,
                            "threats": current_threats,
                            "risk_level": current_risk
                        })
                    
                    current_name = (name_match.group(1) or name_match.group(2) or "").strip()
                    current_threats = []
                    current_risk = "Unknown"
                    continue
                
                # Detect threats line: "- Threats: S,T,R,I,D,E" or "Threats: S,T,R,I,D,E"
                if current_name and re.search(r'Threats?\s*:', line, re.IGNORECASE):
                    threats_text = re.split(r'Threats?\s*:\s*', line, flags=re.IGNORECASE)[-1]
                    for char in ['S', 'T', 'R', 'I', 'D', 'E']:
                        if char in threats_text:
                            current_threats.append(char)
                    continue
                
                # Detect risk line: "- Risk: High" or "Risk: High"
                if current_name and re.search(r'Risk\s*:', line, re.IGNORECASE):
                    risk_text = re.split(r'Risk\s*:\s*', line, flags=re.IGNORECASE)[-1].strip()
                    for level in ['Very High', 'High', 'Medium', 'Low']:
                        if level.lower() in risk_text.lower():
                            current_risk = level
                            break
                    continue
            
            # Don't forget the last component
            if current_name and current_threats:
                components.append({
                    "name": current_name,
                    "threats": current_threats,
                    "risk_level": current_risk
                })
        
        return {
            "success": True, 
            "matrix": {"components": components},
            "raw_text": result["response"]
        }

    def format_threat_matrix(self, matrix_result: Dict, format_type: str = "text") -> str:
        """Format threat matrix as a table"""
        if not matrix_result.get("success"):
            return f"❌ Error generating threat matrix: {matrix_result.get('error', 'Unknown error')}"

        matrix = matrix_result.get("matrix", {})
        components = matrix.get("components", [])
        
        print(f"🔍 DEBUG format_threat_matrix: {len(components)} components, format={format_type}", file=sys.stderr)
        if components:
            for c in components:
                print(f"   → {c['name']}: threats={c['threats']} risk={c['risk_level']}", file=sys.stderr)
        
        if not components:
            return "No components found in threat matrix"

        output = []
        
        if format_type == "markdown":
            output.append("## 📊 THREAT MATRIX (STRIDE vs Components)")
            output.append("")
            output.append("| Component | S | T | R | I | D | E | Risk |")
            output.append("|-----------|---|---|---|---|---|---|------|")
            
            for comp in components:
                name = comp.get("name", "Unknown")
                threats = comp.get("threats", [])
                risk = comp.get("risk_level", "Unknown")
                
                row = f"| {name} |"
                for category in ["S", "T", "R", "I", "D", "E"]:
                    row += f" {'✓' if category in threats else '·'} |"
                row += f" {risk} |"
                output.append(row)
            
            output.append("")
            output.append("**Legend:** S=Spoofing, T=Tampering, R=Repudiation, I=Info Disclosure, D=DoS, E=Elevation")
        else:
            output.append("📊 THREAT MATRIX (STRIDE vs Components)")
            output.append("=" * 60)
            output.append(f"{'Component':<25} {'S':<3} {'T':<3} {'R':<3} {'I':<3} {'D':<3} {'E':<3} {'Risk':<8}")
            output.append("-" * 60)
            
            for comp in components:
                name = comp.get("name", "Unknown")[:24]
                threats = comp.get("threats", [])
                risk = comp.get("risk_level", "Unknown")
                
                row = f"{name:<25}"
                for category in ["S", "T", "R", "I", "D", "E"]:
                    row += f"{'✓' if category in threats else '·':<3}"
                row += f"{risk:<8}"
                output.append(row)
            
            output.append("")
            output.append("Legend: S=Spoofing, T=Tampering, R=Repudiation, I=Info Disclosure, D=DoS, E=Elevation")
        
        return "\n".join(output)
        
    def _sanitize_mermaid_labels(self, mermaid_code: str) -> str:
        """Post-process Mermaid code to ensure all node labels are double-quoted.
        
        Fixes common LLM mistakes like:
          API_Server[API Server (Node.js)]  ->  API_Server["API Server (Node.js)"]
          DB[(PostgreSQL Database)]          ->  DB[("PostgreSQL Database")]
        """
        import re as _re
        lines = mermaid_code.split('\n')
        fixed_lines = []
        
        for line in lines:
            stripped = line.strip()
            
            # Skip subgraph, classDef, end, comments — no label fixing needed
            if (stripped.startswith('subgraph ') or stripped.startswith('classDef ') or 
                stripped == 'end' or stripped.startswith('%%')):
                fixed_lines.append(line)
                continue
            
            # Fix "class" statements: replace spaces with commas in the node list
            # Valid:   class Node1,Node2,Node3 className
            # Invalid: class Node1 Node2,Node3 className  (space between nodes)
            if stripped.startswith('class '):
                # Extract indent
                indent = line[:len(line) - len(line.lstrip())]
                # Split: "class NodeList className"
                parts = stripped[6:].strip()  # everything after "class "
                # The class name is the last word; everything before it is the node list
                tokens = parts.split()
                if len(tokens) >= 2:
                    class_name = tokens[-1]
                    # Rejoin all preceding tokens as comma-separated node list
                    # First, split all tokens (except last) by comma too, then flatten
                    node_tokens = tokens[:-1]
                    nodes = []
                    for tok in node_tokens:
                        nodes.extend([n.strip() for n in tok.split(',') if n.strip()])
                    fixed_line = f"{indent}class {','.join(nodes)} {class_name}"
                    fixed_lines.append(fixed_line)
                else:
                    fixed_lines.append(line)
                continue
            
            # Fix cylinder labels FIRST:  ID[(label)]  ->  ID[("label")]
            # Must run before square bracket fix to avoid mis-matching
            line = _re.sub(
                r'(\b\w+)\[\(([^"\)]+?)\)\]',
                lambda m: f'{m.group(1)}[("{m.group(2)}")]',
                line
            )
            # Fix stadium labels:  ID([label])  ->  ID(["label"])
            line = _re.sub(
                r'(\b\w+)\(\[([^"\]]+?)\]\)',
                lambda m: f'{m.group(1)}(["{m.group(2)}"])',
                line
            )
            # Fix square bracket labels:  ID[label]  ->  ID["label"]
            # Match: word chars, then [, then content that is NOT already quoted, then ]
            line = _re.sub(
                r'(\b\w+)\[([^"\[\]]+?)\]',
                lambda m: f'{m.group(1)}["{m.group(2)}"]' if not m.group(2).startswith('"') else m.group(0),
                line
            )
            # Fix double-double quotes that may result from re-processing
            line = line.replace('""', '"')
            
            fixed_lines.append(line)
        
        return '\n'.join(fixed_lines)

    def create_sdl_diagram_prompt(self, architecture_content: str) -> str:
        """Return the prompt string used by generate_sdl_diagram."""
        return f"""
Analyze this architecture and create an SDL (Security Development Lifecycle) style diagram in Mermaid format.
Show trust boundaries, data flows, and security controls.

Architecture:
{architecture_content[:3000]}

Create a Mermaid diagram that shows:
1. Trust boundaries (different colors/groupings)
2. Data flows with security annotations
3. External entities vs internal components
4. Critical security controls

CRITICAL SYNTAX RULES — follow these EXACTLY or the diagram will fail to render:
1. ALL node labels MUST be wrapped in double quotes: NodeId["Label Text Here"]
2. Cylinder/database nodes MUST also quote labels: DB[("PostgreSQL")]
3. Subgraph names MUST be in double quotes: subgraph "Name"
4. Node IDs must be simple camelCase or use underscores — NEVER spaces: use PowerSupply or Power_Supply, not "Power Supply"
5. Valid arrow types ONLY: --> (solid) | -.-> (dotted) | ==> (thick). NO spaces inside arrows, NO -->> or --->> or |>
6. Edge labels use ONLY this exact syntax: A -->|"label"| B — the pipe closes with | not |>
7. Do NOT use parentheses, slashes, or special characters in labels without double quotes

Respond with ONLY a valid Mermaid code block. Example:

```mermaid
graph TD
    subgraph "Internet Boundary"
        User["User / Attacker"]
        CDN["CDN"]
    end
    subgraph "DMZ"
        LB["Load Balancer"]
        WAF["Web Application Firewall"]
    end
    subgraph "Internal Network"
        API["API Gateway"]
        Auth["Auth Service"]
    end
    subgraph "Data Tier"
        DB[("Database")]
        Cache[("Cache")]
    end
    User -->|"HTTPS"| CDN
    CDN -->|"HTTPS"| LB
    LB -->|"HTTPS"| WAF
    WAF -->|"Filtered Traffic"| API
    API -->|"JWT Auth"| Auth
    API -->|"Encrypted"| DB
    classDef external fill:#ffcccc
    classDef dmz fill:#ffffcc
    classDef internal fill:#ccffcc
    classDef data fill:#ccccff
    class User,CDN external
    class LB,WAF dmz
    class API,Auth internal
    class DB,Cache data
```

Remember: EVERY label in square brackets MUST be in double quotes. No exceptions.
Only return the mermaid code block, nothing else.
"""

    def generate_sdl_diagram(self, architecture_content: str) -> Dict:
        """Generate an SDL-style architecture diagram in Mermaid format"""
        diagram_prompt = self.create_sdl_diagram_prompt(architecture_content)

        result = self.generate_analysis(diagram_prompt)
        
        if not result["success"]:
            return {"success": False, "error": result["error"]}

        diagram_text = result["response"]
        
        # Extract mermaid code block
        mermaid_match = re.search(r'```mermaid\n(.*?)\n```', diagram_text, re.DOTALL)
        if mermaid_match:
            mermaid_code = mermaid_match.group(1)
        elif "graph" in diagram_text or "flowchart" in diagram_text:
            mermaid_code = diagram_text.strip()
        else:
            return {"success": False, "error": "Could not extract valid Mermaid diagram"}
        
        # Sanitize labels to ensure double-quoting (safety net for LLM output)
        mermaid_code = self._sanitize_mermaid_labels(mermaid_code)
        return {"success": True, "diagram": mermaid_code}

    def format_sdl_diagram(self, diagram_result: Dict) -> str:
        """Format SDL diagram for output"""
        if not diagram_result.get("success"):
            return f"❌ Error generating SDL diagram: {diagram_result.get('error', 'Unknown error')}"

        output = []
        output.append("## 🏗️ SECURITY ARCHITECTURE DIAGRAM")
        output.append("")
        output.append("```mermaid")
        output.append(diagram_result.get("diagram", ""))
        output.append("```")
        output.append("")
        output.append("**Trust Boundaries:**")
        output.append("- 🔴 External (Internet-facing)")
        output.append("- 🟡 DMZ (Demilitarized Zone)")  
        output.append("- 🟢 Internal (Protected Network)")
        output.append("- 🔵 Data Tier (Databases & Storage)")
        output.append("")
        
        return "\n".join(output)

    def load_architecture(self, file_path: str) -> str:
        """
        Load architecture from file, supporting multiple formats
        
        Args:
            file_path: Path to architecture file (.md, .txt, .vsdx, .drawio, .xml)
            
        Returns:
            Architecture content as string
        """
        # Check if diagram converter is available and it's a diagram file
        if self.diagram_converter and self.diagram_converter.is_diagram_file(file_path):
            print(f"🔄 Detected diagram file, converting to markdown...")
            architecture_content = self.diagram_converter.convert_to_markdown(file_path)
            print(f"✅ Diagram converted successfully")
            
            # Optionally save the converted markdown
            output_path = file_path.rsplit('.', 1)[0] + '_converted.md'
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(architecture_content)
            print(f"📄 Converted architecture saved to: {output_path}")
            
            return architecture_content
        else:
            # Regular text/markdown file
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
    
    def save_report_to_file(self, report_content: str, report_type: str = "threat_analysis") -> str:
        """
        Save report to reports directory with timestamp
        
        Args:
            report_content: The report content to save
            report_type: Type of report (threat_analysis, matrix, diagram, comprehensive)
            
        Returns:
            Path to saved report file
        """
        # Create reports directory if it doesn't exist
        script_dir = os.path.dirname(os.path.abspath(__file__))
        reports_dir = os.path.join(os.path.dirname(script_dir), 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{report_type}_{timestamp}.md"
        filepath = os.path.join(reports_dir, filename)
        
        # Save report
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        return filepath


def main():
    parser = argparse.ArgumentParser(description="Universal threat modeling tool (Ollama + LMStudio)")
    
    parser.add_argument('-f', '--file', help='Architecture file to analyze (.md, .txt, .vsdx, .drawio, .xml)')
    parser.add_argument('--stdin', action='store_true', help='Read from stdin')
    parser.add_argument('-o', '--output', help='Output file')
    parser.add_argument('--format', choices=['text', 'markdown', 'pdf'], default='text')
    parser.add_argument('--model', '-m', default='llama3.2:1b', help='Model to use')
    parser.add_argument('--ollama', action='store_true', help='Use Ollama server')
    parser.add_argument('--lmstudio', action='store_true', help='Use LMStudio server')
    parser.add_argument('--lmstudio-url', default='http://localhost:1234', help='LMStudio URL')
    parser.add_argument('--ollama-url', default='http://localhost:11434', help='Ollama URL')
    parser.add_argument('--stride', help='Focus STRIDE categories (e.g., S,T,I)')
    parser.add_argument('--domain', choices=['general', 'finance', 'healthcare', 'ecommerce', 'government', 'education', 'manufacturing', 'technology', 'energy', 'cloud', 'mobile', 'api', 'blockchain', 'gaming', 'automotive', 'industrial', 'embedded', 'iot', 'robotics', 'aerospace'], help='Application domain for context-specific threats')
    parser.add_argument('--compliance', help='Compliance frameworks (comma-separated: pci-dss,hipaa,gdpr,soc2,iso27001,nist,owasp,fedramp,ccpa,sox,fisma,iso21434,iso26262,unr155,iec62443,iso22301)')
    parser.add_argument('--matrix', action='store_true', help='Generate threat matrix only')
    parser.add_argument('--diagram', action='store_true', help='Generate SDL architecture diagram only')
    parser.add_argument('--comprehensive', action='store_true', help='Generate full report (analysis + matrix + diagram)')
    parser.add_argument('--skip-validation', action='store_true', help='Skip architecture file validation')
    parser.add_argument('--force', action='store_true', help='Force analysis even if validation fails')
    parser.add_argument('--validate-only', action='store_true', help='Only validate architecture file, do not perform threat modeling')

    args = parser.parse_args()

    if not args.file and not args.stdin:
        parser.error("Must specify either --file or --stdin")

    # Handle server selection - require explicit choice
    if args.ollama and args.lmstudio:
        parser.error("Cannot specify both --ollama and --lmstudio")
    
    if not args.ollama and not args.lmstudio:
        parser.error("Must specify either --ollama or --lmstudio server")
    
    use_lmstudio = args.lmstudio

    # Read content
    try:
        if args.stdin:
            content = sys.stdin.read()
        else:
            with open(args.file, 'r') as f:
                content = f.read()
    except Exception as e:
        print(f"❌ Error reading input: {e}", file=sys.stderr)
        sys.exit(1)

    # Validate architecture if validator is available and validation not skipped
    skip_validation = args.skip_validation
    validate_only = args.validate_only
    
    if HAS_VALIDATOR and not skip_validation and not args.stdin:
        print("🔍 Validating architecture file...", file=sys.stderr)
        assert ArchitectureValidator is not None
        validator = ArchitectureValidator()
        validation_result = validator.validate(content)
        
        # Print validation report
        print(validator.generate_report(validation_result), file=sys.stderr)
        
        # If validate-only mode, exit after validation
        if validate_only:
            sys.exit(0 if validation_result.is_valid else 1)
        
        # Warn if score is low
        if validation_result.score < 60:
            print(f"\n⚠️  WARNING: Architecture completeness score is {validation_result.score}%", file=sys.stderr)
            print("   Consider adding more details for better threat analysis.\n", file=sys.stderr)
            
            if not args.force:
                response = input("Continue anyway? (y/N): ")
                if response.lower() != 'y':
                    print("❌ Validation failed. Use --force to override or improve the architecture file.", file=sys.stderr)
                    sys.exit(1)
    elif validate_only:
        print("❌ Validator not available. Install architecture_validator.py", file=sys.stderr)
        sys.exit(1)

    # Parse STRIDE focus
    focus_areas = None
    if args.stride:
        focus_areas = [cat.upper().strip() for cat in args.stride.split(',')]

    # Parse domain
    domain = args.domain
    
    # Parse compliance frameworks
    compliance = None
    if args.compliance:
        compliance = [c.strip().lower() for c in args.compliance.split(',')]

    # Initialize threat modeler
    modeler = UniversalThreatModeler(
        model=args.model,
        use_lmstudio=use_lmstudio,
        ollama_url=args.ollama_url,
        lmstudio_url=args.lmstudio_url
    )

    service_name = "LMStudio" if use_lmstudio else "Ollama"
    
    # Build context message
    context_parts = []
    if domain:
        context_parts.append(f"Domain: {modeler.domains.get(domain, domain)}")
    if compliance:
        frameworks = [str(modeler.compliance_frameworks.get(c, c)) for c in compliance if c and modeler.compliance_frameworks.get(c)]
        if frameworks:
            context_parts.append(f"Compliance: {', '.join(frameworks)}")
    
    context_msg = f" ({', '.join(context_parts)})" if context_parts else ""
    print(f"🛡️ Generating threat model using {service_name} with {args.model}{context_msg}...", file=sys.stderr)

    try:
        # Read architecture
        if args.file:
            try:
                architecture = modeler.load_architecture(args.file)
            except Exception as e:
                print(f"❌ Error loading architecture file: {e}")
                sys.exit(1)
        else:
            architecture = content
        
        if args.comprehensive:
            # Generate comprehensive report with matrix and diagram
            print("📊 Generating comprehensive threat analysis with matrix and diagram...", file=sys.stderr)
            
            # Generate full analysis
            result = modeler.analyze_threats(architecture, focus_areas, domain, compliance)
            
            if "error" in result:
                print(f"❌ Error: {result['error']}", file=sys.stderr)
                sys.exit(1)
            
            # Generate threat matrix
            matrix_result = modeler.generate_threat_matrix(architecture)
            matrix_output = modeler.format_threat_matrix(matrix_result, args.format)
            
            # Generate SDL diagram (skip if generation fails to avoid UI errors)
            diagram_result = modeler.generate_sdl_diagram(architecture)
            diagram_section = ""
            if diagram_result.get("success"):
                diagram_section = modeler.format_sdl_diagram(diagram_result)
            
            # Combine into comprehensive report
            if args.format == "markdown":
                output = f"""# Comprehensive Threat Analysis Report

## Architecture Overview
{architecture[:500]}{'...' if len(architecture) > 500 else ''}

## Threat Analysis
{result['threat_model']}

## Threat Matrix Analysis
{matrix_output}

## SDL Security Architecture Diagram
{diagram_section}

---
*Report generated by Universal Threat Modeler using {service_name}*
*Generated at: {result['timestamp']}*
"""
            else:
                output = f"""COMPREHENSIVE THREAT ANALYSIS REPORT
{'=' * 60}

ARCHITECTURE OVERVIEW:
{architecture[:500]}{'...' if len(architecture) > 500 else ''}

THREAT ANALYSIS:
{result['threat_model']}

THREAT MATRIX ANALYSIS:
{matrix_output}

SDL SECURITY ARCHITECTURE DIAGRAM:
{diagram_section}

---
Report generated by Universal Threat Modeler using {service_name}
Generated at: {result['timestamp']}
"""
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "comprehensive")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        elif args.matrix:
            # Generate matrix only
            print("📊 Generating threat matrix...", file=sys.stderr)
            matrix_result = modeler.generate_threat_matrix(architecture)
            output = modeler.format_threat_matrix(matrix_result, args.format)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "matrix")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        elif args.diagram:
            # Generate SDL diagram only
            print("🏗️ Generating SDL architecture diagram...", file=sys.stderr)
            diagram_result = modeler.generate_sdl_diagram(architecture)
            output = modeler.format_sdl_diagram(diagram_result)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "diagram")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)
        else:
            # Generate full analysis
            result = modeler.analyze_threats(architecture, focus_areas, domain, compliance)
            
            if "error" in result:
                output = f"❌ Error: {result['error']}"
            else:
                output = []
                if args.format == "markdown":
                    output.append("# 🛡️ AI THREAT MODEL ANALYSIS")
                    output.append("")
                    output.append(f"**📅 Generated:** {result['timestamp']}")
                    output.append(f"**🤖 Service:** {result['service_used']}")
                    output.append(f"**🎯 Model:** {result['model_used']}")
                    output.append(f"**📋 Focus:** {result['stride_focus']}")
                    output.append(f"**🏢 Domain:** {result.get('domain', 'General')}")
                    if result.get('compliance'):
                        output.append(f"**⚖️ Compliance:** {', '.join(result['compliance'])}")
                    output.append("")
                else:
                    output.append("🛡️ AI THREAT MODEL ANALYSIS")
                    output.append("=" * 50)
                    output.append(f"📅 Generated: {result['timestamp']}")
                    output.append(f"🤖 Service: {result['service_used']}")
                    output.append(f"🎯 Model: {result['model_used']}")
                    output.append(f"📋 Focus: {result['stride_focus']}")
                    output.append(f"🏢 Domain: {result.get('domain', 'General')}")
                    if result.get('compliance'):
                        output.append(f"⚖️ Compliance: {', '.join(result['compliance'])}")
                    output.append("")
                
                output.append(result['threat_model'])
                output = "\n".join(output)
            
            # Auto-save to reports directory
            saved_path = modeler.save_report_to_file(output, "threat_analysis")
            print(f"📁 Report auto-saved to: {saved_path}", file=sys.stderr)

        # Output results
        if args.output:
            # Handle PDF export
            if args.format == "pdf" and args.output.endswith('.pdf'):
                # Convert markdown to PDF
                temp_md = args.output.replace('.pdf', '_temp.md')
                with open(temp_md, 'w') as f:
                    # Ensure output is in markdown format for PDF conversion
                    if isinstance(output, str):
                        f.write(output)
                    else:
                        f.write("\n".join(output))
                
                try:
                    # Try pandoc first
                    subprocess.run(['pandoc', temp_md, '-o', args.output], check=True)
                    print(f"✅ PDF report saved to {args.output}", file=sys.stderr)
                    # Clean up temp file
                    os.remove(temp_md)
                except (subprocess.CalledProcessError, FileNotFoundError):
                    try:
                        # Try markdown-pdf as fallback
                        subprocess.run(['markdown-pdf', temp_md, '-o', args.output], check=True)
                        print(f"✅ PDF report saved to {args.output}", file=sys.stderr)
                        os.remove(temp_md)
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        print(f"⚠️  PDF conversion failed. Markdown saved to {temp_md}", file=sys.stderr)
                        print(f"💡 Install pandoc or markdown-pdf for PDF export", file=sys.stderr)
            else:
                # Regular file output
                with open(args.output, 'w') as f:
                    if isinstance(output, str):
                        f.write(output)
                    else:
                        f.write("\n".join(output))
                print(f"✅ Report saved to {args.output}", file=sys.stderr)
        else:
            if isinstance(output, str):
                print(output)
            else:
                print("\n".join(output))

    except Exception as e:
        print(f"❌ Error during analysis: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

