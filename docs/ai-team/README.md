# AI Team — revisão arquitetural e preparação

## Objetivo e status

Esta documentação registra o código observado e especifica a preparação para uma primeira implementação analítica convencional dentro do Django. **Nenhuma funcionalidade AI/LLM está implementada ou deve ser criada nesta etapa de documentação.** Não há endpoint de ação do AI Team, RabbitMQ ou LangGraph identificados.

## Auditoria do código

Inspeção estática de `senha_system/`: URLs, settings, models, services, views e templates do Dashboard, além de configuração de deploy. O código confirma app Django `dashboard` com endpoints JSON próprios, acesso por sessão/usuário e serviços de KPIs, gráficos, produtividade e telemetria. O projeto também tem endpoints DRF sob `/api/`, que não são endpoints de ação do AI Team. Não foi executada a aplicação.

### Inconsistências encontradas e resolvidas

| Achado | Ajuste documental |
| --- | --- |
| Mapas anteriores privilegiavam serviço AI independente, embora a primeira entrega solicitada seja serviço convencional Django | Fluxo de referência agora é local ao app `dashboard`, síncrono e MTV |
| Diagramas sugeriam endpoint dedicado de ação e fluxo de aprovação operacional | Removida a apresentação como existente/entrega; ação está fora do escopo e não há endpoint comprovado |
| Diagramas mostravam RabbitMQ, outbox, agentes e LangGraph lado a lado com fluxo inicial | Movidos para decisões condicionais futuras; primeira versão não depende desses componentes |
| Documentação do Dashboard descreve alguns dados/indicadores com linguagem de implementação garantida, mas faltam limites/qualidade | Especificação agora explicita regras, lacunas, validação e limites que precisam ser requisitos da implementação |
| Autorização staff/superuser era descrita como isolamento por perfil sem particionamento de dados no modelo | Esclarecido que o código observado autoriza perfis administrativos globalmente; não há escopo institucional/por guichê implementado |

## Documentos

- [Arquitetura de referência e diagramas](./mapas.md)
- [Contratos, autorização, indicadores e governança](./especificacao-tecnica.md)
- [Decisões arquiteturais (ADR)](./decisoes.md)
- [Catálogo de agentes para eventual evolução](./agentes.md)

## Arquitetura do MVP implementado

Django continua como sistema de registro. Os serviços existentes em `dashboard/services/` foram reutilizados e complementados com validação de parâmetros, agregações ORM para horários e integração nos endpoints JSON do Dashboard. As views preservam a autorização `staff`/`superuser`; os caminhos permanecem os já existentes. Não houve alteração aos models transacionais nem criação de endpoint de ação, LLM, RabbitMQ ou LangGraph.

## Estrutura recomendada

```text
senha_system/dashboard/
  services/
    analysis_service.py       # composição de métricas; regra analítica
    analysis_queries.py       # opcional: consultas/agregações allowlisted
    date_filter.py            # validação de janelas existente, com limites coerentes
  views/
    dashboard_views.py        # apresentação HTML existente
    api_views.py              # JSON existente; sem endpoint de ação
  permissions.py              # autorização existente, refinada se houver papéis novos
  tests/                       # testes a serem escritos durante implementação
```

É recomendação, não descrição de arquivos já existentes. Evitar camada/repositório extra se o serviço existente mantiver separação suficiente entre consulta e apresentação.

## Status da implementação

- Implementados: senhas emitidas, atendimentos concluídos, snapshots de espera/em atendimento, séries por período, distribuição por tipo e guichê, horários por agrupamento no banco e duração média aproximada quando há amostras válidas.
- Cancelamentos exibem `N/D`, pois não existe status correspondente no modelo. Duração sem amostras válidas e comparação percentual sem base anterior também são apresentados como indisponíveis.
- Endpoints existentes: `GET /dashboard/api/kpis/`, `charts/`, `productivity/`, `api-monitoring/` e `live-status/`, protegidos pelo decorator administrativo e com filtros allowlisted nos relatórios com parâmetros.
- Hardening: durações acumuladas sem lista por amostra; médias e serviços de produtividade agrupados em consultas compartilhadas; snapshots globais identificados no contrato e na UI; tela histórica deixou de renderizar IP legado. Novas linhas de telemetria não persistem IP.
- CORS aberto somente por padrão em `DEBUG=True`; cookies de sessão/CSRF são Secure por padrão fora do debug. HTTPS ainda depende da terminação TLS, pois o Nginx versionado só escuta HTTP.
- Pendências operacionais/institucionais: definir retenção (sem expurgo automático), isolamento por unidade (se necessário), auditoria, política para grupos pequenos e limites de timeout/rate após benchmark. Throttles DRF não cobrem as views comuns do Dashboard. `guiche_id` continua sendo apenas um filtro global.
- EXPLAIN, latência e capacidade ainda não medidos em PostgreSQL representativo; testes usam SQLite neste ambiente.
- Pós-hardening: `python manage.py test dashboard` passou com 37 testes; `python manage.py test` passou com 96 testes, 2 ignorados. `git diff --check` passou.

## Critérios de prontidão

- [ ] Dono do Dashboard confirma público administrativo, papéis e eventual isolamento por campus/guichê.
- [ ] Dono de dados aprova finalidade, sensibilidade, retenção e visibilidade dos indicadores.
- [ ] Métricas sem definição verificável são removidas ou recebem regra aprovada antes de codificar.
- [ ] Consultas têm período máximo, filtros allowlisted, agregação e limite de saída.
- [ ] Contrato de resposta distingue zero, ausência e dado incompleto.
- [ ] Implementação segue MTV e usa serviços/models existentes sem alterar regras transacionais.
- [ ] Critérios de aceitação e riscos da [especificação](./especificacao-tecnica.md) são atendidos.
