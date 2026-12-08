# Arquitetura de referência e diagramas

## Estados arquiteturais

- **Existente:** aplicação Django modular (MTV), app `dashboard`, serviços de métricas, views HTML e JSON, ORM e banco configurado. As rotas listadas são as encontradas em `dashboard/urls.py`.
- **MVP implementado:** análise convencional em `dashboard/services/`, consumida pelas views JSON existentes e integrada ao Dashboard. Os relatórios usam filtros allowlisted e autorização atual. Não acrescenta endpoint de ação nem LLM.
- **Evolução futura:** componente de IA recebe apenas dados autorizados, agregados e minimizados pelo Django. Sem acesso direto ao banco. RabbitMQ e LangGraph são decisões futuras condicionadas a requisitos.

## Arquitetura atual observada

```mermaid
flowchart LR
  U[Usuário] -->|HTTP| N[Nginx configurado]
  N --> G[Gunicorn configurado]
  G --> D[Django / MTV / DRF]
  D --> V[Views e URLs]
  V --> S[Services e validators existentes]
  S --> O[Models e ORM]
  O --> DB[(Banco selecionado por configuração)]
  V --> T[Templates e JSON]
```

Nginx/Gunicorn/Compose são configurações versionadas, não evidência de que estejam ativos em produção. O padrão é PostgreSQL, mas SQLite pode ser selecionado. Não há AI Team, RabbitMQ, LangGraph ou endpoint de ação dedicado identificados.

## Primeira versão proposta: análise convencional no Django

```mermaid
flowchart LR
  Admin[Usuário staff ou superuser] -->|GET Dashboard existente| URL[URLs Django]
  URL --> Auth[Autorização atual do Dashboard]
  Auth --> View[Views HTML / JSON atuais]
  View --> AS[Serviço de análise proposto]
  AS --> Q[Consultas allowlisted e agregações ORM]
  Q --> M[Models: Senha / Atendimento / ApiRequestLog / Guiche]
  M --> DB[(Banco configurado)]
  AS --> DTO[Resultado agregado com período e proveniência]
  DTO --> View --> UI[Templates / JSON para Dashboard]
```

O serviço de análise concentra regras analíticas e não renderiza nem decide autorização. Views validam a requisição e aplicam os decorators existentes. Consultas devem operar em agregados, períodos limitados e campos necessários. Reutilizar `KpiService`, `ChartService`, `ProductivityService`, `ApiMonitoringService` quando suas definições forem adequadas; documentar diferenças antes de compor novos indicadores. Esta etapa não cria agente, chamada a modelo, broker ou endpoint operacional.

## Sequência de execução proposta

```mermaid
sequenceDiagram
  actor U as Usuário autorizado
  participant V as View do Dashboard
  participant P as Permission decorator
  participant A as Serviço de análise proposto
  participant Q as Consultas/agregações ORM
  participant DB as Banco configurado
  participant T as Template/JSON
  U->>V: GET com filtros permitidos
  V->>P: autenticar e checar staff/superuser
  alt não autenticado
    P-->>U: HTML redireciona ao login ou JSON 401
  else autenticado sem perfil
    P-->>U: HTML redireciona/nega ou JSON 403
  else autorizado
    V->>V: validar filtros e limites
    V->>A: solicitar relatório tipado
    A->>Q: executar consultas allowlisted
    Q->>DB: SELECT agregado com intervalo limitado
    DB-->>Q: linhas agregadas
    Q-->>A: dados minimizados
    A-->>V: métricas + janela + limitações
    V->>T: renderizar HTML/JSON
    T-->>U: resposta
  end
```

## Evolução futura com LLM (não implementada)

```mermaid
flowchart LR
  U[Usuário autorizado] --> D[Dashboard Django]
  D --> A[Autorização, validação e serviço analítico Django]
  A --> DB[(Banco: somente Django/ORM)]
  A -->|payload estruturado minimizado| L[Componente LLM futuro]
  L -->|interpretação sem ação| A
  A -->|validar saída e proveniência| D
  L -.->|sem conexão| DB
```

O LLM não recebe SQL/ORM, credenciais ou acesso de rede ao banco. RabbitMQ pode ser avaliado para trabalho realmente assíncrono; LangGraph pode ser avaliado se surgir fluxo com estado/ramificações que justifique a dependência. Nenhum dos dois integra a primeira versão.

## Correções de consistência aplicadas

1. Removida a implicação de serviço independente obrigatório na primeira versão; o caminho definido é síncrono dentro do Django.
2. Removidos diagramas que mostravam endpoint operacional como existente ou parte da entrega. O repositório não comprova endpoint de ação do AI Team.
3. Separados estado atual, primeira implementação proposta e evolução futura em todos os diagramas.
4. Mensageria, aprovação de ação e agentes especializados não participam do fluxo inicial.
5. Fixado um fluxo de requisição comum: usuário → view Django → permissão → serviço analítico → consulta ORM controlada → agregado → Dashboard.
