from dashboard.services import ChartService, KpiService, ProductivityService


class AnalyticsService:
    """Compose the existing Analytics services into a minimized model context."""

    @classmethod
    def get_context(cls):
        kpi_result = KpiService.obter_kpis_completos(periodo="7d")
        kpis = kpi_result.get("kpis", {})
        productivity = ProductivityService.obter_relatorio_produtividade(periodo="7d")
        charts = ChartService.obter_graficos_dashboard(periodo="7d")
        hours = charts.get("horarios_movimento", {})
        hour_labels = hours.get("labels", [])
        hour_datasets = hours.get("datasets", [])
        hour_values = hour_datasets[0].get("data", []) if hour_datasets else []

        def value(group, key):
            item = kpis.get(group, {})
            return item.get(key) if isinstance(item, dict) else None

        return {
            "periodo": kpi_result.get("periodo_rotulo", "Últimos 7 dias"),
            "fonte": "Serviços Analytics existentes: KPIs e produtividade agregada",
            "metricas": {
                "senhas_emitidas": value("senhas_emitidas", "total"),
                "atendimentos_concluidos": value("atendimentos_realizados", "total"),
                "variacao_senhas_emitidas": value("senhas_emitidas", "variacao"),
                "variacao_atendimentos_concluidos": value("atendimentos_realizados", "variacao"),
                "em_andamento_snapshot": value("em_andamento", "total"),
                "aguardando_snapshot": value("aguardando_espera", "total"),
                "tempo_medio_aproximado": value("tempo_medio", "formatado"),
                "produtividade_total_concluida": productivity.get("total_atendimentos"),
                "media_diaria_concluida": productivity.get("media_diaria"),
                "distribuicao_por_guiche": [
                    {"guiche": row.get("guiche_id"), "total_atendimentos": row.get("total"), "percentual_total": row.get("percentual_total")}
                    for row in productivity.get("guiches", [])
                ],
                "atendimentos_por_hora": [
                    {"faixa": label, "total": total}
                    for label, total in zip(hour_labels, hour_values)
                ],
            },
            "limitacoes": [
                "Snapshots da fila representam o momento da consulta.",
                "O tempo médio é aproximado pois o início não tem data associada.",
                "O contexto exclui nomes, identificadores e registros individuais.",
                "Tendências são comparáveis somente quando há base anterior disponível.",
            ],
        }
