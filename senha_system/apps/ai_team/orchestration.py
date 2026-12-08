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


def orchestrate(question, agent_key=None, on_event=None):
    events = []
    def emit(state, message):
        event = {"state": state, "message": message}
        events.append(event)
        if on_event:
            on_event(event)
    if agent_key is not None and agent_key not in AGENTS:
        raise OrchestrationError("O agente selecionado não existe.", "invalid_agent")
    try:
        emit("analisando", "Preparando contexto autorizado")
        provider = get_provider()
        context = build_analytics_context()
        if agent_key:
            agent = AGENTS[agent_key]
            emit("processando", agent.label + " está processando")
            answer = agent.respond(provider=provider, question=question, context=context)
            individual = [{"agent": agent.key, "agent_label": agent.label, "answer": answer.strip()}]
        else:
            # Coordinator routes selectively. One shared model, one call at a time.
            agent = select_agent(question)
            emit("processando", agent.label + " está processando")
            specialist_answer = agent.respond(provider=provider, question=question, context=context)
            individual = [{"agent": agent.key, "agent_label": agent.label, "answer": specialist_answer.strip()}]
            if agent.key == "analytics":
                answer = specialist_answer
            else:
                coordinator = AGENTS["analytics"]
                emit("processando", "Coordenador está consolidando a resposta")
                answer = provider.generate(
                    system_prompt="Você é o Coordenador AI Team ISCON. Consolide a resposta do especialista sem introduzir fatos. Seja conciso.",
                    question="Pergunta original: " + question + "\nResposta do especialista (" + agent.label + "): " + specialist_answer,
                    context=context,
                )
                individual.append({"agent": coordinator.key, "agent_label": "Coordenador AI Team", "answer": answer.strip()})
        if not isinstance(answer, str) or not answer.strip():
            raise OrchestrationError("O provedor retornou uma resposta inválida.", "invalid_provider_response")
        answer = answer.strip()[:8000]
    except ProviderUnavailable as exc:
        raise OrchestrationError(str(exc)) from exc
    emit("concluido", "Resposta concluída")
    return {
        "answer": answer,
        "agent": agent.key,
        "agent_label": agent.label,
        "individual_answers": individual,
        "events": events,
        "period": context["periodo"],
        "source": context["fonte"],
        "limitations": context["limitacoes"],
    }
