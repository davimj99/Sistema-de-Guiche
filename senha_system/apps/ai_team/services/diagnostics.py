from dashboard.services import ApiMonitoringService


class DiagnosticsService:
    """Provide aggregated HTTP failure signals; never expose raw records or IPs."""

    @classmethod
    def get_context(cls):
        metrics = ApiMonitoringService.obter_metricas_api(periodo="7d")
        distribution = metrics.get("distribuicao_status", {})
        return {
            "periodo": metrics.get("periodo", "Últimos 7 dias"),
            "fonte": "Agregados do monitoramento HTTP do Dashboard",
            "falhas_observadas": {
                "total_4xx": distribution.get("4xx", 0),
                "total_5xx": distribution.get("5xx", 0),
                "latencia_media_ms": metrics.get("tempo_medio_ms"),
                "total_requisicoes": metrics.get("total_requisicoes", 0),
            },
            "disponibilidade_detalhe": "O sistema registra status HTTP, endpoint, método e latência; não persiste stack traces ou mensagens de exceção.",
            "restricoes": [
                "Nenhum log bruto, IP, credencial ou dado pessoal é enviado ao modelo.",
                "Causas são hipóteses para investigação humana, não confirmação técnica.",
                "O agente não executa comandos nem altera o sistema.",
            ],
        }
