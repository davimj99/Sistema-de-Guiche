# Decisões arquiteturais (ADR)

## ADR-01 — análise inicial dentro do Django

- **Status:** adotada e implementada no MVP convencional do Dashboard.
- **Contexto:** aplicação é monólito modular Django/MTV com app Dashboard e serviços de métricas existentes. O pedido prioriza reutilização, simplicidade e integração ao Dashboard atual.
- **Decisão:** serviço de análise convencional dentro de `dashboard/services/`, chamado por views existentes, com regras/consultas separadas da apresentação. Django permanece responsável por identidade, autorização e acesso ao ORM.
- **Consequências:** menor número de componentes e reaproveitamento de sessão/permissões; exige limitar consultas e evitar bloquear worker web. Serviço independente poderá ser reconsiderado se isolamento, carga ou ciclo de deploy justificarem.

## ADR-02 — sem endpoint dedicado de ação

- **Status:** adotada.
- **Contexto:** código inspecionado não comprova endpoint de ação do AI Team. A primeira versão é analítica e read-only.
- **Decisão:** não documentar endpoint operacional fictício nem adicionar fluxo de escrita/aprovação à primeira entrega. Rotas existentes do Dashboard são GET HTML/JSON. Uma ação futura exige caso de uso, contrato, autorização e decisão próprios.

## ADR-03 — consultas controladas e agregadas

- **Status:** adotada.
- **Decisão:** allowlist de indicadores/filtros, validação na borda, agregação ORM, período máximo e saída minimizada. Nenhum SQL/ORM arbitrário vindo de usuário ou modelo.
- **Consequências:** consultas `todos` ou exportações amplas não cabem no caminho interativo sem benchmark e decisão específica. Limites de timeout/rate devem ser dimensionados com volume real.

## ADR-04 — acesso a dados e LLM

- **Status:** adotada para evolução futura.
- **Decisão:** LLM não acessa diretamente o banco. Django consulta fontes autorizadas, agrega/minimiza e entrega dados estruturados; aplicação valida a resposta antes de apresentar.
- **Consequências:** nenhum modelo/provedor, contrato externo ou retenção de prompt é escolhido nesta fase. É necessária revisão de privacidade e residência de dados antes da integração.

## ADR-05 — sem RabbitMQ e LangGraph na primeira versão

- **Status:** adotada.
- **Decisão:** processamento síncrono no request Django para métricas curtas; sem broker, outbox, agente ou framework de grafo.
- **Reabrir quando:** trabalho longo/assíncrono, retentativa durável, múltiplos consumidores, necessidade de estado/checkpoint ou fluxo ramificado forem requisitos medidos. RabbitMQ exigirá idempotência, retry, DLQ, retenção e operação. LangGraph exigirá evidência de que orquestração simples é insuficiente.

## ADR-06 — autorização atual e isolamento

- **Status:** barreira atual mantida; escopos adicionais pendentes de decisão institucional.
- **Decisão:** primeira versão preserva `is_staff or is_superuser` usado pelas views atuais do Dashboard. `guiche_id` é filtro, não autorização. Não alegar isolamento por campus, setor, atendente ou guichê sem modelagem e regra verificadas.
- **Consequências:** staff tem acesso amplo às telas atuais, inclusive históricos identificáveis; a finalidade e necessidade desses dados devem ser revisadas pelo responsável institucional antes da ampliação analítica.

## ADR-07 — métrica rastreável e sem projeção

- **Status:** adotada.
- **Decisão:** cada indicador documenta model/campo, fórmula, coorte, janela, filtros e limitações. Primeira versão apresenta observações derivadas de dados existentes, não projeções. Valor ausente não vira zero silenciosamente.
- **Pendências:** datas de início de atendimento, normalização das chaves de atendente/guichê, status de cancelamento e política de supressão para grupos pequenos.
