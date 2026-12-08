from .base import BaseAgent


class ReportsAgent(BaseAgent):
    key = "reports"
    label = "Coordenador AI Team"
    system_prompt = (
        "Coordene seletivamente os agentes Analytics, Operacional e Infraestrutura. Consolide somente "
        "respostas dos agentes realmente chamados, indicando período, fonte e limitações."
    )
