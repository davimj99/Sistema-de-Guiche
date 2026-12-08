"""Synchronous, sequential routing from Django views to read-only AI agents."""
from .agents.registry import get_registered_agents
from .providers import ProviderUnavailable, get_provider
from .services.analytics import AnalyticsService
from .services.diagnostics import DiagnosticsService
from .services.monitoring import MonitoringService


class OrchestrationError(RuntimeError):
    def __init__(self, message, code="provider_unavailable"):
        super().__init__(message)
        self.code = code


AGENTS = get_registered_agents()
CONTEXT_SERVICES = {
    "analytics": AnalyticsService.get_context,
    "monitoring": MonitoringService.get_context,
    "diagnostics": DiagnosticsService.get_context,
}


def select_agent(question):
    text = question.casefold()
    if any(word in text for word in (
        "diagnóstico", "diagnostico", "falha", "erro", "exception", "stack trace", "causa técnica",
        "causa tecnica", "log", "investigar", "investigação", "investigacao",
    )):
        return AGENTS["diagnostics"]
    if any(word in text for word in (
        "fila", "aguardando", "guichê", "guiche", "guichês", "guiches", "monitoramento",
        "anormal", "situação atual", "situacao atual", "agora", "chamando",
    )):
        return AGENTS["monitoring"]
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
    agent = AGENTS[agent_key] if agent_key else select_agent(question)
    emit("analisando", "Preparando dados autorizados do Django")
    try:
        provider = get_provider()
        # Fetch only the selected agent's allowlisted context.
        context = CONTEXT_SERVICES[agent.key]()
        emit("processando", agent.label + " está processando")
        answer = agent.respond(provider=provider, question=question, context=context)
    except ProviderUnavailable as exc:
        raise OrchestrationError(str(exc), "provider_unavailable") from exc
    except Exception as exc:
        raise OrchestrationError("Não foi possível consultar os dados autorizados para este agente.", "context_unavailable") from exc

    if not isinstance(answer, str) or not answer.strip():
        raise OrchestrationError("O provedor retornou uma resposta inválida.", "invalid_provider_response")
    answer = answer.strip()[:8000]
    emit("concluido", "Resposta concluída")
    return {
        "answer": answer,
        "agent": agent.key,
        "agent_label": agent.label,
        "individual_answers": [{"agent": agent.key, "agent_label": agent.label, "answer": answer}],
        "events": events,
        "period": context.get("periodo"),
        "source": context.get("fonte", "Serviços autorizados do Sistema de Guichê ISCON"),
        "limitations": context.get("limitacoes", context.get("observacoes", context.get("restricoes", []))),
    }
