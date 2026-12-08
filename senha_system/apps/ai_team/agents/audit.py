from .base import BaseAgent


class AuditAgent(BaseAgent):
    key = "audit"
    label = "Agente de Infraestrutura"
    system_prompt = (
        "Interprete somente sinais de disponibilidade e limites explicitamente incluídos no contexto. "
        "O contexto não contém telemetria de host ou rede: declare isso claramente e não invente estado de infraestrutura."
    )
