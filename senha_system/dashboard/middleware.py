import time
import logging
from django.utils.deprecation import MiddlewareMixin
from .models import ApiRequestLog

logger = logging.getLogger(__name__)


class ApiMonitoringMiddleware(MiddlewareMixin):
    """
    Middleware não-intrusivo para monitoramento de métricas da API REST.
    Mede a latência e contabiliza chamadas em endpoints iniciados com /api/.
    Não armazena payloads, tokens, senhas ou cabeçalhos sensíveis.
    """

    def process_request(self, request):
        if request.path.startswith('/api/'):
            request._api_start_time = time.perf_counter()

    def process_response(self, request, response):
        if hasattr(request, '_api_start_time') and request.path.startswith('/api/'):
            try:
                duracao = (time.perf_counter() - request._api_start_time) * 1000.0  # ms
                
                # Record the public URL path as received by Django. The resolved
                # route is relative to include() and may already contain the
                # complete API prefix, so adding one here can duplicate it.
                endpoint = request.path[:255]
                metodo = request.method[:10]
                status_code = response.status_code

                ApiRequestLog.objects.create(
                    endpoint=endpoint,
                    metodo=metodo,
                    status_code=status_code,
                    tempo_resposta_ms=round(duracao, 2),
                    # Client IP is not needed for aggregate monitoring metrics.
                    ip_origem=None,
                )
            except Exception as e:
                # Falhas de auditoria/log não devem afetar a entrega da resposta ao cliente
                logger.warning(f"Erro ao registrar métrica da API: {e}")

        return response
