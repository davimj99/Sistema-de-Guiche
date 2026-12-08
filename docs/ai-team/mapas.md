# Mapas técnicos do AI Team

## 1. Arquitetura atual do Sistema de Guichê

**Objetivo:** resumir os componentes observados e os caminhos de requisição existentes.

**Componentes:** templates/páginas e clientes externos; Nginx, Gunicorn e Django; apps, services, models e PostgreSQL. A camada Docker representa a configuração presente no repositório.

**Fluxo:** navegador ou cliente API chega ao proxy Nginx; Gunicorn encaminha para a aplicação Django. URLs distribuem para páginas e DRF; services e ORM aplicam regras e persistem no banco.

**Decisões e observações:** o projeto é um monólito modular; não há serviço AI Team ou mensageria identificado. Nginx e Compose fazem parte da configuração versionada, sem afirmar que esta seja a topologia ativa.

```mermaid
flowchart LR
  U[Usuários administrativos e atendentes]
  T[Totem e painel de chamadas]
  X[Clientes API externos]
  N[Nginx — configuração existente]
  G[Gunicorn — configuração existente]
  D[Django 5.2 — processo web]
  subgraph Apps[Apps Django existentes]
    C[core / accounts]
    F[filas]
    A[atendimentos]
    P[painel]
    E[epis / wifi]
    DB[dashboard]
    R[api — DRF]
  end
  S[Services e validators existentes]
  ORM[Models e ORM Django]
  PG[(PostgreSQL configurado)]
  U --> N
  T --> N
  X --> N
  N --> G --> D
  D --> C & F & A & P & E & DB & R
  C & F & A & P & E & DB & R --> S
  S --> ORM --> PG
```

## 2. C4 Context Diagram — contexto atual

**Objetivo:** mostrar as pessoas e sistemas que interagem com o Sistema de Guichê, sem propor uma integração AI ainda.

**Componentes:** usuários administrativos, atendentes, usuários do totem/painel, clientes de integração; Sistema de Guichê ISCON; PostgreSQL persistente.

**Fluxo:** pessoas usam web/painel/totem; clientes integram pela API REST; a aplicação acessa o banco.

**Decisões e observações:** clientes externos são categorias de consumidores suportadas pela API, não integrações nomeadas/confirmadas. AI Team não é ator existente.

```mermaid
flowchart LR
  Admin[Pessoa: administrador/equipe]
  Clerk[Pessoa: atendente]
  Public[Pessoa: usuário do totem/painel]
  Client[Software: cliente que consome API REST]
  System[Software System: Sistema de Guichê ISCON<br/>Django + DRF + templates]
  Data[(PostgreSQL<br/>persistência da aplicação)]
  Admin -->|Dashboard e administração web| System
  Clerk -->|operação de guichê| System
  Public -->|emissão/consulta de chamada| System
  Client -->|HTTP/REST| System
  System -->|ORM| Data
```

## 3. C4 Container Diagram — estado atual

**Objetivo:** decompor a aplicação existente em unidades executáveis/configuradas.

**Componentes:** navegador/cliente; Nginx; container `web` com Gunicorn e Django; container PostgreSQL. Templates/JS são servidos pela aplicação/proxy e assets configurados.

**Fluxo:** HTTP → Nginx → Gunicorn/Django → PostgreSQL. A resposta percorre o caminho inverso.

**Decisões e observações:** Compose define os serviços `nginx`, `web`, `db`, redes e volumes. O compose de desenvolvimento e o de produção têm diferenças. Banco alternativo SQLite é possível pela configuração, não é container Compose.

```mermaid
flowchart LR
  B[Container: navegador / consumidor REST]
  subgraph Deploy[Topologia Docker descrita no repositório]
    N[Container: Nginx<br/>proxy reverso]
    W[Container: web<br/>Gunicorn + Django/DRF<br/>apps e templates]
    D[(Container: PostgreSQL 17<br/>volume persistente)]
    ST[(Volumes static_data e media_data)]
  end
  B -->|HTTP| N -->|HTTP interno :8000| W
  W -->|SQL via ORM| D
  W --> ST
```

## 4. C4 Component Diagram — aplicação Django atual

**Objetivo:** detalhar os componentes relevantes à futura leitura analítica.

**Componentes:** URL dispatcher; Dashboard e APIs DRF; services/validators; models Django; banco. App `dashboard` contém páginas, endpoints JSON, KPIs, produtividade e monitoramento da API.

**Fluxo:** requisição passa por URL/view, autorização e validação; services consultam modelos; ORM acessa PostgreSQL.

**Decisões e observações:** Dashboard já expõe endpoints JSON internos (`kpis`, `charts`, `productivity`, `api-monitoring`, `live-status`) com wrappers staff/admin. O monitor registra métricas de requisição. Não se recomenda acoplar agente diretamente às views internas ou ao banco.

```mermaid
flowchart TB
  URL[URLs Django]
  subgraph Web[Componentes web existentes]
    Pages[Views HTML e templates]
    DashAPI[Dashboard JSON APIs]
    DRF[DRF routers / serializers / permissions]
  end
  subgraph Logic[Domínio existente]
    FS[FilaService + validators]
    AS[AtendimentoService + validators]
    KS[KpiService / ProductivityService / ChartService]
    MS[ApiMonitoringService]
  end
  Models[Models Django / ORM]
  DB[(PostgreSQL)]
  Mon[ApiMonitoringMiddleware]
  URL --> Pages & DashAPI & DRF
  Pages --> FS & AS & KS
  DRF --> FS & AS
  DashAPI --> KS & MS
  FS & AS & KS & MS --> Models --> DB
  Mon -->|grava ApiRequestLog| Models
```

## 5. Arquitetura proposta com AI Team

**Objetivo:** integrar futuramente uma Central de Inteligência sem comprometer o núcleo transacional.

**Componentes:** Dashboard atual; API de integração de leitura proposta no Django; serviço independente AI Team proposto; adaptadores de leitura e agentes; provedor de modelo opcional; camada de auditoria/aprovação proposta. Banco e broker não são expostos diretamente aos agentes.

**Fluxo:** usuário autorizado solicita análise; Django autentica e fornece dados mínimos/aggregados; serviço orquestra agentes; resposta observacional retorna à Central. Ação futura, se autorizada em outro ciclo, deve passar por proposta registrada e aprovação humana antes de endpoint operacional existente.

**Decisões e observações:** recomenda-se começar read-only e síncrono. Serviço independente reduz acoplamento e permite isolar credenciais/limites; implantação é futura e não consta no Compose atual. Nenhuma escrita ou automação é parte deste desenho inicial.

```mermaid
flowchart LR
  Admin[Pessoa: administrador autorizado]
  Dash[Dashboard atual]
  API[Proposto: API de consulta AI<br/>Django, escopo read-only]
  AI[Proposto: serviço AI Team independente]
  Orq[Proposto: orquestrador simples<br/>AI Manager]
  Agents[Propostos: analista, monitor,<br/>suporte, QA, infraestrutura]
  Data[Services/queries de leitura<br/>com dados mínimos]
  DB[(PostgreSQL atual)]
  Model[Provedor LLM opcional<br/>a selecionar]
  Approval[Proposto: fila/registro<br/>de aprovação humana]
  Ops[Operador humano]
  Admin --> Dash -->|consulta autenticada| API
  API -->|resultados filtrados| Data --> DB
  API --> AI --> Orq --> Agents
  Orq -.->|prompt/contexto mínimo| Model
  Agents -->|insight/recomendação| Dash
  Agents -.->|eventual sugestão de ação| Approval --> Ops
  Ops -.->|após aprovação e endpoint dedicado futuro| API
```

## 6. Hierarquia e responsabilidades dos agentes

**Objetivo:** estabelecer limites lógicos, sem implicar processos implantados.

**Componentes:** AI Manager coordena; cinco agentes especialistas retornam resultados estruturados; adaptadores expõem somente ferramentas de leitura autorizadas.

**Fluxo:** Manager classifica a solicitação, delega tarefa, agrega evidências e apresenta conclusão com proveniência e incerteza.

**Decisões e observações:** especialistas não delegam arbitrariamente nem concedem permissões entre si. Leitura é a única permissão inicial. Consulte a matriz detalhada em [agentes.md](./agentes.md).

```mermaid
flowchart TB
  Human[Solicitante humano]
  Manager[Proposto: AI Manager<br/>escopo, roteamento, síntese]
  Analyst[Proposto: Data Analyst]
  Monitor[Proposto: System Monitor]
  Support[Proposto: Support Agent]
  QA[Proposto: QA Agent]
  Infra[Proposto: Infrastructure Agent]
  Read[Proposto: adaptadores de leitura<br/>consultas agregadas/allowlist]
  Human --> Manager
  Manager --> Analyst & Monitor & Support & QA & Infra
  Analyst & Monitor & Support & QA & Infra --> Read
  Analyst & Monitor & Support & QA & Infra -->|achados tipados| Manager
  Manager -->|síntese com evidências| Human
```

## 7. Diagrama de sequência de comunicação

**Objetivo:** ilustrar uma consulta analítica ponta a ponta na proposta inicial.

**Componentes:** administrador, Dashboard, API Django protegida, AI Team, Manager/agente, adaptador de leitura e base atual.

**Fluxo:** autenticar/autorização; buscar métricas minimizadas; analisar; devolver resultado referenciado. Erro de autorização interrompe a sequência.

**Decisões e observações:** chamadas síncronas são adequadas para perguntas interativas curtas. Para tarefas demoradas, geração de relatórios ou tolerância a indisponibilidade, avaliar assíncrono. O fluxo não está implementado.

```mermaid
sequenceDiagram
  actor Admin as Administrador
  participant Dash as Dashboard (existente)
  participant API as API Django de leitura (proposta)
  participant AI as Serviço AI Team (proposto)
  participant M as AI Manager (proposto)
  participant A as Agente especialista (proposto)
  participant Q as Adaptador read-only (proposto)
  participant DB as PostgreSQL (existente)
  Admin->>Dash: Solicita análise
  Dash->>API: HTTPS + identidade de serviço/usuário
  API->>API: Autentica, autoriza, valida escopo e limites
  alt acesso autorizado
    API->>AI: pergunta + contexto mínimo
    AI->>M: cria execução rastreável
    M->>A: tarefa especializada
    A->>Q: consulta allowlisted agregada
    Q->>DB: leitura limitada
    DB-->>Q: métricas necessárias
    Q-->>A: resultado minimizado
    A-->>M: achados + evidências + incerteza
    M-->>AI: resposta consolidada
    AI-->>API: resultado sem ação operacional
    API-->>Dash: resposta + correlation_id
    Dash-->>Admin: exibe análise
  else acesso negado
    API-->>Dash: 401/403 auditável
  end
```

## 8. Fluxo de eventos e mensageria

**Objetivo:** mostrar as duas opções para evolução, sem sugerir que eventos ou broker existam hoje.

**Componentes:** domínio atual; publicação proposta via outbox; broker opcional RabbitMQ; consumidores AI isolados; fila de resultados.

**Fluxo:** se requisitos de desacoplamento/retentativa surgirem, registrar evento durável após commit e consumir idempotentemente. Para início, consultas síncronas aos serviços de leitura podem bastar.

**Decisões e observações:** não há publisher, outbox, RabbitMQ ou Celery identificado. Não publicar payload pessoal; usar identificador, tipo, timestamp e metadados mínimos. Definir retenção, reentrega, DLQ, idempotência e ordenação antes de adotar broker.

```mermaid
flowchart LR
  subgraph Exists[Hoje — existente]
    Django[Django: transação de negócio]
    Store[(PostgreSQL)]
    Django --> Store
  end
  subgraph Future[Alternativa futura — proposta]
    Outbox[Outbox transacional proposta]
    Relay[Publicador proposta]
    MQ[(RabbitMQ opcional)]
    Consumer[Consumidor AI Team]
    Result[Resultado/alerta para revisão]
  end
  Django -.->|apenas após decisão de projeto| Outbox
  Outbox --> Relay --> MQ --> Consumer --> Result
  Store -.->|poll de outbox proposto| Relay
  Consumer -->|ack / retry / DLQ a definir| MQ
```

## 9. Fluxo de segurança e aprovação humana

**Objetivo:** aplicar privilégio mínimo, isolamento e supervisão a qualquer interação futura.

**Componentes:** identidade autorizada; API de leitura; validação de escopo; redator/minimizador; agente sem credencial de escrita; auditoria; aprovação humana proposta; endpoint operacional dedicado existente, nunca chamado diretamente pelo agente.

**Fluxo:** autenticar → autorizar → minimizar → inferir → validar saída → apresentar. Se uma ação futura for concebida, gerar proposta inerte, mostrar impacto e solicitar aprovação humana explícita; somente serviço controlado pode então invocar endpoint autorizado.

**Decisões e observações:** todos os agentes iniciam read-only; negar ações de escrita, shell, deploy, banco direto, segredos e ferramentas não allowlisted. Aprovação não transforma uma chamada de modelo em autorização: revalidar identidade, escopo e estado no servidor. Auditar ator, finalidade, entradas minimizadas, modelo/versão, saída, aprovação e resultado, respeitando retenção.

```mermaid
flowchart TD
  Req[Requisição humana autenticada]
  Auth{Identidade e escopo válidos?}
  Min[Minimizar/mascarar dados<br/>e limitar consulta]
  Agent[Inferência read-only<br/>sem credencial operacional]
  Check{Resposta segura,<br/>com evidência e limites?}
  Show[Apresentar informação<br/>e registrar auditoria]
  Action{Futura ação foi<br/>explicitamente habilitada?}
  Proposal[Gerar proposta inerte<br/>com impacto e justificativa]
  Human{Aprovador autorizado<br/>aprova explicitamente?}
  Recheck[Servidor revalida identidade,<br/>escopo, estado e idempotência]
  Endpoint[Endpoint operacional dedicado<br/>existente, chamado pelo serviço]
  Deny[Negar/encaminhar revisão humana]
  Req --> Auth
  Auth -->|não| Deny
  Auth -->|sim| Min --> Agent --> Check
  Check -->|não| Deny
  Check -->|sim| Show --> Action
  Action -->|não: somente consulta| Show
  Action -->|sim, em fase futura| Proposal --> Human
  Human -->|não| Deny
  Human -->|sim| Recheck --> Endpoint --> Show
```

## 10. Diagrama de implantação

**Objetivo:** comparar a implantação atual descrita e a extensão futura isolada.

**Componentes:** configuração atual Nginx, web, PostgreSQL e volumes; contorno futuro do serviço AI Team e provedor LLM; broker como opção condicionada.

**Fluxo:** o tráfego web permanece no caminho existente; chamada interna protegida alcança serviço AI proposto; credenciais distintas e leitura limitada; egress do modelo sob controle. Broker aparece tracejado como opcional.

**Decisões e observações:** Compose atual não declara AI, RabbitMQ ou LLM. Validar segredos, TLS interno, rede, observabilidade, backup, disponibilidade e residência de dados antes de aprovar deploy.

```mermaid
flowchart TB
  User[Usuário]
  subgraph Current[Deploy atual descrito em Docker Compose]
    N[Nginx]
    W[web: Gunicorn + Django/DRF]
    DB[(db: PostgreSQL 17)]
    Vol[(volumes: postgres_data,<br/>static_data, media_data)]
    N --> W --> DB
    DB --> Vol
  end
  subgraph Proposed[Extensão futura proposta — isolada]
    AI[ai-team: serviço Python independente]
    Secret[Segredos/identidade de serviço<br/>read-only e separados]
    MQ[(RabbitMQ opcional)]
  end
  LLM[Provedor de modelo externo<br/>ou endpoint aprovado]
  User --> N
  W -->|HTTPS/mTLS ou rede privada;<br/>API de leitura allowlisted| AI
  Secret --> AI
  AI -.->|somente se requisitos pedirem| MQ
  AI -->|egress restrito, dados minimizados| LLM
  AI -.->|sem acesso direto| DB
```
