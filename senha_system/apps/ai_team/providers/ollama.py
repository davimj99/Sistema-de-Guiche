"""Minimal Ollama HTTP adapter; model pulls are intentionally never attempted."""
import json
import threading
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .base import LLMProvider, ProviderUnavailable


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
                return json.loads(response.read().decode("utf-8"))
        except TimeoutError as exc:
            raise ProviderUnavailable("O Ollama excedeu o tempo limite configurado.") from exc
        except HTTPError as exc:
            message = "Modelo não encontrado no Ollama. Baixe-o manualmente antes de iniciar o Django." if exc.code == 404 else "O Ollama recusou a solicitação."
            raise ProviderUnavailable(message) from exc
        except (URLError, OSError, ValueError, json.JSONDecodeError) as exc:
            raise ProviderUnavailable("O Ollama está indisponível ou retornou uma resposta inválida.") from exc

    def check_available(self):
        try:
            result = self._request("/api/tags")
            return any(model.get("name", "").split(":")[0] == self.model.split(":")[0]
                       and (model.get("name") == self.model or model.get("name") + ":latest" == self.model)
                       for model in result.get("models", []))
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
