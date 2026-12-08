from django.utils import timezone
from datetime import timedelta

from accounts.models import Guiche
from atendimentos.models import Atendimento
from dashboard.services import ApiMonitoringService
from filas.models import Senha


class MonitoringService:
    """Build current queue and API signals from existing system records."""

    @classmethod
    def get_context(cls):
        now = timezone.now()
        queue = {
            "aguardando": Senha.objects.filter(status="espera").count(),
            "chamando": Senha.objects.filter(status__in=("chamando", "chamando_novamente")).count(),
            "em_atendimento": max(
                Senha.objects.filter(status="atendimento").count(),
                Atendimento.objects.filter(fim__isnull=True).count(),
            ),
            "esperando_mais_de_15_minutos": Senha.objects.filter(
                status="espera", criada_em__lt=now - timedelta(minutes=15)
            ).count(),
        }
        api = ApiMonitoringService.obter_metricas_api(periodo="hoje")
        return {
            "periodo": api.get("periodo", "Últimas 24 horas"),
            "fila_snapshot_global": queue,
            "guiches_cadastrados_ativos": Guiche.objects.filter(ativo=True).count(),
            "requisicoes_api": {
                "total": api.get("total_requisicoes"),
                "erros": api.get("erros"),
                "respostas_5xx": api.get("distribuicao_status", {}).get("5xx"),
                "latencia_media_ms": api.get("tempo_medio_ms"),
            },
            "observacoes": [
                "O status ativo do cadastro de guichês não confirma disponibilidade física do posto.",
                "A fila é um snapshot global e não representa histórico por guichê.",
                "Não são enviados nomes, IPs ou registros individuais ao modelo.",
            ],
        }
