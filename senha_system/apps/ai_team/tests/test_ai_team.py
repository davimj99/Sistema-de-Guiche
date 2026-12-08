import json
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.urls import reverse

from apps.ai_team.agents.registry import register_default_agents
from apps.ai_team.orchestration import OrchestrationError, orchestrate, select_agent
from apps.ai_team.providers import ProviderUnavailable
from apps.ai_team.providers.ollama import OllamaProvider


class AgentRegistryTests(TestCase):
    def test_three_agents_register_idempotently_without_provider_access(self):
        with patch("apps.ai_team.providers.ollama.urlopen") as ollama_request:
            first = register_default_agents()
            second = register_default_agents()
        self.assertEqual(set(first), {"analytics", "monitoring", "diagnostics"})
        self.assertIs(first["analytics"], second["analytics"])
        ollama_request.assert_not_called()

    def test_routes_questions_to_specialized_agents(self):
        self.assertEqual(select_agent("Como foi a produtividade no período? ").key, "analytics")
        self.assertEqual(select_agent("Quantas senhas estão aguardando na fila agora?").key, "monitoring")
        self.assertEqual(select_agent("Quais erros aparecem nos logs? ").key, "diagnostics")

    @patch("apps.ai_team.orchestration.get_provider", side_effect=ProviderUnavailable("Ollama offline"))
    @patch("apps.ai_team.orchestration.AnalyticsService.get_context")
    def test_unavailable_provider_does_not_query_context_or_fake_answer(self, context, _provider):
        with self.assertRaises(OrchestrationError):
            orchestrate("Resumo dos atendimentos")
        context.assert_not_called()

    @patch("apps.ai_team.orchestration.AnalyticsService.get_context", return_value={"periodo": "7 dias", "fonte": "Analytics", "metricas": {}})
    @patch("apps.ai_team.orchestration.get_provider")
    def test_orchestration_uses_agent_context_and_returns_events(self, provider_factory, _context):
        provider_factory.return_value.generate.return_value = "Resposta verificada"
        result = orchestrate("Como foi a produtividade no período?")
        self.assertEqual(result["agent"], "analytics")
        self.assertEqual(result["answer"], "Resposta verificada")
        self.assertEqual([event["state"] for event in result["events"]], ["analisando", "processando", "concluido"])

    @patch("apps.ai_team.orchestration.get_provider", side_effect=ProviderUnavailable("timeout"))
    def test_timeout_is_not_returned_as_a_fake_answer(self, _provider):
        with self.assertRaises(OrchestrationError):
            orchestrate("Resumo")


class OllamaProviderTests(TestCase):
    @override_settings(AI_TEAM_OLLAMA_URL="http://127.0.0.1:11434", AI_TEAM_OLLAMA_MODEL="qwen3:0.6b", AI_TEAM_OLLAMA_CONTEXT_TOKENS=2048, AI_TEAM_LLM_TIMEOUT_SECONDS=2)
    @patch("apps.ai_team.providers.ollama.urlopen")
    def test_model_check_and_generation_hide_thinking(self, urlopen):
        provider = OllamaProvider()
        urlopen.return_value.__enter__.return_value.read.side_effect = [
            b'{"models":[{"name":"qwen3:0.6b"}]}', b'{"thinking":"segredo interno","response":"Resposta real"}'
        ]
        self.assertTrue(provider.check_available())
        answer = provider.generate(system_prompt="Prompt", question="Oi", context={"total": 2})
        self.assertEqual(answer, "Resposta real")
        self.assertNotIn("segredo interno", answer)
        request, options = urlopen.call_args_list[1].args[0], urlopen.call_args_list[1].kwargs
        self.assertEqual(options["timeout"], 2)
        self.assertIn(b'"num_ctx": 2048', request.data)

    @patch("apps.ai_team.providers.ollama.urlopen")
    def test_missing_model_is_reported_by_availability(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"models":[{"name":"other:latest"}]}'
        self.assertFalse(OllamaProvider().check_available())

    @patch("apps.ai_team.providers.ollama.urlopen", side_effect=TimeoutError())
    def test_timeout_is_reported(self, _urlopen):
        with self.assertRaisesRegex(ProviderUnavailable, "tempo limite"):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})

    @patch("apps.ai_team.providers.ollama.urlopen", side_effect=OSError("offline"))
    def test_connection_failure_is_reported(self, _urlopen):
        with self.assertRaisesRegex(ProviderUnavailable, "indisponível"):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})

    @patch("apps.ai_team.providers.ollama.urlopen")
    def test_model_not_installed_and_invalid_response_are_reported(self, urlopen):
        response = HTTPError("http://ollama/api/generate", 404, "missing", {}, BytesIO(b"{}"))
        urlopen.side_effect = response
        with self.assertRaisesRegex(ProviderUnavailable, "modelo configurado"):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})
        urlopen.side_effect = None
        urlopen.return_value.__enter__.return_value.read.return_value = b'[]'
        self.assertFalse(OllamaProvider().check_available())

    @patch("apps.ai_team.providers.ollama.urlopen")
    def test_empty_generation_is_invalid(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"response":"  "}'
        with self.assertRaisesRegex(ProviderUnavailable, "vazia"):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})


class AgentServicesTests(TestCase):
    @patch("apps.ai_team.services.analytics.KpiService.obter_kpis_completos")
    @patch("apps.ai_team.services.analytics.ProductivityService.obter_relatorio_produtividade")
    @patch("apps.ai_team.services.analytics.ChartService.obter_graficos_dashboard")
    def test_analytics_service_allowlists_aggregate_fields(self, charts, productivity, kpis):
        kpis.return_value = {"periodo_rotulo": "7 dias", "kpis": {
            "senhas_emitidas": {"total": 10}, "atendimentos_realizados": {"total": 7},
            "em_andamento": {"total": 2}, "aguardando_espera": {"total": 1},
            "tempo_medio": {"formatado": "08m"},
        }}
        productivity.return_value = {"total_atendimentos": 7, "media_diaria": 1.0,
                                     "guiches": [{"nome": "Pessoal identificável", "total": 7, "percentual_total": 100}]}
        charts.return_value = {"horarios_movimento": {"labels": ["08:00"], "datasets": [{"data": [4]}]}}
        from apps.ai_team.services.analytics import AnalyticsService
        context = AnalyticsService.get_context()
        self.assertEqual(context["metricas"]["senhas_emitidas"], 10)
        self.assertNotIn("Pessoal identificável", json.dumps(context, ensure_ascii=False))
        self.assertEqual(context["metricas"]["atendimentos_por_hora"], [{"faixa": "08:00", "total": 4}])

    @patch("apps.ai_team.services.monitoring.ApiMonitoringService.obter_metricas_api", return_value={"periodo": "Hoje", "total_requisicoes": 4, "erros": 1, "distribuicao_status": {"5xx": 1}, "tempo_medio_ms": 3})
    @patch("apps.ai_team.services.monitoring.Guiche.objects.filter")
    @patch("apps.ai_team.services.monitoring.Atendimento.objects.filter")
    @patch("apps.ai_team.services.monitoring.Senha.objects.filter")
    def test_monitoring_service_uses_current_database_signals(self, senhas, atendimentos, guiches, _api):
        senhas.return_value.count.side_effect = [5, 1, 2, 3]
        atendimentos.return_value.count.return_value = 2
        guiches.return_value.count.return_value = 4
        from apps.ai_team.services.monitoring import MonitoringService
        context = MonitoringService.get_context()
        self.assertEqual(context["fila_snapshot_global"]["aguardando"], 5)
        self.assertEqual(context["fila_snapshot_global"]["esperando_mais_de_15_minutos"], 3)
        self.assertEqual(context["guiches_cadastrados_ativos"], 4)

    @patch("apps.ai_team.services.diagnostics.ApiMonitoringService.obter_metricas_api", return_value={"periodo": "7 dias", "total_requisicoes": 20, "tempo_medio_ms": 8, "distribuicao_status": {"4xx": 3, "5xx": 2}, "ultimas_requisicoes": [{"ip_origem": "192.0.2.1"}]})
    def test_diagnostics_service_only_exposes_aggregates(self, _api):
        from apps.ai_team.services.diagnostics import DiagnosticsService
        context = DiagnosticsService.get_context()
        self.assertEqual(context["falhas_observadas"]["total_5xx"], 2)
        self.assertNotIn("192.0.2.1", json.dumps(context))
        self.assertIn("não persiste stack traces", context["disponibilidade_detalhe"])


class AnalyticsEndpointPreservationTests(TestCase):
    def test_five_analytics_endpoints_remain_registered(self):
        expected = ["dashboard:api_kpis", "dashboard:api_charts", "dashboard:api_productivity", "dashboard:api_monitoring", "dashboard:api_live_status"]
        self.assertEqual(len({reverse(name) for name in expected}), 5)


class AiTeamViewsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username="root", password="pass", email="root@example.com")
        self.client = Client()

    @override_settings(AI_TEAM_LLM_PROVIDER="")
    def test_only_superuser_can_view_page_and_staff_nav_hides_ai_team(self):
        anonymous = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(anonymous.status_code, 302)
        staff = get_user_model().objects.create_user(username="staff", password="pass", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("dashboard:ai_team:home")).status_code, 403)
        dashboard = self.client.get(reverse("dashboard:index"))
        self.assertNotContains(dashboard, "AI Team ISCON")
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Agente de Monitoramento")
        self.assertContains(response, "Agente de Diagnóstico")

    @patch("apps.ai_team.views.orchestrate")
    def test_chat_view_returns_real_orchestrator_result(self, orchestrate_mock):
        self.client.force_login(self.user)
        orchestrate_mock.return_value = {"answer": "Resposta do Ollama mockado", "agent": "analytics", "agent_label": "Agente Analytics"}
        response = self.client.post(reverse("dashboard:ai_team:chat_api"), data=json.dumps({"message": "Resumo", "agent": "analytics"}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "Resposta do Ollama mockado")

    @override_settings(AI_TEAM_LLM_PROVIDER="apps.ai_team.providers.ollama.OllamaProvider")
    @patch("apps.ai_team.views.get_provider")
    def test_page_checks_live_provider_and_displays_model(self, provider_factory):
        self.client.force_login(self.user)
        provider_factory.return_value.check_available.return_value = False
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertContains(response, "Ollama indisponível")
        self.assertContains(response, "qwen3:0.6b")

    def test_staff_cannot_post_to_chat_api(self):
        staff = get_user_model().objects.create_user(username="operator", password="pass", is_staff=True)
        self.client.force_login(staff)
        response = self.client.post(reverse("dashboard:ai_team:chat_api"), data=json.dumps({"message": "Oi"}), content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_chat_api_validates_message_and_keeps_csrf(self):
        endpoint = reverse("dashboard:ai_team:chat_api")
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(endpoint, data=json.dumps({"message": " "}), content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post(endpoint, data=json.dumps({"message": "x" * 2001}), content_type="application/json").status_code, 400)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(endpoint, data=json.dumps({"message": "Oi"}), content_type="application/json").status_code, 403)

    @override_settings(AI_TEAM_LLM_PROVIDER="")
    def test_missing_provider_returns_unavailable_without_fake_answer(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("dashboard:ai_team:chat_api"), data=json.dumps({"message": "Resumo"}), content_type="application/json")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("answer", response.json())
