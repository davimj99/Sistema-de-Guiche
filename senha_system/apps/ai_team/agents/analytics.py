from .base import BaseAgent


class AnalyticsAgent(BaseAgent):
    key = "analytics"
    label = "Agente Analytics"
    specialty = "Indicadores, tendências e produtividade"
    description = "Analisa os agregados e relatórios produzidos pelos serviços Analytics do Django."
    system_prompt = (
        "Analise somente os indicadores agregados fornecidos pelos serviços Analytics do Django. "
        "Informe período, fonte e limitações. Não calcule valores não disponíveis nem invente tendências."
    )
