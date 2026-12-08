# Painel Administrativo ISCON — Dashboard

O módulo Dashboard reúne páginas administrativas e endpoints JSON para exibir métricas do Sistema de Guichê. Este documento descreve rotas e serviços encontrados no código; não representa certificação de produção nem garante qualidade estatística além das regras indicadas.

---

## 🏗️ 1. Arquitetura e Organização dos Componentes

O módulo segue rigorosamente a arquitetura **MTV (Model-Template-View) + Services Layer** do Django:

```
senha_system/
├── dashboard/
│   ├── migrations/
│   │   └── 0001_initial.py             # Criação da tabela de auditoria de API
│   ├── models.py                       # ApiRequestLog (telemetria da API REST sem dados sensíveis)
│   ├── middleware.py                   # ApiMonitoringMiddleware (medição de latência e HTTP status)
│   ├── permissions.py                  # Decoradores de proteção (@admin_dashboard_required, @admin_api_required)
│   ├── services/
│   │   ├── date_filter.py              # Cálculo timezone-aware de períodos e variações percentuais
│   │   ├── kpi_service.py              # Cálculo de cards, métricas e tempos médios de atendimento
│   │   ├── chart_service.py            # Séries temporais e datasets Chart.js
│   │   ├── productivity_service.py     # Desempenho e rankings operacionais por guichê e atendente
│   │   └── api_monitoring_service.py   # Telemetria, volumetria diária, distribuição de status e métodos
│   ├── views/
│   │   ├── dashboard_views.py          # Renderização das páginas HTML (Visão Geral, Atendimentos, etc.)
│   │   └── api_views.py                # Endpoints JSON assíncronos (AJAX/Fetch API para atualização sem reload)
│   ├── urls.py                         # Rotas do painel (/dashboard/...)
│   └── tests/                          # Testes automatizados existentes
├── frontend/static/dashboard/
│   ├── css/dashboard.css               # Design System profissional (Tabler/Sneat, Dark/Light mode)
│   └── js/dashboard.js                 # Engine do tema, Chart.js dinâmico, Live Polling e Fetch API
└── frontend/templates/dashboard/
    ├── base_dashboard.html             # Shell mestre com Sidebar colapsável e Header
    ├── index.html                      # Dashboard Principal (Visão Geral)
    ├── atendimentos.html               # Análise Aprofundada de Atendimentos e Serviços
    ├── produtividade.html              # Produtividade por Guichê e Atendente
    ├── api_monitor.html                # Monitoramento de Requisições da API REST
    └── historico.html                  # Tabelas administrativas com busca, paginação e ordenação
```

---

## 📈 2. Mapeamento de Fontes de Dados e Indicadores

| Indicador | Origem dos Dados (Models) | Regra / Fórmula de Cálculo | Limitações / Observações |
| :--- | :--- | :--- | :--- |
| **Senhas Emitidas** | `filas.models.Senha` | `COUNT(id)` com filtro `criada_em__range` | Comparado com período anterior de mesma duração. |
| **Atendimentos Realizados** | `atendimentos.models.Atendimento` | `COUNT(id)` com filtro `fim__isnull=False` e `fim__range` | Considera atendimentos concluídos no período. |
| **Em Atendimento Agora** | `atendimentos.models.Atendimento` e `filas.models.Senha` | `MAX(Atendimento.objects.filter(fim__isnull=True).count(), Senha.objects.filter(status='atendimento').count())` | Snapshot no momento da consulta. O máximo mascara divergência entre as fontes; não deve ser interpretado como contagem reconciliada. |
| **Aguardando na Fila** | `filas.models.Senha` | `COUNT(id)` com filtro `status='espera'` | Fila de espera ao vivo para chamadas. |
| **Senhas Canceladas** | Nenhuma fonte atual: `Senha.STATUS` não contém cancelado | Não há cálculo verificável | Não apresentar como indicador observado. Um zero seria enganoso. |
| **Requisições da API** | `dashboard.models.ApiRequestLog` | `COUNT(id)` com filtro `criado_em__range` | Capturado via `ApiMonitoringMiddleware` em chamadas para `/api/...`. |
| **Guichês Ativos** | `accounts.models.Guiche` | `COUNT(id)` com filtro `ativo=True` | Razão entre guichês disponíveis e total cadastrado. |
| **Atendentes** | `atendimentos.models.Atendimento.atendente` (texto) | Distintos no período conforme serviço | Não é FK a `auth.User`; atividade no período não equivale a usuário ativo. |
| **Tempo Médio de Atendimento** | `atendimentos.models.Atendimento` | $\frac{\sum (\text{fim} - \text{inicio})}{\text{Total com Amostra Válida}}$ | Conversão de timezone precisa (`America/Sao_Paulo`) combinando `fim.date()` com `inicio` (TimeField). Filtra durações entre 10s e 4h. |

---

## 📊 3. Gráficos Interativos Implementados (Chart.js)

1. **Senhas Emitidas vs Atendimentos Realizados**: Série temporal com preenchimento em gradiente translúcido comparando entrada de fila vs resolução.
2. **Distribuição por Tipo de Serviço Acadêmico**: Gráfico Donut com percentual de Matrícula, Financeiro, Secretaria, Declaração, etc.
3. **Distribuição por Guichê**: Gráfico de barras indicando a carga de trabalho de cada guichê.
4. **Distribuição por Atendente**: Volume de atendimentos finalizados por membro da equipe.
5. **Horários de Maior Movimento**: Concentração de chamadas entre as 07:00 e 22:00, identificando os horários de pico.
6. **Série Diária, Semanal e Mensal de Atendimentos**: Agrupamento temporal via `TruncDate`, `TruncWeek` e `TruncMonth`.
7. **Telemetria de API REST**: Volume diário de requisições, tráfego por hora e proporção de códigos HTTP (2xx, 3xx, 4xx, 5xx).

---

## 🌐 4. Endpoints e Rotas Criadas

### Páginas HTML (Protegidas com `@admin_dashboard_required`)
- `GET /dashboard/`: Visão Geral do Painel.
- `GET /dashboard/atendimentos/`: Análise aprofundada de atendimentos e categorias.
- `GET /dashboard/produtividade/`: Produtividade e médias de guichês e atendentes.
- `GET /dashboard/api-monitor/`: Telemetria, latência e códigos HTTP da API.
- `GET /dashboard/historico/`: Tabelas completas com paginação e busca.

### Endpoints JSON Assíncronos (Protegidos com `@admin_api_required`)
- `GET /dashboard/api/kpis/?periodo=...`: Retorna dados dos cards de KPIs e variação percentual.
- `GET /dashboard/api/charts/?periodo=...`: Retorna datasets completos para atualização do Chart.js sem refresh.
- `GET /dashboard/api/productivity/?periodo=...`: Retorna relatório de desempenho.
- `GET /dashboard/api/api-monitoring/?periodo=...`: Retorna telemetria da API.
- `GET /dashboard/api/live-status/`: Polling leve (20s) com contagem de espera e atendimento ao vivo.

---

## 🎨 5. Identidade Visual e UI/UX

- **Design System**: Inspirado no Tabler Dashboard e Sneat, com paleta oficial da Faculdade ISCON:
  - Azul ISCON: `#0d6efd`
  - Azul Noturno: `#0a3d91`
  - Vermelho ISCON: `#d32f2f`
- **Dark Mode e Light Mode**: Alternância instantânea com persistência no `localStorage`.
- **Gráficos Reativos ao Tema**: As cores das grades, fontes e tooltips do Chart.js adaptam-se automaticamente ao modo claro ou escuro.
- **Responsividade Total**: Sidebar retrátil em desktops e gaveta (drawer) com backdrop touch no mobile/tablet.

---

## 🔒 6. Segurança e Permissões

- Todas as views e APIs exigem que o usuário esteja autenticado (`user.is_authenticated`) e possua perfil administrativo (`user.is_staff` ou `user.is_superuser`).
- Tentativas de acesso não autenticadas são redirecionadas para `accounts:login`.
- Usuários autenticados sem permissão administrativa são redirecionados com mensagem amigável de erro.
- Formulários e ações utilizam proteção CSRF.
- O `ApiMonitoringMiddleware` **não registra payloads**, senhas, tokens JWT ou cabeçalhos de autorização.

---

## 7. Testes automatizados

A suíte de testes em `dashboard/tests/` cobre:
1. `test_services.py`: validações e comportamentos específicos das métricas cobertos pelos casos existentes.
2. `test_views.py`: permissões, respostas JSON e paginação cobertos pelos casos existentes.
3. `test_middleware.py`: captura de requisições API e descarte de rotas fora do escopo.

Para rodar todos os testes:
```bash
python manage.py test dashboard
```

## Implementação analítica atualizada

Os endpoints JSON existentes são a interface da primeira versão; nenhum endpoint
de ação ou rota AI foi adicionado. KPIs, séries temporais, distribuição por tipo,
guichê e atendente, horários e monitoramento usam as fontes documentadas acima.
Os agrupamentos de horário e as contagens são feitos no ORM; a duração média
continua sendo uma aproximação porque `Atendimento.inicio` não contém data. O
cálculo percorre resultados em lotes e acumula soma/contagem sem reter a lista
de durações. A produtividade calcula médias por atendente e guichê em leituras
agrupadas, sem uma consulta individual por nome. A fórmula continua aproximada
devido à ausência da data real de início.

Os endpoints JSON aceitam somente `GET`, exigem sessão autenticada com
`is_staff` ou `is_superuser`, rejeitam períodos/filtros desconhecidos com HTTP
400 e limitam períodos personalizados a 366 dias. Erros inesperados retornam
mensagem genérica e são registrados no log da aplicação. `guiche_id` é filtro
global, não uma fronteira de autorização.

Cancelamentos permanecem indisponíveis: o cartão exibe `N/D`, pois `Senha.STATUS`
não define esse estado. A telemetria não grava IP em novas linhas e a tela de
histórico não exibe IP legado. A fila de espera e atendimentos em andamento são
snapshots globais atuais, independentes dos filtros históricos; a reconciliação
de atendimentos em andamento continua usando o maior dos dois contadores.
Tempo médio sem amostras válidas é `N/D`; variação percentual sem registros no
período comparativo não fabrica um crescimento de 100%.

Pontos pendentes: política institucional de retenção de `ApiRequestLog` (não há
expurgo automático; escolher entre retenção integral, arquivamento ou purga
aprovada); definição de limites de requisições no proxy após benchmark. A
telemetria faz uma gravação síncrona por chamada `/api/`, acrescentando custo de
escrita ao caminho da requisição. CORS é permissivo por padrão apenas com
`DEBUG=True`; cookies de sessão e CSRF usam `Secure` por padrão fora do modo de
debug. `SECURE_SSL_REDIRECT` depende de confirmação de TLS no proxy. Throttles do
DRF não se aplicam a estas views Django. EXPLAIN, latência e capacidade em
PostgreSQL ainda não foram medidos; SQLite é usado apenas na suíte local.

Outros pontos pendentes: data real de início do atendimento; normalização/relacionamento
de atendente e guichê; status oficial de cancelamento; definição institucional de
escopo por unidade/guichê e supressão de grupos pequenos.
# Métricas gerenciais

Os gráficos de atendimentos usam `Atendimento.fim` como data de referência e
contam conclusões dentro do intervalo selecionado. O model atual guarda
`Atendimento.inicio` apenas como `TimeField`, portanto não há como atribuir a
data real de início a um período histórico. Para a taxa gerencial, a coorte é
formada pelos registros `Atendimento` ligados a senhas (`Senha.criada_em`) no
período; sua taxa é a proporção desses registros que já possuem `fim`. A média
diária divide as conclusões do período pelo número de dias corridos selecionado.
Essa limitação impede interpretar a taxa como taxa de conclusão da mesma coorte
de início operacional; uma evolução futura exigiria armazenar `inicio` como
`DateTimeField`.

Intervalos personalizados exigem ambas as datas, rejeitam início posterior ao
fim e são limitados a 366 dias. Os limites de dia são convertidos no fuso
configurado pelo Django.
