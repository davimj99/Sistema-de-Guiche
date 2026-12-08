from abc import ABC, abstractmethod
from django.conf import settings


class ProviderUnavailable(RuntimeError):
    pass


class LLMProvider(ABC):
    """Provider boundary. Implementations receive only minimized structured context."""

    @abstractmethod
    def generate(self, *, system_prompt: str, question: str, context: dict) -> str:
        """Return a response or raise ProviderUnavailable; never access the database."""

    @abstractmethod
    def check_available(self) -> bool:
        """Check provider connectivity without downloading models."""
    @property
    def timeout_seconds(self):
        return settings.AI_TEAM_LLM_TIMEOUT_SECONDS

