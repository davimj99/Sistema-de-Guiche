"""Compatibility import for the Analytics allowlist service."""
from apps.ai_team.services.analytics import AnalyticsService


def build_analytics_context():
    return AnalyticsService.get_context()
