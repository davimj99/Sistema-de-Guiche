from dashboard.services import KpiService, ProductivityService


def build_analytics_context():
    """Return aggregate, allowlisted indicators; exclude names and record-level data."""
    kpi_result = KpiService.obter_kpis_completos(periodo="7d")
    kpis = kpi_result.get("kpis", {})
    productivity = ProductivityService.obter_relatorio_produtividade(periodo="7d")

    def value(group, key):
        item = kpis.get(group, {})
        return item.get(key) if isinstance(item, dict) else None

    return {
        "periodo": kpi_result.get("periodo_rotulo", "Últimos 7 dias"),
        "fonte": "Serviços analíticos do Dashboard (Senha, Atendimento e telemetria agregada)",
        "metricas": {
            "senhas_emitidas": value("senhas_emitidas", "total"),
            "atendimentos_concluidos": value("atendimentos_realizados", "total"),
            "em_andamento_snapshot": value("em_andamento", "total"),
            "aguardando_snapshot": value("aguardando_espera", "total"),
            "tempo_medio_aproximado": value("tempo_medio", "formatado"),
            "produtividade_total_concluida": productivity.get("total_atendimentos"),
            "media_diaria_concluida": productivity.get("media_diaria"),
        },
        "limitacoes": [
            "Snapshots de fila e atendimentos em andamento representam o momento da consulta.",
            "O tempo médio é aproximado porque o início do atendimento não guarda a data.",
            "Não há indicador confirmado de cancelamentos no modelo atual.",
            "Este contexto contém agregados, sem nomes de alunos ou atendentes.",
        ],
    }
