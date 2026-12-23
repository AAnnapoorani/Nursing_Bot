"""
Unified LLM Provider Abstraction for Nursing Career Awareness RAG Chatbot.

Supports:
- OllamaProvider (local offline default: qwen2.5:1.5b)
- OpenAIProvider (official OpenAI SDK via Responses API)
- GeminiProvider (official Google GenAI SDK)

All providers share a common interface (`generate`) with configurable
timeout, bounded retries, and standardized telemetry.
"""

import os
import time
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Tuple
import requests

logger = logging.getLogger("NursingLLMProviders")


class LLMProviderError(Exception):
    """Standardized exception raised by LLM providers."""
    def __init__(self, message: str, provider: str, error_type: str = "provider_error", retryable: bool = False):
        super().__init__(message)
        self.provider = provider
        self.error_type = error_type
        self.retryable = retryable


class BaseLLMProvider(ABC):
    """Abstract base class for all LLM providers."""

    def __init__(self, model: str, timeout: int = 60, max_retries: int = 2):
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return canonical provider name ('ollama', 'openai', 'gemini')."""
        pass

    @abstractmethod
    def _generate_once(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> Tuple[str, Dict[str, Any]]:
        """Execute a single generation call without retry logic."""
        pass

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> Tuple[str, Dict[str, Any]]:
        """Execute generation with bounded exponential-backoff retries for transient errors."""
        last_err = None
        for attempt in range(self.max_retries + 1):
            try:
                return self._generate_once(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except LLMProviderError as err:
                last_err = err
                if not err.retryable or attempt >= self.max_retries:
                    raise
                backoff = min(2 ** attempt, 8)
                logger.warning(
                    f"[{self.provider_name}] Retryable error ({err.error_type}) on attempt {attempt + 1}/{self.max_retries + 1}. "
                    f"Retrying in {backoff}s..."
                )
                time.sleep(backoff)
        if last_err is not None:
            raise last_err
        raise LLMProviderError("Generation failed without an exception.", self.provider_name)


class OllamaProvider(BaseLLMProvider):
    """Local Ollama provider using /api/generate."""

    def __init__(
        self,
        model: Optional[str] = None,
        url: Optional[str] = None,
        timeout: int = 180,
        max_retries: int = 1,
    ):
        resolved_model = (model or os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")).strip()
        super().__init__(model=resolved_model, timeout=timeout, max_retries=max_retries)
        self.url = (url or os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")).strip()

    @property
    def provider_name(self) -> str:
        return "ollama"

    def _generate_once(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> Tuple[str, Dict[str, Any]]:
        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
        t0 = time.time()
        try:
            response = requests.post(
                self.url,
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "stream": False,
                    "keep_alive": "15m",
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                },
                timeout=self.timeout,
            )
            duration_ms = round((time.time() - t0) * 1000, 2)
            response.raise_for_status()
            data = response.json()
            answer = data.get("response", "").strip()
            if not answer:
                raise LLMProviderError("Ollama returned an empty response.", "ollama", "empty_response", retryable=False)

            telemetry = {
                "provider": "ollama",
                "model": self.model,
                "latency_ms": duration_ms,
                "input_tokens": data.get("prompt_eval_count"),
                "output_tokens": data.get("eval_count"),
            }
            return answer, telemetry
        except requests.Timeout as err:
            raise LLMProviderError(f"Ollama request timed out: {err}", "ollama", "timeout", retryable=True)
        except requests.RequestException as err:
            raise LLMProviderError(f"Could not reach Ollama at {self.url}: {err}", "ollama", "connection_error", retryable=False)


class OpenAIProvider(BaseLLMProvider):
    """Cloud OpenAI provider using the official OpenAI Responses API."""

    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 2,
    ):
        resolved_model = (model or os.getenv("OPENAI_MODEL", "")).strip()
        if not resolved_model:
            raise LLMProviderError("OPENAI_MODEL / LLM_MODEL is not configured.", "openai", "config_error", retryable=False)
        super().__init__(model=resolved_model, timeout=timeout, max_retries=max_retries)
        self.api_key = (api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")).strip()
        self._client = None

    @property
    def provider_name(self) -> str:
        return "openai"

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise LLMProviderError("OPENAI_API_KEY is not set in environment.", "openai", "auth_error", retryable=False)
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key, timeout=self.timeout)
            except ImportError:
                raise LLMProviderError("The 'openai' package is not installed.", "openai", "missing_dependency", retryable=False)
        return self._client

    def _generate_once(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> Tuple[str, Dict[str, Any]]:
        import openai
        client = self._get_client()
        t0 = time.time()
        try:
            kwargs: Dict[str, Any] = {
                "model": self.model,
                "input": prompt,
            }
            if system_instruction:
                kwargs["instructions"] = system_instruction

            response = client.responses.create(**kwargs)
            duration_ms = round((time.time() - t0) * 1000, 2)

            answer = getattr(response, "output_text", None)
            if answer is None:
                if hasattr(response, "choices") and response.choices:
                    answer = response.choices[0].message.content
                else:
                    answer = str(response)
            answer = str(answer).strip()

            usage = getattr(response, "usage", None)
            telemetry = {
                "provider": "openai",
                "model": getattr(response, "model", self.model),
                "latency_ms": duration_ms,
                "input_tokens": getattr(usage, "input_tokens", None) if usage else None,
                "output_tokens": getattr(usage, "output_tokens", None) if usage else None,
                "total_tokens": getattr(usage, "total_tokens", None) if usage else None,
            }
            return answer, telemetry
        except openai.RateLimitError as err:
            is_quota = "credit" in str(err).lower() or "quota" in str(err).lower()
            raise LLMProviderError(str(err), "openai", "quota_exceeded" if is_quota else "rate_limit", retryable=not is_quota)
        except openai.AuthenticationError as err:
            raise LLMProviderError(f"Authentication failed: {err}", "openai", "auth_error", retryable=False)
        except openai.NotFoundError as err:
            raise LLMProviderError(f"Model '{self.model}' not found: {err}", "openai", "not_found", retryable=False)
        except (openai.APITimeoutError, openai.APIConnectionError) as err:
            raise LLMProviderError(f"Connection/timeout error: {err}", "openai", "connection_error", retryable=True)
        except Exception as err:
            raise LLMProviderError(f"Unexpected OpenAI error: {err}", "openai", "provider_error", retryable=False)


class GeminiProvider(BaseLLMProvider):
    """Cloud Google Gemini provider using the official google-genai SDK."""

    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 2,
    ):
        resolved_model = (model or os.getenv("GEMINI_MODEL", "")).strip()
        if not resolved_model:
            raise LLMProviderError("GEMINI_MODEL / LLM_MODEL is not configured.", "gemini", "config_error", retryable=False)
        super().__init__(model=resolved_model, timeout=timeout, max_retries=max_retries)
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self._client = None

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise LLMProviderError("GEMINI_API_KEY is not set in environment.", "gemini", "auth_error", retryable=False)
            try:
                from google import genai
                self._client = genai.Client(api_key=self.api_key)
            except ImportError:
                raise LLMProviderError("The 'google-genai' package is not installed.", "gemini", "missing_dependency", retryable=False)
        return self._client

    def _generate_once(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> Tuple[str, Dict[str, Any]]:
        from google.genai import types
        client = self._get_client()
        t0 = time.time()
        try:
            config = types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
                system_instruction=system_instruction if system_instruction else None,
            )
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )
            duration_ms = round((time.time() - t0) * 1000, 2)
            answer = (getattr(response, "text", None) or "").strip()
            if not answer:
                raise LLMProviderError("Gemini returned an empty response.", "gemini", "empty_response", retryable=False)

            usage = getattr(response, "usage_metadata", None)
            in_tok = getattr(usage, "prompt_token_count", None) if usage else None
            out_tok = getattr(usage, "candidates_token_count", None) if usage else None
            tot_tok = getattr(usage, "total_token_count", None) if usage else None

            telemetry = {
                "provider": "gemini",
                "model": self.model,
                "latency_ms": duration_ms,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "total_tokens": tot_tok,
            }
            return answer, telemetry
        except LLMProviderError:
            raise
        except Exception as err:
            err_str = str(err).lower()
            retryable = any(k in err_str for k in ("429", "rate", "timeout", "503", "unavailable"))
            err_type = "rate_limit" if "429" in err_str or "rate" in err_str else "provider_error"
            raise LLMProviderError(f"Gemini error: {err}", "gemini", err_type, retryable=retryable)


def get_llm_provider(
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    timeout: Optional[int] = None,
    max_retries: Optional[int] = None,
) -> BaseLLMProvider:
    """
    Factory returning the configured LLM provider instance.
    Reads LLM_PROVIDER, LLM_MODEL, LLM_TIMEOUT, LLM_MAX_RETRIES from environment by default.
    """
    prov = (provider_name or os.getenv("LLM_PROVIDER", "ollama")).strip().lower()
    mod = (model_name or os.getenv("LLM_MODEL", "")).strip() or None
    tout = timeout if timeout is not None else int(os.getenv("LLM_TIMEOUT", "60"))
    retries = max_retries if max_retries is not None else int(os.getenv("LLM_MAX_RETRIES", "2"))

    if prov == "ollama":
        return OllamaProvider(model=mod or os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"), timeout=tout, max_retries=retries)
    elif prov == "openai":
        return OpenAIProvider(model=mod or os.getenv("OPENAI_MODEL", ""), timeout=tout, max_retries=retries)
    elif prov == "gemini":
        return GeminiProvider(model=mod or os.getenv("GEMINI_MODEL", ""), timeout=tout, max_retries=retries)
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER: '{prov}'. Expected 'ollama', 'openai', or 'gemini'.")
