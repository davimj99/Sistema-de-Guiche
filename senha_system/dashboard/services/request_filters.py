"""Validation for allowlisted Dashboard analytics query parameters."""

import datetime

from accounts.models import Guiche
from atendimentos.models import Atendimento
from filas.models import Senha

PERIODOS_VALIDOS = {
    "hoje", "ontem", "7d", "30d", "90d", "este_mes",
    "mes_anterior", "personalizado",
}


def _validar_periodo(params):
    periodo = params.get("periodo", "7d").strip().lower()
    if periodo not in PERIODOS_VALIDOS:
        raise ValueError("Período inválido.")
    for nome in ("data_inicio", "data_fim"):
        valor = params.get(nome)
        if valor:
            try:
                if datetime.datetime.strptime(valor, "%Y-%m-%d").date().isoformat() != valor:
                    raise ValueError
            except (TypeError, ValueError):
                raise ValueError(f"{nome} deve usar o formato AAAA-MM-DD.")
    if periodo == "personalizado" and (not params.get("data_inicio") or not params.get("data_fim")):
        raise ValueError("Informe as datas inicial e final do período personalizado.")
    return periodo


def validar_filtros_atendimento(params, *, incluir_status=False):
    """Return normalized filters or raise ValueError before any report query."""
    guiche_raw = params.get("guiche_id")
    guiche_id = None
    if guiche_raw:
        if not guiche_raw.isdecimal() or int(guiche_raw) <= 0:
            raise ValueError("Guichê inválido.")
        guiche_id = int(guiche_raw)
        if not Guiche.objects.filter(pk=guiche_id).exists():
            raise ValueError("Guichê não encontrado.")

    atendente = params.get("atendente") or None
    atendentes_validos = {value for value, _ in Atendimento.ATENDENTES}
    if atendente and atendente not in atendentes_validos:
        raise ValueError("Atendente inválido.")

    tipo = params.get("tipo_atendimento") or None
    tipos_validos = {value for value, _ in Atendimento.TIPOS_ATENDIMENTO}
    if tipo and tipo not in tipos_validos:
        raise ValueError("Tipo de atendimento inválido.")

    filtros = {
        "periodo": _validar_periodo(params),
        "data_inicio": params.get("data_inicio"),
        "data_fim": params.get("data_fim"),
        "guiche_id": guiche_id,
        "atendente": atendente,
        "tipo_atendimento": tipo,
    }
    if incluir_status:
        status = params.get("status_senha") or None
        status_validos = {value for value, _ in Senha.STATUS}
        if status and status not in status_validos:
            raise ValueError("Status de senha inválido.")
        filtros["status_senha"] = status
    return filtros


def validar_filtros_monitoramento(params):
    filtros = {
        "periodo": _validar_periodo(params),
        "data_inicio": params.get("data_inicio"),
        "data_fim": params.get("data_fim"),
        "endpoint_filtro": params.get("endpoint") or None,
        "metodo_filtro": (params.get("metodo") or "").upper() or None,
    }
    endpoint = filtros["endpoint_filtro"]
    if endpoint and (len(endpoint) > 100 or not endpoint.startswith("/api/")):
        raise ValueError("Endpoint inválido.")
    metodo = filtros["metodo_filtro"]
    if metodo and metodo not in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}:
        raise ValueError("Método HTTP inválido.")
    return filtros
