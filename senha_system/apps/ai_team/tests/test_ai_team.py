import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.ai_team.context.analytics import build_analytics_context
from apps.ai_team.orchestration import OrchestrationError, orchestrate, select_agent
from apps.ai_team.providers import ProviderUnavailable
from apps.ai_team.providers.ollama import OllamaProvider


class AgentRoutingTests(TestCase):
    def test_routes_audit_report_data_and_default_analytics(self):
        self.assertEqual(select_agent("Há inconsistência nesses números?").key, "audit")
        self.assertEqual(select_agent("Prepare um relatório gerencial").key, "reports")
        self.assertEqual(select_agent("Quais dados estão disponíveis?").key, "data")
        self.assertEqual(select_agent("Qual o movimento esta semana?").key, "analytics")

    @override_settings(AI_TEAM_LLM_PROVIDER="")
    @patch("apps.ai_team.orchestration.build_analytics_context")
    def test_missing_provider_does_not_query_analytics(self, build_context):
        with self.assertRaises(OrchestrationError):
            orchestrate("Resumo operacional")
        build_context.assert_not_called()

    @patch("apps.ai_team.orchestration.get_provider", side_effect=ProviderUnavailable("timeout"))
    def test_provider_timeout_is_not_returned_as_a_fake_answer(self, _provider):
        with self.assertRaises(OrchestrationError):
            orchestrate("Resumo operacional")

    @patch("apps.ai_team.orchestration.build_analytics_context", return_value={"periodo": "7 dias", "fonte": "Analytics", "limitacoes": []})
    @patch("apps.ai_team.orchestration.get_provider")
    def test_coordinator_routes_and_consolidates_with_same_provider(self, provider_factory, _context):
        provider = provider_factory.return_value
        provider.generate.side_effect = ["Detalhe observado", "Resumo consolidado"]
        result = orchestrate("Prepare um relatório gerencial")
        self.assertEqual(result["agent"], "reports")
        self.assertEqual(result["answer"], "Resumo consolidado")
        self.assertEqual(len(result["individual_answers"]), 2)
        self.assertEqual(provider.generate.call_count, 2)
        self.assertEqual([event["state"] for event in result["events"]], ["analisando", "processando", "processando", "concluido"])


class OllamaProviderTests(TestCase):
    @override_settings(AI_TEAM_OLLAMA_URL="http://127.0.0.1:11434", AI_TEAM_OLLAMA_MODEL="qwen3:0.6b", AI_TEAM_OLLAMA_CONTEXT_TOKENS=2048, AI_TEAM_LLM_TIMEOUT_SECONDS=2)
    @patch("apps.ai_team.providers.ollama.urlopen")
    def test_generation_and_connectivity(self, urlopen):
        provider = OllamaProvider()
        urlopen.return_value.__enter__.return_value.read.side_effect = [
            b'{"models":[{"name":"qwen3:0.6b"}]}', b'{"response":"Resposta real"}'
        ]
        self.assertTrue(provider.check_available())
        self.assertEqual(provider.generate(system_prompt="Prompt", question="Oi", context={"a": 1}), "Resposta real")
        request = urlopen.call_args_list[1].args[0]
        self.assertIn(b'"num_ctx": 2048', request.data)

    @patch("apps.ai_team.providers.ollama.urlopen", side_effect=TimeoutError())
    def test_timeout_is_reported(self, _urlopen):
        with self.assertRaisesRegex(ProviderUnavailable, "tempo limite"):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})

    @patch("apps.ai_team.providers.ollama.urlopen", side_effect=OSError("offline"))
    def test_unavailable_is_not_fake_response(self, _urlopen):
        with self.assertRaises(ProviderUnavailable):
            OllamaProvider().generate(system_prompt="", question="Oi", context={})


class AnalyticsEndpointPreservationTests(TestCase):
    def test_five_analytics_endpoints_remain_registered(self):
        from django.urls import reverse
        expected = ["dashboard:api_kpis", "dashboard:api_charts", "dashboard:api_productivity", "dashboard:api_monitoring", "dashboard:api_live_status"]
        registered = set()
        for name in expected:
            try:
                reverse(name)
                registered.add(name)
            except Exception:
                pass
        self.assertEqual(registered, set(expected))


class AnalyticsContextTests(TestCase):
    @patch("apps.ai_team.context.analytics.ProductivityService.obter_relatorio_produtividade")
    @patch("apps.ai_team.context.analytics.KpiService.obter_kpis_completos")
    def test_context_contains_only_allowlisted_aggregates(self, kpis, productivity):
        kpis.return_value = {
            "periodo_rotulo": "Últimos 7 dias",
            "kpis": {
                "senhas_emitidas": {"total": 12},
                "atendimentos_realizados": {"total": 9},
                "em_andamento": {"total": 2},
                "aguardando_espera": {"total": 3},
                "tempo_medio": {"formatado": "8 min"},
                "atendentes_ativos": {"total": 1, "nomes": ["Pessoa identificável"]},
            },
        }
        productivity.return_value = {"total_atendimentos": 9, "media_diaria": 1.3, "atendentes": ["Pessoa identificável"]}
        context = build_analytics_context()
        self.assertEqual(context["metricas"]["senhas_emitidas"], 12)
        self.assertNotIn("atendentes", context["metricas"])
        self.assertNotIn("Pessoa identificável", json.dumps(context, ensure_ascii=False))


class AiTeamViewsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username="manager", password="pass", email="manager@example.com")
        self.client = Client()

    def test_page_requires_superuser(self):
        anonymous = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(anonymous.status_code, 302)
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(response.status_code, 200)

    @override_settings(AI_TEAM_LLM_PROVIDER="apps.ai_team.providers.ollama.OllamaProvider")
    @patch("apps.ai_team.views.get_provider")
    def test_page_checks_live_provider_availability(self, provider_factory):
        self.client.force_login(self.user)
        provider_factory.return_value.check_available.return_value = False
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ollama indisponível")
        provider_factory.return_value.check_available.assert_called_once_with()

    def test_staff_without_superuser_is_denied_on_page_and_api(self):
        user = get_user_model().objects.create_user(username="staff", password="pass", is_staff=True)
        self.client.force_login(user)
        page = self.client.get(reverse("dashboard:ai_team:home"))
        api = self.client.post(reverse("dashboard:ai_team:chat_api"), data=json.dumps({"message": "Resumo"}), content_type="application/json")
        self.assertEqual(page.status_code, 403)
        self.assertEqual(api.status_code, 403)

    def test_message_validation(self):
        self.client.force_login(self.user)
        endpoint = reverse("dashboard:ai_team:chat_api")
        empty = self.client.post(endpoint, data=json.dumps({"message": " "}), content_type="application/json")
        too_long = self.client.post(endpoint, data=json.dumps({"message": "x" * 2001}), content_type="application/json")
        self.assertEqual(empty.status_code, 400)
        self.assertEqual(too_long.status_code, 400)

    def test_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        endpoint = reverse("dashboard:ai_team:chat_api")
        response = client.post(endpoint, data=json.dumps({"message": "Resumo"}), content_type="application/json")
        self.assertEqual(response.status_code, 403)

    @override_settings(AI_TEAM_LLM_PROVIDER="")
    def test_missing_provider_returns_unavailable_without_fake_answer(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("dashboard:ai_team:chat_api"),
            data=json.dumps({"message": "Resumo"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "indisponivel")
        self.assertNotIn("answer", response.json())
