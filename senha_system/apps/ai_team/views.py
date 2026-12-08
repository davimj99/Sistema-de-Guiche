import json
import logging

from django.http import JsonResponse
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_POST

from dashboard.permissions import admin_dashboard_required
from .orchestration import AGENTS, OrchestrationError, orchestrate

logger = logging.getLogger(__name__)
MAX_MESSAGE_LENGTH = 2000


@admin_dashboard_required
def chat_page(request):
    available = bool(getattr(settings, "AI_TEAM_LLM_PROVIDER", ""))
    agents = [{"key": agent.key, "label": agent.label, "specialty": specialty,
               "description": description, "status": "Configurado" if available else "Aguardando provedor"}
              for agent, specialty, description in [
                  (AGENTS["analytics"], "Indicadores operacionais", "Explora métricas agregadas do Dashboard."),
                  (AGENTS["data"], "Fontes e disponibilidade", "Explica quais dados estão disponíveis e seus limites."),
                  (AGENTS["audit"], "Integridade e limitações", "Ajuda a interpretar consistência e cobertura dos dados."),
                  (AGENTS["reports"], "Resumos gerenciais", "Organiza indicadores disponíveis em relatórios concisos."),
              ]]
    return render(request, "ai_team/chat.html", {"active_tab": "ai_team", "agents": agents,
                                                   "provider_available": available})


@admin_dashboard_required
@require_POST
def chat_api(request):
    if request.content_type != "application/json":
        return JsonResponse({"status": "erro", "mensagem": "Envie uma mensagem JSON."}, status=415)
    content_length = request.META.get("CONTENT_LENGTH")
    if content_length and content_length.isdigit() and int(content_length) > MAX_MESSAGE_LENGTH + 1024:
        return JsonResponse({"status": "erro", "mensagem": "A pergunta deve ter até 2.000 caracteres."}, status=413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"status": "erro", "mensagem": "Mensagem inválida."}, status=400)
    message = payload.get("message") if isinstance(payload, dict) else None
    agent_key = payload.get("agent") if isinstance(payload, dict) else None
    if agent_key == "auto":
        agent_key = None
    if agent_key is not None and (not isinstance(agent_key, str) or agent_key not in AGENTS):
        return JsonResponse({"status": "erro", "mensagem": "Selecione um agente válido."}, status=400)
    if not isinstance(message, str) or not message.strip():
        return JsonResponse({"status": "erro", "mensagem": "Escreva uma pergunta para continuar."}, status=400)
    message = message.strip()
    if len(message) > MAX_MESSAGE_LENGTH:
        return JsonResponse({"status": "erro", "mensagem": "A pergunta deve ter até 2.000 caracteres."}, status=400)

    try:
        result = orchestrate(message, agent_key=agent_key)
    except OrchestrationError as exc:
        logger.info("AI Team indisponível user_id=%s reason=%s", request.user.pk, exc.code)
        return JsonResponse({"status": "indisponivel", "codigo": exc.code, "mensagem": str(exc)}, status=503)
    except Exception:
        logger.exception("Falha na interação do AI Team user_id=%s", request.user.pk)
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível processar a pergunta agora."}, status=500)

    logger.info("AI Team interaction user_id=%s agent=%s", request.user.pk, result["agent"])
    return JsonResponse({"status": "sucesso", **result})
