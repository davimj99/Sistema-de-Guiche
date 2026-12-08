from .base import BaseAgent


class MonitoringAgent(BaseAgent):
    key = "monitoring"
    label = "Agente de Monitoramento"
    specialty = "Filas e sinais operacionais"
    description = "Interpreta snapshots reais das filas, guichês cadastrados e métricas HTTP agregadas."
    system_prompt = (
        "Analise os sinais atuais de filas, guichês e API fornecidos pelo serviço Django. "
        "Diferencie snapshots de histórico. Aponte situações que merecem atenção com base em números presentes. "
        "Não invente indisponibilidade física de guichês nem dados que não foram fornecidos."
    )
