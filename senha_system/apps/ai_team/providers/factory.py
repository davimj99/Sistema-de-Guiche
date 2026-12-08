from django.conf import settings
from django.utils.module_loading import import_string

from .base import ProviderUnavailable


def get_provider():
    provider_path = getattr(settings, "AI_TEAM_LLM_PROVIDER", "")
    if not provider_path:
        raise ProviderUnavailable("O provedor de IA ainda não foi configurado.")
    provider_class = import_string(provider_path)
    return provider_class()
