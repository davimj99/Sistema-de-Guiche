import logging

from django.http import JsonResponse

from atendimentos.models import Atendimento
from dashboard.permissions import admin_api_required
from dashboard.services import (
    ApiMonitoringService,
    ChartService,
    KpiService,
    ProductivityService,
)
from dashboard.services.request_filters import (
    validar_filtros_atendimento,
    validar_filtros_monitoramento,
)
from filas.models import Senha

logger = logging.getLogger(__name__)


def _erro_validacao(exc):
    return JsonResponse({"status": "erro", "mensagem": str(exc)}, status=400)


@admin_api_required
def kpis_api(request):
    try:
        dados = KpiService.obter_kpis_completos(
            **validar_filtros_atendimento(request.GET, incluir_status=True)
        )
    except ValueError as exc:
        return _erro_validacao(exc)
    except Exception:
        logger.exception("Falha ao gerar KPIs do Dashboard")
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível gerar os indicadores."}, status=500)
    return JsonResponse({"status": "sucesso", "dados": dados})


@admin_api_required
def charts_api(request):
    try:
        dados = ChartService.obter_graficos_dashboard(
            **validar_filtros_atendimento(request.GET)
        )
    except ValueError as exc:
        return _erro_validacao(exc)
    except Exception:
        logger.exception("Falha ao gerar gráficos do Dashboard")
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível gerar os gráficos."}, status=500)
    return JsonResponse({"status": "sucesso", "dados": dados})


@admin_api_required
def productivity_api(request):
    try:
        dados = ProductivityService.obter_relatorio_produtividade(
            **validar_filtros_atendimento(request.GET)
        )
    except ValueError as exc:
        return _erro_validacao(exc)
    except Exception:
        logger.exception("Falha ao gerar produtividade do Dashboard")
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível gerar o relatório."}, status=500)
    return JsonResponse({"status": "sucesso", "dados": dados})


@admin_api_required
def api_monitoring_api(request):
    try:
        dados = ApiMonitoringService.obter_metricas_api(
            **validar_filtros_monitoramento(request.GET)
        )
    except ValueError as exc:
        return _erro_validacao(exc)
    except Exception:
        logger.exception("Falha ao gerar monitoramento da API")
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível gerar as métricas de API."}, status=500)
    return JsonResponse({"status": "sucesso", "dados": dados})


@admin_api_required
def live_status_api(request):
    """Snapshot agregado da fila para o polling leve do Dashboard."""
    try:
        espera_total = Senha.objects.filter(status="espera").count()
        chamando_total = Senha.objects.filter(status="chamando").count()
        atendimento_total = Senha.objects.filter(status="atendimento").count()
        atendimentos_em_andamento = Atendimento.objects.filter(fim__isnull=True).count()
    except Exception:
        logger.exception("Falha ao consultar status ao vivo do Dashboard")
        return JsonResponse({"status": "erro", "mensagem": "Não foi possível consultar o status da fila."}, status=500)
    return JsonResponse({
        "status": "sucesso",
        "ao_vivo": {
            "aguardando_espera": espera_total,
            "chamando": chamando_total,
            "em_atendimento": max(atendimento_total, atendimentos_em_andamento),
        },
        "escopo": "global",
        "descricao": "Snapshot global da fila, independente dos filtros históricos.",
    })
