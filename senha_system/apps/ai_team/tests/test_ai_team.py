import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.ai_team.context.analytics import build_analytics_context
from apps.ai_team.orchestration import OrchestrationError, orchestrate, select_agent
from apps.ai_team.providers import ProviderUnavailable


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
        self.user = get_user_model().objects.create_user(username="manager", password="pass", is_staff=True)
        self.client = Client()

    def test_page_requires_staff(self):
        anonymous = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(anonymous.status_code, 302)
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(response.status_code, 200)

    def test_non_staff_is_denied(self):
        user = get_user_model().objects.create_user(username="student", password="pass")
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard:ai_team:home"))
        self.assertEqual(response.status_code, 302)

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
