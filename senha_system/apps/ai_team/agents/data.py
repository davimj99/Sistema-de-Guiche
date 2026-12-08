from .base import BaseAgent


class DataAgent(BaseAgent):
    key = "data"
    label = "Agente de Dados"
    system_prompt = (
        "Responda apenas com os agregados do contexto estruturado. Não solicite nem produza SQL, "
        "não infira dados individuais e explique quando a informação não estiver disponível."
    )
