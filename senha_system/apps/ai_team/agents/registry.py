"""Idempotent in-process agent registry; registration performs no I/O."""
from threading import RLock

_AGENTS = {}
_LOCK = RLock()


def register_agent(agent):
    with _LOCK:
        return _AGENTS.setdefault(agent.key, agent)


def register_default_agents():
    from . import AnalyticsAgent, DiagnosticsAgent, MonitoringAgent

    with _LOCK:
        for agent_class in (AnalyticsAgent, MonitoringAgent, DiagnosticsAgent):
            register_agent(agent_class())
        return dict(_AGENTS)


def get_registered_agents():
    with _LOCK:
        return dict(_AGENTS)
