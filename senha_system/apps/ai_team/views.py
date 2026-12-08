import json
import logging
from functools import wraps

from django.http import JsonResponse, HttpResponseForbidden
from django.conf import settings
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie

from .orchestration import AGENTS, OrchestrationError, orchestrate
from .providers import get_provider

logger = logging.getLogger(__name__)
MAX_MESSAGE_LENGTH = 2000


def superuser_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(settings.LOGIN_URL)
        if not request.user.is_superuser:
            return HttpResponseForbidden("Acesso restrito ao superusuário.")
        return view(request, *args, **kwargs)
    return wrapped


@superuser_required
@ensure_csrf_cookie
def chat_page(request):
    available = False
    if getattr(settings, "AI_TEAM_LLM_PROVIDER", ""):
        try:
            available = get_provider().check_available()
        except Exception:
            available = False
    agents = [{"key": agent.key, "label": agent.label, "specialty": specialty,
               "description": description, "status": "Configurado" if available else "Aguardando provedor"}
              for agent, specialty, description in [
                  (AGENTS["analytics"], "Coordenação e indicadores", "Encaminha perguntas e consolida respostas sem inventar fatos."),
                  (AGENTS["data"], "Operação do guichê", "Analisa indicadores operacionais agregados."),
                  (AGENTS["audit"], "Infraestrutura observável", "Interpreta apenas sinais técnicos disponíveis no contexto."),
                  (AGENTS["reports"], "Coordenação", "Organiza delegação seletiva e consolida respostas verificadas."),
              ]]
    return render(request, "ai_team/chat.html", {"active_tab": "ai_team", "agents": agents,
                                                   "provider_available": available})


@superuser_required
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
