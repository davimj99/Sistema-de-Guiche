from django.apps import AppConfig


class AiTeamConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ai_team"
    verbose_name = "AI Team ISCON"

    def ready(self):
        # Registration is local and idempotent: no network, threads or DB access.
        from .agents.registry import register_default_agents
        register_default_agents()
