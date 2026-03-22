"""
llm_client.py — Production-grade, unified multi-backend LLM client.

Supports all 9 backends from UniversalThreatModeler / BaseReflectionAgent:
  ollama · lmstudio · huggingface · copilot · openai · anthropic · gemini · azure · openrouter

Design goals:
  - Single source of truth: replaces duplicated dispatch in UniversalThreatModeler,
    BaseReflectionAgent, and inline code in ai_services.py.
  - All SDK imports are guarded and lazy-initialised; missing deps never crash import.
  - Retries with exponential back-off for transient errors.
  - Proper structured logging (no print to stderr).
  - JSON-mode support where the backend allows it (openai / azure / compatible).
  - Thread-safe: each LLMClient instance owns its SDK client singletons.
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Dict, Generator, List, Optional

import requests
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("threat_analysis.llm_client")

# ─────────────────────────────────────────────────────────────────────────────
# Optional SDK guards
# ─────────────────────────────────────────────────────────────────────────────

HAS_OPENAI = False
try:
    import openai as _openai_lib
    HAS_OPENAI = True
except ImportError:
    pass

HAS_ANTHROPIC = False
try:
    import anthropic as _anthropic_lib
    HAS_ANTHROPIC = True
except ImportError:
    pass

HAS_GEMINI = False
try:
    import google.generativeai as _genai_lib
    HAS_GEMINI = True
except ImportError:
    pass

HAS_HUGGINGFACE = False
try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline  # noqa: F401
    from huggingface_hub import login  # noqa: F401
    HAS_HUGGINGFACE = True
except ImportError:
    pass

# ─────────────────────────────────────────────────────────────────────────────
# Configuration model
# ─────────────────────────────────────────────────────────────────────────────

SUPPORTED_BACKENDS = {
    "ollama", "lmstudio", "huggingface", "copilot",
    "openai", "anthropic", "gemini", "azure", "openrouter",
}


class LLMConfig(BaseModel):
    """Serialisable configuration for one LLM backend instance."""

    backend: str = Field("ollama", description="One of: " + ", ".join(sorted(SUPPORTED_BACKENDS)))
    model: str = Field("llama3.2:1b")

    # Local inference
    ollama_url: str = Field("http://localhost:11434")
    lmstudio_url: str = Field("http://localhost:1234")

    # Cloud credentials
    api_key: Optional[str] = Field(None, description="API key for OpenAI / Anthropic / Gemini / OpenRouter")
    copilot_token: Optional[str] = Field(None)
    azure_url: str = Field("")

    # HuggingFace
    hf_token: Optional[str] = Field(None)
    device: str = Field("auto")
    load_in_4bit: bool = False
    load_in_8bit: bool = False
    cache_dir: Optional[str] = None

    # Generation params
    temperature: float = Field(0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(4096, ge=128)
    top_p: float = Field(0.9, ge=0.0, le=1.0)
    repeat_penalty: float = Field(1.2, ge=0.0, le=3.0)

    @field_validator("backend", mode="before")
    @classmethod
    def _normalise_backend(cls, v: str) -> str:
        v = str(v).lower().strip()
        if v not in SUPPORTED_BACKENDS:
            raise ValueError(f"Unknown backend '{v}'. Choose one of: {sorted(SUPPORTED_BACKENDS)}")
        return v

    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Build a LLMConfig reading well-known environment variables."""
        return cls(
            backend=os.getenv("LLM_BACKEND", "ollama"),
            model=os.getenv("LLM_MODEL", "llama3.2:1b"),
            ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434"),
            lmstudio_url=os.getenv("LMSTUDIO_URL", "http://localhost:1234"),
            api_key=os.getenv("LLM_API_KEY"),
            copilot_token=os.getenv("GITHUB_TOKEN"),
            azure_url=os.getenv("AZURE_OPENAI_ENDPOINT", ""),
            hf_token=os.getenv("HF_TOKEN"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.3")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
        )


# ─────────────────────────────────────────────────────────────────────────────
# LLMClient
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_DEFAULT = "You are a cybersecurity threat modeling expert."
_RETRY_DELAYS = [1, 2, 4]  # seconds — simple exponential back-off (3 attempts total)


class LLMClient:
    """
    Unified LLM client that dispatches calls to any of 9 backends.

    Usage::

        cfg = LLMConfig(backend="ollama", model="llama3.1:8b")
        client = LLMClient(cfg)
        client.load_model()                 # only required for HuggingFace
        text = client.complete("Analyze …")
        for chunk in client.stream("Analyze …"):
            print(chunk, end="", flush=True)
    """

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self._openai_client: Any = None
        self._anthropic_client: Any = None
        self._gemini_model: Any = None
        self._hf_pipe: Any = None
        self._hf_tokenizer: Any = None
        logger.debug("[LLMClient] Initialised backend=%s model=%s", config.backend, config.model)

    # ── Model loading ──────────────────────────────────────────────────────

    def load_model(self) -> bool:
        """
        Initialise SDK client / load model weights.

        Must be called before complete() / stream() for cloud backends.
        For ollama / lmstudio it is a no-op (clients are lazy HTTP).
        Returns True on success, False on failure (logs error).
        """
        cfg = self.config
        backend = cfg.backend
        logger.info("[LLMClient] load_model() backend=%s model=%s", backend, cfg.model)

        if backend == "ollama" or backend == "lmstudio":
            return True  # no persistent client needed

        if backend == "copilot":
            if not HAS_OPENAI:
                logger.error("[LLMClient] openai package not installed (required for copilot)")
                return False
            token = cfg.copilot_token or os.getenv("GITHUB_TOKEN")
            if not token:
                logger.error("[LLMClient] copilot_token / GITHUB_TOKEN not set")
                return False
            self._openai_client = _openai_lib.OpenAI(
                base_url="https://models.github.ai",
                api_key=token,
            )
            logger.info("[LLMClient] Copilot client ready")
            return True

        if backend in ("openai", "azure", "openrouter"):
            if not HAS_OPENAI:
                logger.error("[LLMClient] openai package not installed")
                return False
            if not cfg.api_key:
                logger.error("[LLMClient] api_key not provided for backend=%s", backend)
                return False
            if backend == "azure":
                if not cfg.azure_url:
                    logger.error("[LLMClient] azure_url not set")
                    return False
                self._openai_client = _openai_lib.AzureOpenAI(
                    api_key=cfg.api_key,
                    azure_endpoint=cfg.azure_url,
                    api_version="2024-02-01",
                )
            elif backend == "openrouter":
                self._openai_client = _openai_lib.OpenAI(
                    api_key=cfg.api_key,
                    base_url="https://openrouter.ai/api/v1",
                )
            else:
                self._openai_client = _openai_lib.OpenAI(api_key=cfg.api_key)
            logger.info("[LLMClient] %s client ready", backend)
            return True

        if backend == "anthropic":
            if not HAS_ANTHROPIC:
                logger.error("[LLMClient] anthropic package not installed")
                return False
            if not cfg.api_key:
                logger.error("[LLMClient] api_key not provided for anthropic")
                return False
            self._anthropic_client = _anthropic_lib.Anthropic(api_key=cfg.api_key)
            logger.info("[LLMClient] Anthropic client ready")
            return True

        if backend == "gemini":
            if not HAS_GEMINI:
                logger.error("[LLMClient] google-generativeai package not installed")
                return False
            if not cfg.api_key:
                logger.error("[LLMClient] api_key not provided for gemini")
                return False
            _genai_lib.configure(api_key=cfg.api_key)
            self._gemini_model = _genai_lib.GenerativeModel(cfg.model)
            logger.info("[LLMClient] Gemini model ready")
            return True

        if backend == "huggingface":
            return self._load_hf_model()

        logger.error("[LLMClient] Unknown backend: %s", backend)
        return False

    def _load_hf_model(self) -> bool:
        cfg = self.config
        if not HAS_HUGGINGFACE:
            logger.error("[LLMClient] transformers / torch not installed")
            return False
        try:
            from transformers import BitsAndBytesConfig  # type: ignore
            if cfg.hf_token:
                login(token=cfg.hf_token)
                logger.info("[LLMClient] HuggingFace Hub authenticated")

            quantization_config = None
            if cfg.load_in_4bit:
                quantization_config = BitsAndBytesConfig(load_in_4bit=True)
            elif cfg.load_in_8bit:
                quantization_config = BitsAndBytesConfig(load_in_8bit=True)

            device_map = "auto" if cfg.device == "auto" else cfg.device
            cache_dir = cfg.cache_dir or os.path.expanduser("~/.cache/huggingface/hub")

            self._hf_tokenizer = AutoTokenizer.from_pretrained(
                cfg.model, token=cfg.hf_token, cache_dir=cache_dir
            )
            model = AutoModelForCausalLM.from_pretrained(
                cfg.model,
                device_map=device_map,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                quantization_config=quantization_config,
                token=cfg.hf_token,
                cache_dir=cache_dir,
            )
            from transformers import pipeline as _pipeline  # noqa: PLC0415
            self._hf_pipe = _pipeline(
                "text-generation",
                model=model,
                tokenizer=self._hf_tokenizer,
                max_new_tokens=cfg.max_tokens,
            )
            logger.info("[LLMClient] HuggingFace model %s loaded", cfg.model)
            return True
        except Exception as exc:
            logger.error("[LLMClient] HuggingFace load failed: %s", exc)
            return False

    # ── Connectivity check ─────────────────────────────────────────────────

    def is_available(self) -> bool:
        """Quick connectivity / readiness check. Does NOT load the model."""
        cfg = self.config
        if cfg.backend == "huggingface":
            return self._hf_pipe is not None
        if cfg.backend in ("copilot", "openai", "azure", "openrouter"):
            return self._openai_client is not None
        if cfg.backend == "anthropic":
            return self._anthropic_client is not None
        if cfg.backend == "gemini":
            return self._gemini_model is not None
        # ollama / lmstudio — HTTP ping
        try:
            if cfg.backend == "lmstudio":
                r = requests.get(f"{cfg.lmstudio_url}/v1/models", timeout=5)
            else:
                r = requests.get(f"{cfg.ollama_url}/api/tags", timeout=5)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self) -> List[str]:
        """Return available model names for local backends; empty list for cloud."""
        cfg = self.config
        try:
            if cfg.backend == "lmstudio":
                r = requests.get(f"{cfg.lmstudio_url}/v1/models", timeout=5)
                if r.status_code == 200:
                    return [m["id"] for m in r.json().get("data", [])]
            elif cfg.backend == "ollama":
                r = requests.get(f"{cfg.ollama_url}/api/tags", timeout=5)
                if r.status_code == 200:
                    return [m["name"] for m in r.json().get("models", [])]
        except requests.RequestException:
            pass
        return []

    # ── Core completion ────────────────────────────────────────────────────

    def complete(
        self,
        prompt: str,
        system_prompt: str = _SYSTEM_DEFAULT,
        json_mode: bool = False,
    ) -> str:
        """
        Non-streaming completion.  Returns the raw text response.
        Raises RuntimeError on unrecoverable failure after retries.
        """
        logger.debug(
            "[LLMClient] complete() backend=%s prompt_len=%d json_mode=%s",
            self.config.backend, len(prompt), json_mode,
        )
        last_error: Optional[Exception] = None
        for attempt, delay in enumerate([0] + _RETRY_DELAYS, start=1):
            if delay:
                logger.warning(
                    "[LLMClient] Retry %d/%d after %.1fs — prev error: %s",
                    attempt, len(_RETRY_DELAYS) + 1, delay, last_error,
                )
                time.sleep(delay)
            try:
                result = self._dispatch_complete(prompt, system_prompt, json_mode)
                logger.debug("[LLMClient] complete() response_len=%d", len(result))
                return result
            except Exception as exc:
                last_error = exc
                logger.warning("[LLMClient] attempt %d failed: %s", attempt, exc)

        raise RuntimeError(
            f"LLMClient.complete() failed after {len(_RETRY_DELAYS)+1} attempts: {last_error}"
        )

    def stream(
        self,
        prompt: str,
        system_prompt: str = _SYSTEM_DEFAULT,
    ) -> Generator[str, None, None]:
        """
        Streaming completion.  Yields text chunks as they arrive.
        Raises RuntimeError on failure.
        """
        logger.debug(
            "[LLMClient] stream() backend=%s prompt_len=%d",
            self.config.backend, len(prompt),
        )
        yield from self._dispatch_stream(prompt, system_prompt)

    # ── Backend dispatch — non-streaming ──────────────────────────────────

    def _dispatch_complete(
        self,
        prompt: str,
        system_prompt: str,
        json_mode: bool,
    ) -> str:
        cfg = self.config
        backend = cfg.backend

        # ── ollama ──────────────────────────────────────────────────────────
        if backend == "ollama":
            body: Dict[str, Any] = {
                "model": cfg.model,
                "prompt": f"{system_prompt}\n\n{prompt}",
                "stream": False,
                "options": {
                    "temperature": cfg.temperature,
                    "num_predict": cfg.max_tokens,
                    "repeat_penalty": cfg.repeat_penalty,
                    "top_p": cfg.top_p,
                },
            }
            if json_mode:
                body["format"] = "json"
            r = requests.post(f"{cfg.ollama_url}/api/generate", json=body, timeout=300)
            r.raise_for_status()
            return r.json().get("response", "")

        # ── lmstudio ────────────────────────────────────────────────────────
        if backend == "lmstudio":
            body = {
                "model": cfg.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": cfg.max_tokens,
                "temperature": cfg.temperature,
                "stream": False,
            }
            if json_mode:
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "output",
                        "strict": False,
                        "schema": {"type": "object"},
                    },
                }
            r = requests.post(
                f"{cfg.lmstudio_url}/v1/chat/completions",
                json=body,
                headers={"Content-Type": "application/json"},
                timeout=300,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

        # ── openai / azure / openrouter / copilot ───────────────────────────
        if backend in ("openai", "azure", "openrouter", "copilot"):
            if self._openai_client is None:
                raise RuntimeError(f"backend={backend}: load_model() was not called")
            kwargs: Dict[str, Any] = {
                "model": cfg.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": cfg.temperature,
                "max_tokens": cfg.max_tokens,
            }
            if json_mode and backend in ("openai", "azure", "openrouter"):
                kwargs["response_format"] = {"type": "json_object"}
            resp = self._openai_client.chat.completions.create(**kwargs)
            return resp.choices[0].message.content or ""

        # ── anthropic ───────────────────────────────────────────────────────
        if backend == "anthropic":
            if self._anthropic_client is None:
                raise RuntimeError("backend=anthropic: load_model() was not called")
            msg = self._anthropic_client.messages.create(
                model=cfg.model,
                max_tokens=cfg.max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": prompt}],
            )
            return msg.content[0].text

        # ── gemini ──────────────────────────────────────────────────────────
        if backend == "gemini":
            if self._gemini_model is None:
                raise RuntimeError("backend=gemini: load_model() was not called")
            resp = self._gemini_model.generate_content(
                f"{system_prompt}\n\n{prompt}"
            )
            return resp.text

        # ── huggingface ─────────────────────────────────────────────────────
        if backend == "huggingface":
            if self._hf_pipe is None:
                raise RuntimeError("backend=huggingface: load_model() was not called")
            messages = [{"role": "user", "content": f"{system_prompt}\n\n{prompt}"}]
            if hasattr(self._hf_tokenizer, "apply_chat_template"):
                formatted = self._hf_tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
            else:
                formatted = f"{system_prompt}\n\nUser: {prompt}\n\nAssistant:"
            out = self._hf_pipe(
                formatted,
                return_full_text=False,
                pad_token_id=self._hf_tokenizer.eos_token_id,
            )
            return out[0]["generated_text"]

        raise RuntimeError(f"Unknown backend: {backend}")

    # ── Backend dispatch — streaming ──────────────────────────────────────

    def _dispatch_stream(
        self, prompt: str, system_prompt: str
    ) -> Generator[str, None, None]:
        cfg = self.config
        backend = cfg.backend

        # ── ollama ──────────────────────────────────────────────────────────
        if backend == "ollama":
            r = requests.post(
                f"{cfg.ollama_url}/api/generate",
                json={
                    "model": cfg.model,
                    "prompt": f"{system_prompt}\n\n{prompt}",
                    "stream": True,
                    "options": {
                        "temperature": cfg.temperature,
                        "num_predict": cfg.max_tokens,
                        "repeat_penalty": 1.2,
                        "top_p": 0.9,
                    },
                },
                timeout=300,
                stream=True,
            )
            r.raise_for_status()
            for line in r.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line)
                        text = chunk.get("response", "")
                        if text:
                            yield text
                        if chunk.get("done", False):
                            return
                    except json.JSONDecodeError:
                        continue
            return

        # ── lmstudio ────────────────────────────────────────────────────────
        if backend == "lmstudio":
            r = requests.post(
                f"{cfg.lmstudio_url}/v1/chat/completions",
                headers={"Content-Type": "application/json"},
                json={
                    "model": cfg.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": cfg.max_tokens,
                    "temperature": cfg.temperature,
                    "stream": True,
                },
                timeout=300,
                stream=True,
            )
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                s = line.decode("utf-8") if isinstance(line, bytes) else line
                if s.startswith("data: "):
                    data = s[6:]
                    if data.strip() == "[DONE]":
                        return
                    try:
                        delta = json.loads(data)["choices"][0]["delta"].get("content", "")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
            return

        # ── openai / azure / openrouter / copilot ───────────────────────────
        if backend in ("openai", "azure", "openrouter", "copilot"):
            if self._openai_client is None:
                raise RuntimeError(f"backend={backend}: load_model() was not called")
            stream = self._openai_client.chat.completions.create(
                model=cfg.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=cfg.temperature,
                max_tokens=cfg.max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            return

        # ── anthropic ───────────────────────────────────────────────────────
        if backend == "anthropic":
            if self._anthropic_client is None:
                raise RuntimeError("backend=anthropic: load_model() was not called")
            with self._anthropic_client.messages.stream(
                model=cfg.model,
                max_tokens=cfg.max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": prompt}],
            ) as s:
                for text in s.text_stream:
                    yield text
            return

        # ── gemini ──────────────────────────────────────────────────────────
        if backend == "gemini":
            if self._gemini_model is None:
                raise RuntimeError("backend=gemini: load_model() was not called")
            for chunk in self._gemini_model.generate_content(
                f"{system_prompt}\n\n{prompt}", stream=True
            ):
                if chunk.text:
                    yield chunk.text
            return

        # ── huggingface — simulate streaming ────────────────────────────────
        if backend == "huggingface":
            text = self._dispatch_complete(prompt, system_prompt, json_mode=False)
            chunk_size = 80
            for i in range(0, len(text), chunk_size):
                yield text[i : i + chunk_size]
            return

        raise RuntimeError(f"Unknown backend: {backend}")

    # ── JSON completion helper ─────────────────────────────────────────────

    def complete_json(
        self,
        prompt: str,
        system_prompt: str = _SYSTEM_DEFAULT,
        repair_attempts: int = 2,
        max_tokens: Optional[int] = None,
    ) -> Any:
        """
        Call complete() with json_mode=True and parse the result.
        Falls back to best-effort JSON extraction on parse failure.
        Raises ValueError if JSON cannot be recovered after repair_attempts.

        max_tokens: override self.config.max_tokens for this call only
                    (useful for JSON-only calls that don't need 4096 output tokens).
        """
        original_max = self.config.max_tokens
        if max_tokens is not None:
            self.config.max_tokens = max_tokens
        try:
            raw = self.complete(prompt, system_prompt, json_mode=True)
        finally:
            self.config.max_tokens = original_max
        logger.debug("[LLMClient] complete_json: raw_len=%d", len(raw))
        return _extract_json(raw, repair_attempts=repair_attempts)

    # ── repr ───────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return f"LLMClient(backend={self.config.backend!r}, model={self.config.model!r})"


# ─────────────────────────────────────────────────────────────────────────────
# JSON extraction helpers  (shared with tc_agent logic)
# ─────────────────────────────────────────────────────────────────────────────

def _strip_think_blocks(text: str) -> str:
    """Remove <think>…</think> reasoning traces produced by Qwen/DeepSeek models."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _extract_json(raw: str, repair_attempts: int = 2) -> Any:
    """
    Multi-level JSON extraction strategy:
      1. Strip think blocks & markdown fences
      2. Direct json.loads
      3. Find outermost {...} / [...] with depth tracking
      4. Fallback: return raw string if all fail (caller can handle)
    """
    import re as _re

    # Level 1 — strip noise
    cleaned = _strip_think_blocks(raw)
    cleaned = _re.sub(r"```(?:json)?", "", cleaned).replace("```", "").strip()

    # Level 2 — direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Level 3 — find outermost {} or []
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start = cleaned.find(start_char)
        if start == -1:
            continue
        depth, end = 0, -1
        for i, ch in enumerate(cleaned[start:], start=start):
            if ch == start_char:
                depth += 1
            elif ch == end_char:
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end != -1:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass

    logger.warning("[LLMClient] JSON extraction failed; returning raw string")
    raise ValueError(f"Could not extract JSON from LLM response (len={len(raw)})")


import re  # noqa: E402  (needed for _strip_think_blocks at module level)
