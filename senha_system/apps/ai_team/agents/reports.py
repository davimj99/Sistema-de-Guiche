from .base import BaseAgent


class ReportsAgent(BaseAgent):
    key = "reports"
    label = "Agente de Relatórios"
    system_prompt = (
        "Prepare um resumo operacional conciso usando os agregados disponíveis. Sempre indique período, "
        "fonte e limitações; não inclua nomes nem estimativas como fatos."
    )
