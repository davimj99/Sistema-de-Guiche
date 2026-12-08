from .base import BaseAgent


class DataAgent(BaseAgent):
    key = "data"
    label = "Agente Operacional"
    system_prompt = (
        "Analise indicadores de operação do guichê somente com os agregados autorizados. "
        "Não solicite nem produza SQL, não infira dados individuais e explique ausências."
    )
