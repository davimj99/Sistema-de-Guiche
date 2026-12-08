from .agents import AnalyticsAgent, AuditAgent, DataAgent, ReportsAgent
from .context import build_analytics_context
from .providers import ProviderUnavailable, get_provider


class OrchestrationError(RuntimeError):
    def __init__(self, message, code="provider_unavailable"):
        super().__init__(message)
        self.code = code


AGENTS = {
    "analytics": AnalyticsAgent(),
    "data": DataAgent(),
    "audit": AuditAgent(),
    "reports": ReportsAgent(),
}


def select_agent(question):
    text = question.casefold()
    if any(word in text for word in ("auditoria", "integridade", "inconsist", "limitação", "confiável")):
        return AGENTS["audit"]
    if any(word in text for word in ("relatório", "resumo", "compar", "gerencial")):
        return AGENTS["reports"]
    if any(word in text for word in ("dado", "fonte", "disponível", "quantos", "quantas")):
        return AGENTS["data"]
    return AGENTS["analytics"]


def orchestrate(question, agent_key=None):
    if agent_key is not None and agent_key not in AGENTS:
        raise OrchestrationError("O agente selecionado não existe.", "invalid_agent")
    # Sem seleção manual, mantém a classificação existente do coordenador.
    agent = AGENTS[agent_key] if agent_key else select_agent(question)
    try:
        provider = get_provider()
        context = build_analytics_context()
        answer = agent.respond(provider=provider, question=question, context=context)
        if not isinstance(answer, str) or not answer.strip():
            raise OrchestrationError("O provedor retornou uma resposta inválida.", "invalid_provider_response")
        answer = answer.strip()[:8000]
    except ProviderUnavailable as exc:
        raise OrchestrationError(str(exc)) from exc
    return {
        "answer": answer,
        "agent": agent.key,
        "agent_label": agent.label,
        "period": context["periodo"],
        "source": context["fonte"],
        "limitations": context["limitacoes"],
    }
