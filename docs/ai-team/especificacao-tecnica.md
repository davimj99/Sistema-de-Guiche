# Especificação técnica — serviço convencional de análise Django

Status: MVP implementado nos serviços e endpoints JSON existentes do Dashboard. Não descreve funcionalidade AI/LLM. Escopo: análises determinísticas, sem broker ou escrita operacional.

## 1. Contrato de entrada

O serviço aceita um objeto interno validado, construído pela view; o usuário não envia nomes de models, campos ORM, SQL, expressões ou funções.

| Campo | Tipo/regra proposta | Padrão/limite |
| --- | --- | --- |
| `periodo` | enumeração: `hoje`, `ontem`, `7d`, `30d`, `90d`, `este_mes`, `mes_anterior`, `personalizado`, `todos` se permitido para aquele relatório | `7d`; rejeitar valor desconhecido |
| `data_inicio`, `data_fim` | `YYYY-MM-DD`; ambas obrigatórias para personalizado, início ≤ fim | intervalo fechado em datas locais e convertido para limites timezone-aware |
| intervalo | personalizado máximo 366 dias, já documentado em `dashboard/README.md` | aplicar também limite explícito a consultas de análise; não permitir `todos` em consultas interativas sem aprovação de desempenho |
| `guiche_id` | inteiro positivo existente/visível ao papel | omisso = todos os guichês dentro do escopo autorizado |
| `atendente` | valor exato de allowlist de escolhas/valores existentes, sem busca livre | omisso = todos |
| `tipo_atendimento` | valor exato de `Atendimento.TIPOS_ATENDIMENTO` | omisso = todos |
| `status_senha` | valor de `Senha.STATUS` | apenas nos relatórios que o suportam |

Os filtros atuais toleram alguns parâmetros inválidos silenciosamente (por exemplo `guiche_id` em KPIs/gráficos é convertido em `None`). A nova implementação deve falhar com erro de validação, sem ampliar o resultado de forma implícita. `ApiMonitoringService` não está protegido pelo mesmo `try/except ValueError` nas views atuais; endurecimento deve ser incluído como requisito ao integrá-lo, sem alterar semântica existente inadvertidamente.

## 2. Contrato de saída interno e JSON

O serviço retorna DTO versionável e tipado; a view pode adaptar ao envelope compatível com o Dashboard atual.

```json
{
  "status": "sucesso",
  "dados": {
    "versao_contrato": 1,
    "gerado_em": "ISO-8601 com offset",
    "janela": {"inicio": "ISO-8601", "fim": "ISO-8601", "rotulo": "Últimos 7 dias"},
    "metricas": [{"id": "atendimentos_concluidos", "valor": 12, "unidade": "contagem", "origem": "Atendimento.fim", "qualidade": "observada", "observacoes": []}],
    "filtros_aplicados": {"guiche_id": null, "tipo_atendimento": null},
    "limitacoes": []
  }
}
```

Respostas atuais do Dashboard usam `{"status":"sucesso","dados":...}` ou `{"status":"erro","mensagem":...}`; preservá-las para compatibilidade. Nunca devolver linhas ORM, nome de aluno, IP, senha, token, conteúdo livre ou campos não previstos no DTO.

## 3. Endpoints comprovados e proposta

Os caminhos abaixo são internos do Dashboard, não APIs do AI Team. Todos constam em `dashboard/urls.py`; verbos e formato são inferidos das views que leem `request.GET` e retornam JSON ou template. Não há endpoint dedicado de ação.

| Método/caminho | Estado e finalidade | Entrada/resposta |
| --- | --- | --- |
| `GET /dashboard/` | Existente, HTML visão geral | filtros atuais; template |
| `GET /dashboard/atendimentos/` | Existente, HTML análise de atendimentos | filtros; template |
| `GET /dashboard/produtividade/` | Existente, HTML produtividade | filtros; template |
| `GET /dashboard/api-monitor/` | Existente, HTML telemetria | filtros e `endpoint`, `metodo`; template |
| `GET /dashboard/historico/` | Existente, HTML com paginação de 20 itens | `tabela`, `busca`, `page` e filtros; template |
| `GET /dashboard/api/kpis/` | Existente, JSON | `periodo`, `data_inicio`, `data_fim`, `guiche_id`, `atendente`, `tipo_atendimento`, `status_senha`; envelope de sucesso/erro |
| `GET /dashboard/api/charts/` | Existente, JSON | filtros de período, guichê, atendente e tipo; datasets completos |
| `GET /dashboard/api/productivity/` | Existente, JSON | filtros de período, guichê, atendente e tipo; relatório |
| `GET /dashboard/api/api-monitoring/` | Existente, JSON | período, datas, `endpoint`, `metodo`; telemetria |
| `GET /dashboard/api/live-status/` | Existente, JSON | sem parâmetros; contagens ao vivo |
| Endpoint de análise AI / ação | **Não existe comprovado.** Nenhum fica proposto nesta etapa documental. | Só propor após contrato e necessidade aprovados em mudança futura. |

Autenticação/autorização atuais: decorators `admin_dashboard_required`/`admin_api_required` exigem usuário autenticado e `is_staff` ou `is_superuser`. HTML redireciona anônimo para login e usuário não autorizado para `core:index` com mensagem; JSON retorna 401/403 com `status`, `codigo`, `mensagem`. A sessão Django é o mecanismo de uso pelo Dashboard. DRF global configura Basic/JWT/Session para rotas DRF; isso não significa que estes endpoints do Dashboard sejam endpoints DRF nem que autentiquem serviço AI.

Erros atuais de filtro capturados como `ValueError` retornam HTTP 400 com `{"status":"erro","mensagem":"..."}` em KPIs, charts e produtividade. `guiche_id` não numérico é tratado como filtro ausente em KPIs/charts; produtividade retorna 400. Autorização é 401/403. Outros erros não têm contrato explícito, podendo virar erro 500. Especificação proposta: validação 400, autenticação 401, autorização 403, método incompatível 405, limite de taxa 429 se implantado, falha inesperada 500 com mensagem genérica e identificador de correlação; detalhes apenas em log protegido.

## 4. Matriz de autorização e escopo

| Perfil | Dashboard existente | Indicadores agregados | Registros individuais | Administração |
| --- | --- | --- | --- | --- |
| Anônimo | Não; HTML login / JSON 401 | Não | Não | Não |
| Autenticado não-staff | Não; HTML redireciona/nega / JSON 403 | Não | Não | Conforme outras áreas do sistema, fora deste documento |
| `is_staff` | Sim, todas as views protegidas | Sim, de acordo com filtros globais atuais | Histórico mostra aluno/atendente em listagem; é dado pessoal e precisa revisão de finalidade | Não implica superusuário |
| `is_superuser` | Sim | Sim | Sim, conforme telas atuais | Sim, onde controles existentes permitem |

O código não define isolamento multi-campus, por departamento, por atendente ou por guichê para Dashboard. `guiche_id` é filtro, não fronteira de autorização. Não documentar isolamento inexistente como recurso. Antes de liberar dados a perfis não administrativos, deve-se definir vínculo de identidade e escopo no servidor; aplicar escopo em toda consulta, inclusive listas e agregações. Para a primeira entrega, manter a barreira atual staff/superuser até decisão institucional. Staff é categoria ampla e a exposição de histórico identificável deve ser revisada pelo responsável de dados.

## 5. Limites operacionais e segurança

- Allowlist de métricas, dimensões e filtros; nunca aceitar campo/ordenação ORM arbitrária.
- Limitar períodos a no máximo 366 dias; bloquear `todos` em análise síncrona sem medição e aprovação explícita.
- Usar `COUNT`, `AVG` e agrupamento no banco; selecionar apenas colunas necessárias; sem carregar querysets completos para Python.
- Listagens: manter paginação atual de 20 registros; análise retorna agregados, sem paginação de detalhe.
- Rejeitar filtros inválidos/contraditórios com HTTP 400; validar inteiros positivos, enums e datas antes de consultar.
- Não aplicar alterações a models transacionais. Não executar consultas trazidas pelo usuário ou pelo LLM.
- Definir `statement_timeout`/timeout de consulta no ambiente de produção e limites de concorrência/rate limit no proxy ou aplicação; valores numéricos requerem benchmark e configuração operacional, não podem ser inventados nesta documentação.
- Índices existentes devem ser revisados com plano de consulta e volume real antes de migration. Não assumir que o DB suporta todas as agregações com custo aceitável.
- Para métricas ao vivo, polling no máximo na frequência definida pelo Dashboard; não usar esse endpoint como extração em lote.
- Auditar usuário, finalidade/relatório, filtros normalizados, janela, horário, duração, resultado (sucesso/erro) e correlation ID. Minimizar IP e evitar parâmetros livres. Não gravar payloads/prompt ou PII em logs por padrão.
- Erro ao gravar auditoria não deve ocultar falhas de autorização; decidir formalmente se auditoria é fail-open/fail-closed conforme risco antes da produção.

## 6. Catálogo de indicadores e qualidade

Fonte e comportamento observados nos serviços do Dashboard. Cada implementação deve manter denominador, coorte e janela explícitos.

| Indicador | Fonte/regra verificável | Janela e limitações |
| --- | --- | --- |
| Senhas emitidas | `COUNT(Senha.id)` por `criada_em` | Data de emissão; real observada; excluir duplicidade lógica não é possível sem chave única de negócio declarada |
| Atendimentos concluídos | `COUNT(Atendimento.id)` com `fim` dentro da janela | Conclusão atribuída pela data de `fim`; um atendimento sem `fim` não conta |
| Em atendimento | Contagens atuais de `Senha.status='atendimento'` e `Atendimento.fim IS NULL`; serviço usa `max` entre elas | Snapshot ao consultar; `max` mascara divergência entre fontes, logo expor ressalva/monitorar diferença antes de afirmar contagem exata |
| Aguardando | `COUNT(Senha.id)` com `status='espera'` | Snapshot atual; não é série histórica |
| Canceladas | Não há status cancelado nas escolhas de `Senha` | Não publicar como métrica observada; zero não significa ausência de cancelamentos no negócio |
| Guichês ativos | `COUNT(Guiche.id)` com `ativo=True` | Estado cadastral atual, não atividade no período |
| Produtividade por atendente | `COUNT(Atendimento)` concluídos, agrupados pelo texto `atendente` | Campo texto com choices; não é FK a usuário; ausência/variação de nome fragmenta grupos |
| Produtividade por guichê | Agrupamento de `Atendimento.guiche` inteiro | Campo inteiro legado, sem FK; não inferir identidade/estado de `Guiche` |
| Duração média | Duração derivada de `Atendimento.inicio` (TimeField) e `fim` (DateTimeField), amostras válidas 10 s–4 h conforme serviço | Fim tem data, início não; combinação com data de `fim` é aproximação técnica; excluir casos fora do intervalo deve ser reportado; não é estimativa/projeção |
| Requisições API | `COUNT(ApiRequestLog.id)` por `criado_em`; status/método/endpoint e média de `tempo_resposta_ms` | Só requisições capturadas pelo middleware em `/api/`; não representa disponibilidade total nem latência de infraestrutura |
| Taxa de conclusão | Coorte de `Atendimento` ligada a `Senha.criada_em` na janela; fração com `fim` | Não equivale a taxa da coorte de atendimentos iniciados: `inicio` não contém data |

Dados ausentes devem ser distintos de zero quando fonte/captura não cobre a janela; responder `valor: null` ou campo de qualidade/limitação quando não há base suficiente. Não há previsões ou projeções na primeira versão. Comparações percentuais com denominador anterior zero devem ser `null`/“indisponível”, nunca infinito ou crescimento fictício. Métrica é rastreável com `id`, fonte/model, regra, janela, filtros e versão de regra. Identificar se é snapshot atual, contagem histórica observada ou estimativa técnica.

## 7. Governança e retenção

- Permitidos: agregados necessários de Senha, Atendimento, Guiche e ApiRequestLog sob finalidade de gestão operacional aprovada.
- Não enviar ao contexto analítico/LLM: `AcessoWifi.senha`, credenciais/tokens, IP individual, nome do aluno, texto livre de chatbot, cabeçalhos/payloads, detalhes identificáveis de requisição.
- `Atendimento.aluno` e `atendente` são strings identificáveis; remover de resultados agregados. O histórico de pessoas permanece sujeito às telas administrativas e autorização atual; qualquer uso analítico requer minimização e aprovação de finalidade.
- Os dados consultados permanecem nas tabelas fonte; não criar cópia/snapshot persistente sem necessidade definida. Resultados em memória da requisição. Retenção dos logs de auditoria deve seguir política institucional a definir; o código inspecionado não estabelece prazo, portanto não inventar duração.
- Auditoria deve registrar metadados mínimos e permitir atribuir consulta a usuário/horário. Acesso aos logs deve ser restrito e retenção aprovada pelo controlador/responsável institucional.
- Agregados de grupos muito pequenos podem permitir reidentificação; definir limiar mínimo de grupo com o responsável de dados antes de expor métricas para público mais amplo. Não existe limiar atual no código.

## 8. Critérios de aceitação

1. Serviço analítico é módulo separado das views e não altera regras transacionais.
2. Cada indicador apresentado tem fonte, fórmula, período, filtros, unidade e limitação documentados.
3. A resposta distingue dado zero, indisponível, incompleto e estimativa; não chama estimativa de dado observado.
4. Usuário sem login não recebe dados; usuário autenticado sem staff/superuser não recebe dados; filtros não ampliam escopo.
5. Parâmetros inválidos são rejeitados antes de consultar; consultas obedecem intervalo máximo e allowlist.
6. Listas mantêm paginação e a análise não devolve PII; consultas agregam no banco.
7. Erros não revelam SQL, PII ou detalhes internos; operações são auditáveis com retenção definida.
8. Dashboard atual consome resultado sem dependência nova; não há endpoint de ação, RabbitMQ, LangGraph ou acesso LLM ao banco.

## 9. Plano incremental

1. **Fechar governança:** confirmar papéis, finalidade, retenção e escopo de guichê/unidade; escolher indicadores aprovados.
2. **Formalizar contratos:** DTO, enums, erros, janelas e convenção de dados ausentes.
3. **Implementar camada de consulta/análise:** separar composição de métricas, filtros validados e agregações ORM; preservar serviços existentes se compatíveis.
4. **Integrar Dashboard:** adaptar views/templates existentes; acrescentar rota somente se caso de uso e contrato exigirem, documentando-a como nova.
5. **Auditar e observar:** logs minimizados, duração, limites no banco/proxy e métricas de consultas.
6. **Avaliar qualidade:** confrontar amostras agregadas com registros fonte e validar denominadores com usuários de negócio.
7. **Somente depois:** avaliar LLM com dados estruturados autorizados; mensageria/orquestração somente com requisitos concretos.

## 10. Riscos e pontos pendentes

- `inicio` de atendimento sem data, IDs não normalizados de atendente/guichê e status sem cancelamento limitam qualidade histórica.
- Filtros e tratamento de erro são inconsistentes entre endpoints atuais.
- O acesso staff/superuser é amplo e não constitui isolamento por unidade.
- O middleware não coleta IP em novas linhas (`ip_origem=NULL`). Registros históricos podem conter IP, mas a tela atual não os renderiza; retenção e descarte permanecem pendentes de decisão institucional.
- Política institucional para dados pessoais, retenção de logs e tamanho mínimo de agregação precisa ser confirmada.
- Desempenho depende de cardinalidade, índices e volume real não avaliados nesta revisão estática.
- Contrato proposto é documento; nenhuma rota AI/LLM foi implementada.

## 11. Estado implementado

Os endpoints previstos nesta especificação já existiam e foram mantidos: `GET /dashboard/api/kpis/`, `/dashboard/api/charts/`, `/dashboard/api/productivity/`, `/dashboard/api/api-monitoring/` e `/dashboard/api/live-status/`. Os quatro relatórios com filtros validam período, formato das datas, guichê existente, atendente/tipo/status allowlisted e filtros de telemetria; inválidos retornam HTTP 400. A barreira continua sendo sessão autenticada com `is_staff` ou `is_superuser`; métodos diferentes de GET recebem HTTP 405 JSON.

Os agrupamentos de horário usam `ExtractHour` no ORM. A duração média considera apenas amostras entre 10 segundos e 4 horas e retorna `N/D` sem amostras válidas; continua sendo aproximação devido a `Atendimento.inicio` ser `TimeField`. O KPI de cancelamentos retorna indisponível, pois `Senha.STATUS` não possui cancelamento. Telemetria recente não inclui IP de origem. Na auditoria inicial, antes do hardening, foram registrados 33 testes do Dashboard e 92 testes gerais aprovados.

Continuam pendentes as decisões de governança listadas acima, a data real do início de atendimento, normalização das chaves de atendente/guichê e benchmark/limites operacionais em produção. Nenhum isolamento por unidade ou guichê foi introduzido.

## 12. Hardening operacional e retenção

- `ApiMonitoringMiddleware` faz uma inserção síncrona em `ApiRequestLog` por resposta a caminhos `/api/`; não persiste IP em novos registros. A gravação acrescenta I/O ao caminho da requisição. Falhas de telemetria são fail-open e registradas sem alterar a resposta.
- A tabela não tem política de retenção nem rotina de exclusão. Não excluir registros até que o responsável institucional defina prazo, finalidade e obrigações aplicáveis.
- Alternativas para decisão institucional: (a) manter retenção integral, com crescimento contínuo e custo de consulta/armazenamento; (b) arquivar dados antigos fora do banco operacional, com custo e esforço de recuperação; (c) purgar após prazo aprovado, reduzindo volume mas perdendo histórico. Qualquer opção exige processo controlado, auditável e validado antes de ativar.
- A tela de histórico não exibe `ip_origem`, inclusive para linhas legadas; o campo permanece no model por compatibilidade e os dados não são apagados.
- CORS aberto é usado por padrão somente com `DEBUG=True`; produção tem allowlist vazia e credenciais CORS desabilitadas por padrão. Cookies de sessão e CSRF usam `Secure` por padrão quando `DEBUG=False`. HTTPS redirect continua configuração explícita porque o Nginx do repositório só declara listener HTTP; produção precisa confirmar terminação TLS e `X-Forwarded-Proto` antes de ativá-lo.
- Throttles DRF não cobrem as views Django do Dashboard. Não há rate limit local nesses endpoints; limite no proxy/ingress depende de dimensionamento após benchmark e é pendência operacional.
- A suíte funcional roda em SQLite neste ambiente. EXPLAIN, latência e capacidade PostgreSQL não foram medidos. Em ambiente PostgreSQL representativo, iniciar `python manage.py shell` e medir as consultas dos serviços com `CaptureQueriesContext(connection)`; imprimir `len(context.captured_queries)` e amostrar `time.perf_counter()` em execuções repetidas fora de produção. Para planos, aplicar `qs.explain(analyze=False, buffers=True)` aos QuerySets principais de `Atendimento`, `Senha` e `ApiRequestLog`. Para endpoint-level, envolver chamadas a `KpiService.obter_kpis_completos`, `ChartService.obter_graficos_dashboard`, `ProductivityService.obter_relatorio_produtividade` e `ApiMonitoringService.obter_metricas_api` com `CaptureQueriesContext`. Não executar `ANALYZE` em produção sem janela autorizada.
- A produtividade agrupa duração e serviços por consulta compartilhada, reduzindo consultas por atendente/guichê; a fórmula e o filtro de amostras continuam iguais. As durações são acumuladas em soma e contagem, sem lista por amostra.
- Validação pós-hardening: `python manage.py test dashboard` (37 testes) e `python manage.py test` (96 testes, 2 ignorados) executados com `USE_SQLITE_FOR_TESTS=true`; `git diff --check` passou. PostgreSQL não estava acessível, portanto nenhum benchmark foi declarado.
