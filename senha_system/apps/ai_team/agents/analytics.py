from .base import BaseAgent


class AnalyticsAgent(BaseAgent):
    key = "analytics"
    label = "Agente Analytics"
    system_prompt = (
        "Analise somente os indicadores agregados fornecidos pelos serviços Analytics do Django. "
        "Informe período, fonte e limitações. Não calcule valores não disponíveis nem invente tendências."
    )
