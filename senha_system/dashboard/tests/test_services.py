import datetime
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import User

from accounts.models import Guiche
from filas.models import Senha, Historico
from atendimentos.models import Atendimento
from dashboard.models import ApiRequestLog
from dashboard.services import (
    calcular_intervalo_filtro,
    calcular_variacao_percentual,
    KpiService,
    ChartService,
    ProductivityService,
    ApiMonitoringService,
)


class DashboardServicesTestCase(TestCase):
    """
    Testes automatizados para os serviços de métricas, KPIs, gráficos e monitoramento do Dashboard.
    """

    def setUp(self):
        # Usuário Staff
        self.user_staff = User.objects.create_user(
            username="gestor_iscon",
            password="password123",
            is_staff=True
        )

        # Guichês
        self.guiche_1 = Guiche.objects.create(nome="Guichê 01", ativo=True)
        self.guiche_2 = Guiche.objects.create(nome="Guichê 02", ativo=True)
        self.guiche_inativo = Guiche.objects.create(nome="Guichê 03", ativo=False)

        hoje = timezone.localtime()

        # Criação de Senhas
        self.senha_1 = Senha.objects.create(
            prefixo="A", numero=1, tipo="normal", status="finalizado", guiche=self.guiche_1
        )
        self.senha_2 = Senha.objects.create(
            prefixo="P", numero=1, tipo="preferencial", status="atendimento", guiche=self.guiche_2
        )
        self.senha_3 = Senha.objects.create(
            prefixo="A", numero=2, tipo="normal", status="espera"
        )

        # Criação de Atendimentos
        hora_inicio = datetime.time(10, 0, 0)
        dt_fim = hoje.replace(hour=10, minute=15, second=0, microsecond=0)

        self.atendimento_1 = Atendimento.objects.create(
            senha=self.senha_1,
            guiche=self.guiche_1.id,
            atendente="Rafael",
            aluno="Aluno Teste A",
            tipo="matricula",
            inicio=hora_inicio,
            fim=dt_fim
        )

        self.atendimento_2 = Atendimento.objects.create(
            senha=self.senha_2,
            guiche=self.guiche_2.id,
            atendente="Alessandra",
            aluno="Aluno Teste B",
            tipo="financeiro",
            inicio=hora_inicio,
            fim=None  # Em andamento
        )

        # Logs de API
        ApiRequestLog.objects.create(
            endpoint="/api/v1/painel/",
            metodo="GET",
            status_code=200,
            tempo_resposta_ms=12.5,
            ip_origem="127.0.0.1"
        )
        ApiRequestLog.objects.create(
            endpoint="/api/v1/senhas/emitir/",
            metodo="POST",
            status_code=201,
            tempo_resposta_ms=25.0,
            ip_origem="127.0.0.1"
        )
        ApiRequestLog.objects.create(
            endpoint="/api/v1/guiches/999/",
            metodo="GET",
            status_code=404,
            tempo_resposta_ms=8.0,
            ip_origem="127.0.0.1"
        )

    def test_calcular_intervalo_filtro(self):
        """Valida se o cálculo de períodos (hoje, 7d, 30d, etc.) retorna limites corretos."""
        inicio, fim, ini_ant, fim_ant, rotulo = calcular_intervalo_filtro("hoje")
        self.assertEqual(rotulo, "Hoje")
        self.assertLess(inicio, fim)
        self.assertLess(ini_ant, fim_ant)

        inicio_7d, fim_7d, _, _, rotulo_7d = calcular_intervalo_filtro("7d")
        self.assertEqual(rotulo_7d, "Últimos 7 dias")
        self.assertEqual((fim_7d.date() - inicio_7d.date()).days, 6)

        inicio_90, fim_90, _, _, rotulo_90 = calcular_intervalo_filtro("90d")
        self.assertEqual(rotulo_90, "Últimos 90 dias")
        self.assertEqual((fim_90.date() - inicio_90.date()).days, 89)

    def test_intervalo_personalizado_valida_datas(self):
        with self.assertRaises(ValueError):
            calcular_intervalo_filtro("personalizado", "2026-03-02", "2026-03-01")
        with self.assertRaises(ValueError):
            calcular_intervalo_filtro("personalizado", "", "2026-03-01")
        with self.assertRaises(ValueError):
            calcular_intervalo_filtro("personalizado", "2024-01-01", "2026-01-01")

    def test_kpis_gerenciais_coerentes_sem_dados(self):
        # O setUp cria dados com timestamp atual. Use um período fixo e anterior
        # à existência de qualquer fixture para validar uma janela realmente vazia.
        dados = KpiService.obter_kpis_completos(
            periodo="personalizado",
            data_inicio="2000-01-01",
            data_fim="2000-01-01",
        )["kpis"]
        self.assertEqual(dados['total_atendimentos']['total'], 0)
        self.assertEqual(dados['atendimentos_concluidos']['total'], 0)
        self.assertEqual(dados['media_diaria']['valor'], 0)
        self.assertEqual(dados['taxa_conclusao']['percentual'], 0)

    def test_calcular_variacao_percentual(self):
        """Valida o cálculo de tendência e percentual."""
        var_alta = calcular_variacao_percentual(20, 10)
        self.assertEqual(var_alta["tendencia"], "alta")
        self.assertEqual(var_alta["percentual"], 100.0)

        var_baixa = calcular_variacao_percentual(5, 10)
        self.assertEqual(var_baixa["tendencia"], "baixa")
        self.assertEqual(var_baixa["percentual"], -50.0)

        var_zero = calcular_variacao_percentual(0, 0)
        self.assertEqual(var_zero["percentual"], 0.0)
        self.assertEqual(var_zero["tendencia"], "neutro")

        sem_base = calcular_variacao_percentual(5, 0)
        self.assertIsNone(sem_base["percentual"])
        self.assertIn("Sem comparação", sem_base["texto"])

    def test_kpi_service_valores(self):
        """Valida o cálculo consolidado de todos os KPIs operacionais."""
        dados = KpiService.obter_kpis_completos(periodo="hoje")
        kpis = dados["kpis"]

        # Senhas
        self.assertEqual(kpis["senhas_emitidas"]["total"], 3)
        # Atendimentos finalizados
        self.assertEqual(kpis["atendimentos_realizados"]["total"], 1)
        # Em andamento
        self.assertGreaterEqual(kpis["em_andamento"]["total"], 1)
        # Aguardando
        self.assertEqual(kpis["aguardando_espera"]["total"], 1)
        # Canceladas
        self.assertIsNone(kpis["senhas_canceladas"]["total"])
        # Requisições API
        self.assertEqual(kpis["requisicoes_api"]["total"], 3)
        # Guichês
        self.assertEqual(kpis["guiches_ativos"]["total"], 2)
        self.assertEqual(kpis["guiches_ativos"]["total_geral"], 3)
        # Atendentes
        self.assertEqual(kpis["atendentes_ativos"]["total"], 1)
        # Tempo Médio (15 minutos = 900s)
        self.assertEqual(kpis["tempo_medio"]["minutos"], 15.0)
        self.assertEqual(kpis["tempo_medio"]["formatado"], "15m 00s")

    def test_chart_service_estruturas(self):
        """Valida se o serviço de gráficos retorna estruturas válidas para Chart.js."""
        dados = ChartService.obter_graficos_dashboard(periodo="7d")
        
        self.assertIn("serie_temporal_comparativa", dados)
        self.assertIn("distribuicao_tipo", dados)
        self.assertIn("distribuicao_guiche", dados)
        self.assertIn("distribuicao_atendente", dados)
        self.assertIn("horarios_movimento", dados)

        # Checa datasets
        comp = dados["serie_temporal_comparativa"]
        self.assertEqual(len(comp["datasets"]), 2)
        self.assertIn("labels", comp)

        tipo = dados["distribuicao_tipo"]
        self.assertIn("Matrícula", tipo["labels"])

    def test_series_temporais_contam_apenas_atendimentos_concluidos(self):
        hoje = timezone.localtime()
        concluido = Atendimento.objects.create(
            senha=self.senha_1, guiche=self.guiche_1.id, tipo="matricula",
            inicio=datetime.time(9, 0), fim=hoje,
        )
        dados = ChartService.obter_graficos_dashboard(periodo="7d")

        diario = dados["atendimentos_por_dia"]
        self.assertEqual(len(diario["labels"]), len(diario["datasets"][0]["data"]))
        self.assertEqual(sum(diario["datasets"][0]["data"]), 2)
        self.assertEqual(sum(dados["atendimentos_por_semana"]["datasets"][0]["data"]), 2)
        self.assertEqual(sum(dados["atendimentos_por_mes"]["datasets"][0]["data"]), 2)
        self.assertTrue(concluido.fim)

    def test_series_temporais_representam_periodo_vazio(self):
        Atendimento.objects.all().delete()
        dados = ChartService.obter_graficos_dashboard(periodo="hoje")
        self.assertEqual(dados["atendimentos_por_dia"]["datasets"][0]["data"], [0])
        self.assertEqual(dados["atendimentos_por_semana"]["datasets"][0]["data"], [0])
        self.assertEqual(dados["atendimentos_por_mes"]["datasets"][0]["data"], [0])

    def test_productivity_service(self):
        """Valida a consolidação de produtividade por atendente e guichê."""
        relatorio = ProductivityService.obter_relatorio_produtividade(periodo="hoje")

        self.assertEqual(relatorio["total_atendimentos"], 1)
        self.assertIn("guiches", relatorio)
        self.assertIn("atendentes", relatorio)

        # Guichê 01 deve liderar com 1 atendimento
        g1 = next((g for g in relatorio["guiches"] if g["guiche_id"] == self.guiche_1.id), None)
        self.assertIsNotNone(g1)
        self.assertEqual(g1["total"], 1)
        self.assertEqual(g1["percentual_total"], 100.0)

        # Atendente Rafael deve ter 1 atendimento
        at_rafael = next((a for a in relatorio["atendentes"] if a["nome"] == "Rafael"), None)
        self.assertIsNotNone(at_rafael)
        self.assertEqual(at_rafael["total"], 1)

        financeiro = ProductivityService.obter_relatorio_produtividade(
            periodo="hoje", tipo_atendimento="financeiro"
        )
        self.assertEqual(financeiro["total_atendimentos"], 0)

    def test_productivity_guiches_uses_only_active_registered_ids(self):
        """IDs soltos e IDs de guichês inativos não viram linhas da tabela."""
        guiche_sem_atendimentos = Guiche.objects.create(
            nome="Guichê 04", ativo=True
        )

        # O model Atendimento mantém o ID do guichê em IntegerField, então
        # dados legados podem não ter correspondência com o cadastro oficial.
        senha_sem_guiche = Senha.objects.create(
            prefixo="L", numero=99, status="finalizado", guiche=None
        )
        for identificador in (999, -4, self.guiche_inativo.id):
            Atendimento.objects.create(
                senha=senha_sem_guiche,
                guiche=identificador,
                tipo="matricula",
                fim=timezone.localtime(),
            )

        relatorio = ProductivityService.obter_relatorio_produtividade(periodo="hoje")
        por_id = {item["guiche_id"]: item for item in relatorio["guiches"]}

        self.assertEqual(set(por_id), {self.guiche_1.id, self.guiche_2.id, guiche_sem_atendimentos.id})
        self.assertEqual(por_id[self.guiche_1.id]["total"], 1)
        self.assertEqual(por_id[self.guiche_2.id]["total"], 0)
        self.assertEqual(por_id[guiche_sem_atendimentos.id]["total"], 0)
        self.assertNotIn(self.guiche_inativo.id, por_id)
        self.assertNotIn(999, por_id)
        self.assertNotIn(-4, por_id)

    def test_productivity_recovers_invalid_legacy_guiche_from_related_ticket(self):
        Atendimento.objects.create(
            senha=self.senha_1, guiche=999, atendente="Jane",
            tipo="matricula", inicio=datetime.time(10, 0),
            fim=timezone.localtime().replace(hour=10, minute=15, second=0, microsecond=0),
        )
        relatorio = ProductivityService.obter_relatorio_produtividade(
            periodo="hoje", guiche_id=self.guiche_1.id,
        )
        self.assertEqual(relatorio["total_atendimentos"], 2)
        guiche = next(g for g in relatorio["guiches"] if g["guiche_id"] == self.guiche_1.id)
        self.assertEqual(guiche["total"], 2)
        self.assertEqual(guiche["percentual_total"], 100.0)

    def test_productivity_respects_combined_filters_and_guiche_metrics(self):
        agora = timezone.localtime()
        # Duas linhas equivalentes permitem validar que os filtros se combinam
        # sobre a mesma consulta usada para calcular tabela, percentuais e tempos.
        for guiche, atendente, tipo, minutos in (
            (self.guiche_1, "Jane", "matricula", 15),
            (self.guiche_1, "Jane", "financeiro", 10),
            (self.guiche_2, "Alessandra", "matricula", 20),
        ):
            senha = Senha.objects.create(
                prefixo="T", numero=Atendimento.objects.count() + 10,
                status="finalizado", guiche=guiche,
            )
            fim = agora.replace(hour=11, minute=0, second=0, microsecond=0)
            Atendimento.objects.create(
                senha=senha, guiche=guiche.id, atendente=atendente, tipo=tipo,
                inicio=(fim - datetime.timedelta(minutes=minutos)).time(), fim=fim,
            )

        relatorio = ProductivityService.obter_relatorio_produtividade(
            periodo="hoje", guiche_id=self.guiche_1.id,
            atendente="Jane", tipo_atendimento="matricula",
        )
        self.assertEqual(relatorio["total_atendimentos"], 1)
        self.assertEqual(len(relatorio["guiches"]), 2)  # Ambos os cadastros ativos
        por_id = {item["guiche_id"]: item for item in relatorio["guiches"]}
        self.assertEqual(por_id[self.guiche_1.id]["total"], 1)
        self.assertEqual(por_id[self.guiche_1.id]["percentual_total"], 100.0)
        self.assertEqual(por_id[self.guiche_1.id]["tempo_medio"], "15m 00s")
        self.assertEqual(por_id[self.guiche_2.id]["total"], 0)
        self.assertEqual(
            [item["nome"] for item in relatorio["atendentes"]], ["Jane"]
        )

    def test_productivity_groups_durations_and_services_with_fixed_query_count(self):
        agora = timezone.localtime()
        for idx, nome in enumerate(("Jane", "Nome legado A", "Nome legado B")):
            senha = Senha.objects.create(
                prefixo="Q", numero=idx + 1, status="finalizado", guiche=self.guiche_1
            )
            fim = agora.replace(hour=11, minute=0, second=0, microsecond=0)
            for tipo, minutos in (("matricula", 15), ("financeiro", 10)):
                Atendimento.objects.create(
                    senha=senha, guiche=self.guiche_1.id, atendente=nome,
                    tipo=tipo,
                    inicio=(fim - datetime.timedelta(minutes=minutos)).time(), fim=fim,
                )

        nomes = ("Jane", "Nome legado A", "Nome legado B")
        qs_atual = Atendimento.objects.filter(
            fim__date=agora.date(), atendente__in=nomes
        )
        qs_anterior = Atendimento.objects.filter(atendente="Sem movimento")
        total_atual = qs_atual.count()
        with self.assertNumQueries(4):
            dados = ProductivityService._calcular_produtividade_atendentes(
                qs_atual, qs_anterior, total_atual
            )

        por_nome = {item["nome"]: item for item in dados}
        self.assertEqual(set(por_nome), {"Jane", "Nome legado A", "Nome legado B"})
        self.assertEqual(por_nome["Jane"]["total"], 2)
        self.assertEqual(por_nome["Jane"]["tempo_medio"], "12m 30s")
        self.assertEqual(por_nome["Jane"]["top_servicos"], "Matricula, Financeiro")

    def test_tempo_medio_por_grupo_retorna_nd_para_grupo_sem_amostras_validas(self):
        agora = timezone.localtime()
        senha = Senha.objects.create(prefixo="N", numero=77, status="finalizado")
        Atendimento.objects.create(
            senha=senha, atendente="Sem amostra", tipo="matricula",
            inicio=datetime.time(3, 0), fim=agora.replace(hour=9, minute=0),
        )
        grupos = KpiService.calcular_tempos_medios_por_grupo(
            Atendimento.objects.filter(atendente="Sem amostra"), "atendente"
        )
        self.assertEqual(grupos["Sem amostra"]["formatado"], "N/D")
        self.assertIsNone(grupos["Sem amostra"]["minutos"])

    def test_api_monitoring_service(self):
        """Valida o cálculo de métricas de telemetria da API REST."""
        metricas = ApiMonitoringService.obter_metricas_api(periodo="hoje")

        self.assertEqual(metricas["total_requisicoes"], 3)
        self.assertEqual(metricas["sucessos"], 2)
        self.assertEqual(metricas["erros"], 1)
        self.assertAlmostEqual(metricas["taxa_sucesso"], 66.7, places=1)
        self.assertAlmostEqual(metricas["tempo_medio_ms"], (12.5 + 25.0 + 8.0) / 3, places=1)

        # Status HTTP
        self.assertEqual(metricas["distribuicao_status"]["2xx"], 2)
        self.assertEqual(metricas["distribuicao_status"]["4xx"], 1)
        self.assertEqual(metricas["distribuicao_status"]["5xx"], 0)
        self.assertEqual(len(metricas["grafico_horas"]["datasets"][0]["data"]), 24)
        self.assertEqual(sum(metricas["grafico_dias"]["datasets"][0]["data"]), 3)
        endpoint = next(item for item in metricas["top_endpoints"] if item["endpoint"] == "/api/v1/painel/")
        self.assertEqual(endpoint["total"], 1)
        self.assertEqual(endpoint["media_ms"], 12.5)

    def test_api_monitoring_empty_period_returns_zero_series(self):
        metricas = ApiMonitoringService.obter_metricas_api(
            periodo="personalizado", data_inicio="2000-01-01", data_fim="2000-01-02"
        )
        self.assertEqual(metricas["total_requisicoes"], 0)
        self.assertEqual(sum(metricas["grafico_dias"]["datasets"][0]["data"]), 0)
        self.assertEqual(metricas["grafico_horas"]["datasets"][0]["data"], [0] * 24)
        self.assertEqual(metricas["top_endpoints"], [])

    def test_cenario_sem_dados(self):
        """Garante resiliência e ausência de divisões por zero quando o banco estiver vazio."""
        Atendimento.objects.all().delete()
        Senha.objects.all().delete()
        ApiRequestLog.objects.all().delete()

        kpis = KpiService.obter_kpis_completos(
            periodo="personalizado",
            data_inicio="2000-01-01",
            data_fim="2000-01-01",
        )["kpis"]
        self.assertEqual(kpis["senhas_emitidas"]["total"], 0)
        self.assertEqual(kpis["atendimentos_realizados"]["total"], 0)
        self.assertIsNone(kpis["tempo_medio"]["minutos"])
        self.assertEqual(kpis["tempo_medio"]["formatado"], "N/D")
        self.assertEqual(kpis["requisicoes_api"]["total"], 0)

        charts = ChartService.obter_graficos_dashboard(periodo="hoje")
        self.assertIsInstance(charts["serie_temporal_comparativa"]["labels"], list)

        metricas = ApiMonitoringService.obter_metricas_api(periodo="hoje")
        self.assertEqual(metricas["total_requisicoes"], 0)
        self.assertEqual(metricas["taxa_sucesso"], 100.0)
