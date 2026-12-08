from django.test import TestCase, Client
from django.conf import settings
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from accounts.models import Guiche
from filas.models import Senha
from atendimentos.models import Atendimento
from dashboard.models import ApiRequestLog


class DashboardViewsTestCase(TestCase):
    """
    Testes de integração das Views HTML e endpoints JSON do Dashboard.
    Valida segurança, permissões e integridade das respostas.
    """

    def setUp(self):
        self.client = Client()

        # Usuário Comum (não staff)
        self.user_comum = User.objects.create_user(
            username="aluno_comum",
            password="password123",
            is_staff=False
        )

        # Usuário Staff (Gestor)
        self.user_staff = User.objects.create_user(
            username="gestor_iscon",
            password="password123",
            is_staff=True
        )

        self.guiche = Guiche.objects.create(nome="Guichê 01", ativo=True)
        self.senha = Senha.objects.create(prefixo="A", numero=1, tipo="normal", status="finalizado", guiche=self.guiche)
        self.atendimento = Atendimento.objects.create(
            senha=self.senha,
            guiche=self.guiche.id,
            atendente="Rafael",
            tipo="matricula",
        )

    def test_bloqueio_usuario_anonimo(self):
        """Usuário não autenticado deve ser redirecionado para a tela de login."""
        urls = [
            reverse('dashboard:index'),
            reverse('dashboard:atendimentos'),
            reverse('dashboard:produtividade'),
            reverse('dashboard:api_monitor'),
            reverse('dashboard:historico'),
        ]
        for u in urls:
            res = self.client.get(u)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/accounts/login/', res.url)

    def test_configuracao_cors_e_cookies_segura_no_perfil_atual(self):
        self.assertFalse(settings.CORS_ALLOW_CREDENTIALS)
        if not settings.DEBUG:
            self.assertFalse(settings.CORS_ALLOW_ALL_ORIGINS)
            self.assertTrue(settings.SESSION_COOKIE_SECURE)
            self.assertTrue(settings.CSRF_COOKIE_SECURE)

    def test_bloqueio_usuario_sem_permissao_staff(self):
        """Usuário autenticado sem perfil staff/superuser deve ter acesso negado/redirecionado."""
        self.client.login(username="aluno_comum", password="password123")
        res = self.client.get(reverse('dashboard:index'))
        self.assertEqual(res.status_code, 302)
        # Redireciona com mensagem de erro para a página inicial
        self.assertEqual(res.url, reverse('core:index'))

    def test_acesso_permitido_usuario_staff(self):
        """Usuário com perfil staff deve acessar todas as páginas HTML do Dashboard com HTTP 200."""
        self.client.login(username="gestor_iscon", password="password123")
        urls = [
            reverse('dashboard:index'),
            reverse('dashboard:atendimentos'),
            reverse('dashboard:produtividade'),
            reverse('dashboard:api_monitor'),
            reverse('dashboard:historico'),
        ]
        for u in urls:
            res = self.client.get(u)
            self.assertEqual(res.status_code, 200, f"Falha ao carregar {u}")
            self.assertContains(res, "ISCON GESTÃO")

        self.assertNotContains(self.client.get(reverse('dashboard:index')), "Swagger API")
        self.assertContains(self.client.get(reverse('dashboard:index')), 'id="dashboard-chart-data"')

    def test_pagina_atendimentos_publica_dados_json_e_tres_canvas(self):
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:atendimentos'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="dashboard-chart-data"')
        for canvas_id in (
            "chartAtendimentosDia",
            "chartAtendimentosSemana",
            "chartAtendimentosMes",
        ):
            self.assertContains(response, f'id="{canvas_id}"')

        chart_data = response.context["chart_data"]
        self.assertIn("labels", chart_data["atendimentos_por_dia"])
        self.assertIn("datasets", chart_data["atendimentos_por_semana"])
        self.assertIn("datasets", chart_data["atendimentos_por_mes"])

    def test_documentacao_dashboard_exibida_somente_para_superuser(self):
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:index'))
        self.assertNotContains(response, "Swagger API")

        root = User.objects.create_superuser(
            username="supervisor_root", password="RootPass123!", email="root@iscon.edu.br"
        )
        self.client.force_login(root)
        response = self.client.get(reverse('dashboard:index'))
        self.assertContains(response, "Swagger API")

    def test_historico_completo_inclui_atendimento_sem_fim(self):
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:historico'), {
            "tabela": "atendimentos", "periodo": "todos", "busca": "Rafael"
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['registros'].paginator.count, 1)
        self.assertContains(response, "Rafael")
        self.assertContains(response, "Em Andamento")

    def test_lista_de_atendentes_inclui_nome_historico_fora_das_choices(self):
        Atendimento.objects.create(
            senha=self.senha,
            atendente="Operador legado",
            tipo="matricula",
        )
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:index'))
        self.assertIn("Operador legado", response.context['lista_atendentes'])

    def test_endpoints_api_json_staff(self):
        """Endpoints assíncronos JSON devem retornar HTTP 200 e payload estruturado para staff."""
        self.client.login(username="gestor_iscon", password="password123")
        Atendimento.objects.create(
            senha=self.senha,
            guiche=self.guiche.id,
            atendente="Rafael",
            tipo="matricula",
            fim=timezone.now(),
        )

        # KPIs API
        res_kpis = self.client.get(reverse('dashboard:api_kpis'))
        self.assertEqual(res_kpis.status_code, 200)
        data_kpis = res_kpis.json()
        self.assertEqual(data_kpis["status"], "sucesso")
        self.assertIn("kpis", data_kpis["dados"])
        self.assertEqual(
            data_kpis["dados"]["kpis"]["aguardando_espera"]["escopo"], "global"
        )
        self.assertEqual(
            data_kpis["dados"]["kpis"]["em_andamento"]["escopo"], "global"
        )

        # Charts API
        res_charts = self.client.get(reverse('dashboard:api_charts'))
        self.assertEqual(res_charts.status_code, 200)
        data_charts = res_charts.json()
        self.assertEqual(data_charts["status"], "sucesso")
        for key in ("atendimentos_por_dia", "atendimentos_por_semana", "atendimentos_por_mes"):
            self.assertIn(key, data_charts["dados"])
            self.assertIn("labels", data_charts["dados"][key])
            self.assertIn("datasets", data_charts["dados"][key])

        # Productivity API
        res_prod = self.client.get(reverse('dashboard:api_productivity'))
        self.assertEqual(res_prod.status_code, 200)
        data_prod = res_prod.json()
        self.assertEqual(data_prod["status"], "sucesso")
        self.assertIn("guiches", data_prod["dados"])
        self.assertIn("atendentes", data_prod["dados"])
        guiche_data = next(
            item for item in data_prod["dados"]["guiches"]
            if item["guiche_id"] == self.guiche.id
        )
        self.assertEqual(guiche_data["total"], 1)
        self.assertEqual(guiche_data["percentual_total"], 100.0)

        filtrada = self.client.get(reverse('dashboard:api_productivity'), {
            "periodo": "hoje", "guiche_id": self.guiche.id,
            "atendente": "Rafael", "tipo_atendimento": "matricula",
        })
        self.assertEqual(filtrada.status_code, 200)
        self.assertEqual(filtrada.json()["dados"]["total_atendimentos"], 1)

        periodo_invalido = self.client.get(reverse('dashboard:api_productivity'), {
            "periodo": "personalizado", "data_inicio": "2026-03-02",
            "data_fim": "2026-03-01",
        })
        self.assertEqual(periodo_invalido.status_code, 400)
        self.assertEqual(periodo_invalido.json()["status"], "erro")

        guiche_invalido = self.client.get(reverse('dashboard:api_productivity'), {
            "guiche_id": "abc",
        })
        self.assertEqual(guiche_invalido.status_code, 400)

        # Live Status API
        res_live = self.client.get(reverse('dashboard:api_live_status'))
        self.assertEqual(res_live.status_code, 200)
        data_live = res_live.json()
        self.assertIn("ao_vivo", data_live)
        self.assertEqual(data_live["escopo"], "global")

    def test_endpoints_api_json_bloqueio_anonimo(self):
        """Endpoints assíncronos JSON devem rejeitar anônimos com HTTP 401."""
        endpoints = (
            'api_kpis', 'api_charts', 'api_productivity',
            'api_monitoring', 'api_live_status',
        )
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                res = self.client.get(reverse(f'dashboard:{endpoint}'))
                self.assertEqual(res.status_code, 401)
                self.assertEqual(res.json()["codigo"], 401)

    def test_api_rejeita_metodos_alem_de_get_com_json_405(self):
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.post(reverse('dashboard:api_kpis'))
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()['codigo'], 405)
        self.assertEqual(response['Allow'], 'GET')

    def test_api_monitoramento_json_e_dashboard_serializam_datasets(self):
        ApiRequestLog.objects.create(
            endpoint="/api/v1/filas/", metodo="GET", status_code=200,
            tempo_resposta_ms=4.5,
        )
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:api_monitoring'), {'periodo': 'hoje'})
        self.assertEqual(response.status_code, 200)
        dados = response.json()['dados']
        self.assertEqual(dados['total_requisicoes'], 1)
        self.assertEqual(sum(dados['grafico_dias']['datasets'][0]['data']), 1)
        self.assertEqual(len(dados['grafico_horas']['datasets'][0]['data']), 24)

        page = self.client.get(reverse('dashboard:api_monitor'), {'periodo': 'hoje'})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'api-chart-days-data')
        self.assertContains(page, 'Requisi')

    def test_charts_api_bloqueia_usuario_sem_permissao(self):
        self.client.login(username="aluno_comum", password="password123")
        endpoints = (
            'api_kpis', 'api_charts', 'api_productivity',
            'api_monitoring', 'api_live_status',
        )
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(reverse(f'dashboard:{endpoint}'))
                self.assertEqual(response.status_code, 403)

    def test_api_rejeita_intervalo_personalizado_invalido(self):
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:api_charts'), {
            'periodo': 'personalizado', 'data_inicio': '2026-03-02', 'data_fim': '2026-03-01'
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['status'], 'erro')

    def test_api_rejeita_filtros_fora_da_allowlist(self):
        self.client.login(username="gestor_iscon", password="password123")
        casos = (
            (reverse('dashboard:api_kpis'), {'periodo': 'todos'}),
            (reverse('dashboard:api_charts'), {'guiche_id': '0'}),
            (reverse('dashboard:api_productivity'), {'tipo_atendimento': 'inventado'}),
            (reverse('dashboard:api_kpis'), {'status_senha': 'cancelado'}),
            (reverse('dashboard:api_monitoring'), {'metodo': 'TRACE'}),
        )
        for url, params in casos:
            with self.subTest(url=url, params=params):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['status'], 'erro')

    def test_monitoramento_api_nao_expoe_ip(self):
        ApiRequestLog.objects.create(
            endpoint="/api/v1/filas/", metodo="GET", status_code=200,
            tempo_resposta_ms=4.5, ip_origem="192.0.2.8",
        )
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(reverse('dashboard:api_monitoring'), {'periodo': 'hoje'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('ip_origem', response.json()['dados']['ultimas_requisicoes'][0])

    def test_historico_api_nao_renderiza_ip_de_registro_legado(self):
        ApiRequestLog.objects.create(
            endpoint="/api/v1/filas/", metodo="GET", status_code=200,
            tempo_resposta_ms=4.5, ip_origem="192.0.2.8",
        )
        self.client.login(username="gestor_iscon", password="password123")
        response = self.client.get(
            reverse('dashboard:historico'), {'tabela': 'requisicoes_api'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "192.0.2.8")
        self.assertNotContains(response, "IP Origem")

    def test_tabela_historico_filtros_e_busca(self):
        """Valida que a página de histórico responde a filtros e buscas."""
        self.client.login(username="gestor_iscon", password="password123")

        # Busca por Rafael
        res = self.client.get(reverse('dashboard:historico') + "?tabela=atendimentos&busca=Rafael")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Rafael")

        # Aba de Senhas
        res_senhas = self.client.get(reverse('dashboard:historico') + "?tabela=senhas")
        self.assertEqual(res_senhas.status_code, 200)
        self.assertContains(res_senhas, "A1")
