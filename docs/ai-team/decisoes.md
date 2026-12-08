# Decisões arquiteturais — AI Team

## Estado da decisão

Este documento orienta discussão futura; não autoriza implementação. Recomenda-se uma primeira versão sem broker e sem framework de orquestração obrigatório. Escolher serviço independente ou integração interna depende de requisitos de isolamento, operação e volume ainda a confirmar.

## Agentes dentro do projeto Django vs serviço Python independente

| Critério | Dentro do Django | Serviço independente |
|---|---|---|
| Latência e chamada inicial | Menos hops e simples chamada local | Hop de rede/API adicional |
| Acoplamento | Compartilha processo, deploy, runtime e ciclo de releases | Contrato explícito; releases independentes |
| Segurança | Pode reutilizar autorização/contexto, mas aumenta superfície do processo web e risco de bloquear requisições | Credencial read-only separada, rede/limites próprios e isolamento de falhas |
| Carga | Inferência/espera pode ocupar workers web | Escala e filas próprias; melhor para tarefas demoradas |
| Evolução | Adequado para prova de conceito pequena, sem tarefas pesadas | Preferível se houver múltiplos agentes, LLM externo, escala, auditoria ou disponibilidade separadas |
| Operação | Menos componentes | Novo serviço, observabilidade, segredos, deploy e suporte |

**Recomendação:** manter o Django como dono dos dados e da autorização; expor um contrato de consulta estreito. Usar serviço independente se o AI Team precisar de dependências/modelos próprios, isolamento de credenciais, execução longa ou escala diferente. Um experimento interno poderia ser menor, mas não deve carregar acesso irrestrito ao ORM nem bloquear workers web. A arquitetura de referência desenha serviço independente para favorecer isolamento, ainda como proposta.

## API síncrona vs RabbitMQ assíncrono

| Critério | API síncrona | RabbitMQ assíncrono |
|---|---|---|
| Uso adequado | Pergunta interativa curta com resposta imediata | Processamento demorado, rajadas, múltiplos consumidores, retries e disponibilidade desacoplada |
| Complexidade | Menor; request/response e timeout explícitos | Broker, publicação, consumidores, DLQ, retry, idempotência, observabilidade e operação |
| Falha | Falha percebida no request; implementar limites e fallback | Desacopla disponibilidade, mas exige semântica eventual e tratamento de mensagens duplicadas |
| Consistência | Leitura no momento da consulta | Evento pode refletir estado após commit; eventual consistência |

**Recomendação:** começar com HTTP síncrono para consultas de baixa duração e volume conhecido, com timeout, rate limit e resposta de indisponibilidade clara. Adotar RabbitMQ apenas quando houver necessidade concreta de trabalho em background, retentativa, buffer de pico, broadcast a consumidores ou desacoplamento temporal. Antes, definir eventos versionados e mínimos, padrão outbox transacional, idempotência, DLQ, política de retry/ordenação e retenção. RabbitMQ não é necessário apenas por haver agentes.

## Orquestração simples vs LangGraph

**Orquestração simples:** chamada direta de AI Manager para uma ou poucas ferramentas/agentes, fluxo linear e estado curto. Vantagens: menos dependências, estado e depuração mais fáceis.

**LangGraph:** considerar quando o fluxo exigir grafo com ramificações, ciclos controlados, checkpoint/retomada, estado persistente, aprovação humana dentro do fluxo, execução longa ou rastreamento detalhado de subetapas. Acrescenta abstração, dependência e requisitos de operação/versões. Não usar para mascarar chamadas determinísticas ou encadear tarefas lineares sem necessidade.

**Recomendação:** não considerar LangGraph obrigatório. Criar primeiro um contrato de execução e ferramentas independente do framework; escolher após demonstrar necessidade de estado/retomada ou fluxo não linear.

## Banco, APIs e isolamento de dados

- Django continua como sistema de registro (system of record); agentes não escrevem diretamente no banco.
- Evitar uma credencial de leitura genérica ao PostgreSQL. Expor serviço de consulta allowlisted com projeções/aggregates, autenticação serviço a serviço, limites e logs.
- Se acesso SQL vier a ser necessário, usar réplica/read-only dedicada, schema/colunas limitados, timeout, limites de linhas e controles de rede; avaliar consistência e exposição de dados.
- Dashboard usa views JSON próprias e regras staff/superuser; não reutilizar credencial humana do Dashboard como identidade do agente. API de leitura futura precisa escopo de máquina explicitamente desenhado.
- `ChatbotMensagem` registra pergunta/resposta e referência opcional a usuário; tratar conteúdo livre como potencialmente pessoal. `AcessoWifi.senha` é credencial e deve ser categoricamente excluída de prompts, ferramentas e telemetria.
- O middleware de monitoramento registra caminho de endpoint, método, status, duração e IP de origem. Aplicar retenção e agregação proporcionais à finalidade.

## Eventos e consistência

Não foi encontrado mecanismo de domínio/eventos. Se processamento assíncrono for adotado, não inferir eventos a partir de polling irrestrito. Registrar evento em outbox na mesma transação do domínio e publicar após commit; consumidor idempotente; payload com identificador opaco e metadados mínimos, consultando detalhes autorizados posteriormente.

Eventos candidatos (propostos, não existentes): `analysis.requested`, `metrics.snapshot.ready`, `support.question.received`, `agent.result.draft`, `response.review.requested`. Eventos de mudança de senha/atendimento só devem ser adicionados se um caso de uso concreto precisar deles.

## Aprovação humana e limites de ação

Primeira versão: recomendações informativas, todas read-only. Aprovação humana é necessária antes de qualquer mudança operacional futura. Aprovação deve estar vinculada a usuário, escopo, conteúdo exato, expiração e registro de auditoria; o backend revalida autorização e estado e aplica idempotência. O agente não deve possuir ferramenta para chamar endpoints mutáveis, executar comandos, alterar infraestrutura ou operar o banco.

## Observabilidade, confiabilidade e governança

- Correlation ID entre Dashboard, API, execução, agentes e chamadas externas.
- Métricas: latência por etapa, erros/timeouts, consumo de tokens/custo quando aplicável, rejeições de política, taxa de resposta sustentada por fonte.
- Limites de concorrência, timeout global, quota por papel e fallback para indisponibilidade do serviço/modelo.
- Logs de auditoria minimizados; definir acesso e retenção antes do piloto. Não logar prompts completos por padrão.
- Testar qualidade, autorização negativa, vazamento de dados, robustez a instruções maliciosas em conteúdo, idempotência e comportamento de falha antes de qualquer produção.

## Condições para selecionar a arquitetura

Confirmar: volume e duração das tarefas; disponibilidade esperada; se respostas precisam ser interativas; provedores/modelos aprovados e residência de dados; política de retenção; fontes de infraestrutura disponíveis; autenticação de serviço; dono operacional do broker/serviço; e fronteiras de aprovação humana. Essas respostas determinam se serviço dedicado, RabbitMQ e LangGraph agregam valor.
