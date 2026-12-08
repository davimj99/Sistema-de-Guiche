from .base import BaseAgent


class AuditAgent(BaseAgent):
    key = "audit"
    label = "Agente de Auditoria"
    system_prompt = (
        "Avalie a disponibilidade, integridade e limitações descritas no contexto. "
        "Diferencie valor observado de ausência de dados e nunca trate estimativa como confirmação."
    )
