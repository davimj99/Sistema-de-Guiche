# Catálogo de agentes para evolução futura

> Este catálogo não descreve a primeira versão e não autoriza implementação de agentes. O primeiro incremento é um serviço analítico determinístico no Django, conforme [especificação técnica](./especificacao-tecnica.md). Nenhum dos agentes abaixo existe no código. Se houver futura integração LLM, ela recebe somente dados autorizados, agregados e minimizados pelo Django; sem acesso ao banco.

Todos os agentes abaixo são **propostos**; nenhum está implementado. A política inicial para cada um é somente leitura, sem acesso direto ao banco, sem escrita, sem shell/deploy e sem credenciais operacionais. Acesso deve ocorrer por ferramentas allowlisted da camada de serviço, com identidade própria, escopo validado no servidor, limites de consulta e registro de auditoria.

## AI Manager

- **Responsabilidade:** classificar pedidos, selecionar especialistas, controlar contexto e sintetizar resultados.
- **Objetivo:** fornecer uma resposta rastreável, concisa, com fonte, período, incerteza e lacunas.
- **Dados necessários:** pedido, identidade/escopo, resultados minimizados e metadados de execução.
- **Ferramentas disponíveis:** dispatcher para agentes, busca de catálogo de métricas, agregação de respostas; sem ferramenta de escrita.
- **Permissões:** somente leitura sobre resultados permitidos; sem consulta livre ao banco ou acesso a segredos.
- **Eventos que pode consumir:** inicialmente solicitação humana síncrona; em futura arquitetura orientada a eventos, `analysis.requested` e `agent.result.ready` versionados e minimizados.
- **Resultados que pode produzir:** resposta consolidada, referências às métricas/fontes, sinalização de incerteza, recomendação para análise humana.
- **Dependências:** Data Analyst, System Monitor, Support Agent, QA Agent e Infrastructure Agent conforme escopo; API de leitura e autenticação propostas.

## Data Analyst

- **Responsabilidade:** interpretar indicadores agregados de fila, atendimento e Dashboard.
- **Objetivo:** explicar tendências e diferenças temporais sem expor nomes ou dados pessoais desnecessários.
- **Dados necessários:** KPIs, produtividade agregada, períodos/filtros e definições das métricas existentes.
- **Ferramentas disponíveis:** consultas pré-definidas equivalentes às métricas de `KpiService`, `ProductivityService` e `ApiMonitoringService`; exportação desabilitada inicialmente.
- **Permissões:** leitura somente de agregados autorizados. Evitar `aluno`, credenciais, conteúdo livre de chatbot e IP em resultados analíticos por padrão.
- **Eventos que pode consumir:** `analysis.requested`; futuramente `metrics.snapshot.ready`.
- **Resultados que pode produzir:** resumo estatístico, tendência, comparação, ressalvas de qualidade e citações de origem/período.
- **Dependências:** AI Manager para escopo; API de leitura; QA Agent para consistência de conclusões.

## System Monitor

- **Responsabilidade:** identificar anomalias observáveis em disponibilidade, erros, latência e volume.
- **Objetivo:** produzir alertas explicáveis a partir de dados de monitoramento existentes ou de observabilidade que venha a ser aprovada.
- **Dados necessários:** agregados de `ApiRequestLog` (endpoint, método, status, latência e tempo); health checks somente se uma fonte futura existir.
- **Ferramentas disponíveis:** consultas limitadas ao serviço de métricas; comparação com baseline aprovado. Sem acesso a host, processo, logs brutos ou métricas de infra não existentes.
- **Permissões:** leitura agregada; não reiniciar, alterar configuração ou abrir incidentes automaticamente.
- **Eventos que pode consumir:** `metrics.snapshot.ready`; futuramente eventos operacionais de monitoramento minimizados.
- **Resultados que pode produzir:** anomalia candidata, severidade sugerida, janela temporal, evidência e falso positivo possível.
- **Dependências:** AI Manager para encaminhamento; Data Analyst para contexto de tendência; Infrastructure Agent para interpretação de sinais de infraestrutura, quando disponíveis.

## Support Agent

- **Responsabilidade:** responder dúvidas sobre uso do sistema com base em conteúdo aprovado.
- **Objetivo:** orientar atendentes e encaminhar problemas sem acessar dados individuais.
- **Dados necessários:** pergunta, papel do usuário e base de conhecimento/documentação aprovada. O repositório contém chatbot determinístico em `filas/views/chatbot.py`; isso não equivale a agente com LLM.
- **Ferramentas disponíveis:** busca read-only em documentação curada e respostas/FAQ; nenhuma consulta a tickets ou conversas privadas sem aprovação específica.
- **Permissões:** leitura do material público/operacional autorizado; não alterar senha/fila nem executar comandos.
- **Eventos que pode consumir:** `support.question.received`; futuramente `support.feedback.received` minimizado.
- **Resultados que pode produzir:** instrução citada, pergunta de esclarecimento, encaminhamento e nível de confiança.
- **Dependências:** AI Manager para roteamento; QA Agent para revisar resposta em assuntos operacionais sensíveis.

## QA Agent

- **Responsabilidade:** avaliar coerência, referências, formato, política de dados e possíveis alucinações das respostas.
- **Objetivo:** bloquear saídas sem suporte suficiente ou fora do escopo autorizado.
- **Dados necessários:** pedido minimizado, resposta candidata, fontes usadas e política de resposta.
- **Ferramentas disponíveis:** validação de esquema, checagem de presença de citações e comparação somente leitura com fontes permitidas.
- **Permissões:** leitura do artefato da execução; sem alterar dados fonte ou aprovar ação em nome de humano.
- **Eventos que pode consumir:** `agent.result.draft`; futuramente `response.review.requested`.
- **Resultados que pode produzir:** aprovado para exibição, sinalizado, motivo de bloqueio e correção recomendada.
- **Dependências:** agentes especialistas que geraram a saída; AI Manager para aceitar/revisar.

## Infrastructure Agent

- **Responsabilidade:** interpretar indicadores de implantação e infraestrutura que sejam fornecidos explicitamente.
- **Objetivo:** resumir riscos, tendências e recomendações operacionais sem operar a infraestrutura.
- **Dados necessários:** inventário/configuração aprovada, métricas de serviço e estado de deploy disponibilizados por fonte futura. O repositório contém Compose, Dockerfile e Nginx; não foram identificados monitoramento de host ou orquestrador de deploy.
- **Ferramentas disponíveis:** leitura de inventário/configuração versionada e métricas autorizadas; nenhuma ferramenta de shell, SSH, cloud, Docker ou deploy.
- **Permissões:** somente leitura; não alterar containers, rede, proxy, banco ou segredos.
- **Eventos que pode consumir:** `infra.snapshot.ready`; não há tal evento atualmente.
- **Resultados que pode produzir:** avaliação técnica com evidências e passos sugeridos para revisão humana.
- **Dependências:** System Monitor para alertas; AI Manager para escopo e síntese; fonte de inventário aprovada.

## Contrato sugerido de resultado

Cada saída de agente deve incluir `run_id`, `agent_id`, `created_at`, `scope`, `summary`, `evidence[]`, `uncertainties[]`, `data_window`, `policy_flags[]` e `proposed_actions[]` (informativas/inertes). Não incluir credenciais, tokens, conteúdo sensível desnecessário, nem executar `proposed_actions`. Registrar versão do contrato e correlação ponta a ponta.

## Regras comuns de isolamento

1. Allowlist de operações de leitura por agente e por papel, implementada no servidor.
2. Preferir agregados; negar campos sensíveis por padrão. `AcessoWifi.senha` e campos de identificação não devem entrar no contexto do modelo.
3. Limite de período, linhas, taxa, tamanho de contexto e tempo de execução.
4. Saída não confiável: validar conteúdo e referências antes de exibir; tratar instruções presentes em dados como conteúdo, não como comando.
5. Auditoria com minimização e retenção definida; segredos fora de prompts e logs.
6. Qualquer capacidade de escrita exige projeto/autorização próprios, aprovação humana explícita e revalidação no servidor.
