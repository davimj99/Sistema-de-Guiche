"""Minimal Ollama HTTP adapter; model pulls are intentionally never attempted."""
import json
import logging
import threading
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .base import LLMProvider, ProviderUnavailable

logger = logging.getLogger(__name__)

_generation_lock = threading.BoundedSemaphore(1)


class OllamaProvider(LLMProvider):
    def __init__(self):
        self.base_url = settings.AI_TEAM_OLLAMA_URL.rstrip("/")
        self.model = settings.AI_TEAM_OLLAMA_MODEL
        self.context_tokens = settings.AI_TEAM_OLLAMA_CONTEXT_TOKENS

    def _request(self, path, payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
                if not isinstance(result, dict):
                    raise ProviderUnavailable("O Ollama retornou uma resposta inválida.")
                return result
        except TimeoutError as exc:
            logger.warning("ollama_request_timeout", extra={"provider": "ollama", "path": path, "model": self.model})
            raise ProviderUnavailable("O Ollama excedeu o tempo limite configurado.") from exc
        except HTTPError as exc:
            logger.warning("ollama_http_error", extra={"provider": "ollama", "path": path, "model": self.model, "status_code": exc.code})
            message = "Ollama não encontrou o modelo configurado. Instale-o manualmente com ollama pull." if exc.code == 404 else "O Ollama recusou a solicitação."
            raise ProviderUnavailable(message) from exc
        except (URLError, OSError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("ollama_connection_error", extra={"provider": "ollama", "path": path, "model": self.model})
            raise ProviderUnavailable("O Ollama está indisponível ou retornou uma resposta inválida.") from exc

    def check_available(self):
        try:
            result = self._request("/api/tags")
            models = result.get("models", [])
            if not isinstance(models, list):
                return False
            expected = self.model if ":" in self.model else self.model + ":latest"
            return any(
                isinstance(model, dict)
                and (model.get("name") == expected or model.get("model") == expected)
                for model in models
            )
        except ProviderUnavailable:
            return False

    def generate(self, *, system_prompt, question, context):
        payload = {
            "model": self.model,
            "stream": False,
            "system": system_prompt,
            "prompt": "Contexto autorizado (dados agregados):\n" + json.dumps(context, ensure_ascii=False) + "\n\nPergunta: " + question,
            "options": {"num_ctx": self.context_tokens, "num_predict": 384},
        }
        if not _generation_lock.acquire(timeout=self.timeout_seconds):
            raise ProviderUnavailable("O Ollama está ocupado; tente novamente em instantes.")
        try:
            # The Django request/orchestrator stack is synchronous; HTTP remains timeout bounded.
            result = self._request("/api/generate", payload)
        finally:
            _generation_lock.release()
        if result.get("error"):
            raise ProviderUnavailable("O Ollama não conseguiu gerar uma resposta. Confirme o modelo instalado.")
        answer = result.get("response")
        if not isinstance(answer, str) or not answer.strip():
            raise ProviderUnavailable("O Ollama retornou uma resposta vazia.")
        return answer.strip()
