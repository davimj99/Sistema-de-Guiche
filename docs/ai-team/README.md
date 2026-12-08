# AI Team — mapa arquitetural

## Objetivo e status

Esta documentação registra o estado observado no repositório e uma arquitetura de referência para uma futura Central de Inteligência (AI Team). A implementação não foi autorizada. Nenhum agente, API de AI Team, broker, fluxo de aprovação ou componente de implantação do AI Team existe no sistema inspecionado. Diagramas de proposta são explicitamente marcados como propostos.

## Escopo inspecionado

Leitura estática dos arquivos do projeto Django em `senha_system/`: settings e URLs raiz, models, services, views/API, Dashboard, configurações Docker Compose, Dockerfile e configuração Nginx. Não foram executados comandos de aplicação nem conectados serviços externos.

## Documentos

- [Mapas atuais e propostas Mermaid](./mapas.md)
- [Agentes, responsabilidades e permissões](./agentes.md)
- [Decisões arquiteturais e recomendações](./decisoes.md)

## Resumo observado

- Aplicação monolítica modular Django 5.2, com DRF no mesmo projeto/processo e interface HTML/template.
- Apps de negócio: `accounts`, `filas`, `atendimentos`, `painel`, `epis`, `wifi`, `dashboard`, `api`, `core`.
- Models centrais: `accounts.Guiche`; `filas.Senha`, `ControleFila`, `Historico`, `Propaganda`, `ChatbotMensagem`; `atendimentos.Atendimento`; `dashboard.ApiRequestLog`; domínio EPI e Wi-Fi.
- Relações declaradas: Senha → Guiche (nullable, SET_NULL); Histórico → Senha (PROTECT) e Guiche (nullable, SET_NULL); Atendimento → Senha (PROTECT); EntregaEPI → Funcionario/EPI (PROTECT); AcessoWifi → SolicitacaoWifi (OneToOne, CASCADE); ChatbotMensagem → User (nullable, SET_NULL).
- `Atendimento.guiche` é inteiro legado, sem FK declarada. `atendente` e `aluno` são textos; evitar inferir relações que não existem.
- PostgreSQL é o backend padrão configurado; SQLite pode ser escolhido por settings para testes ou configuração local. Compose define PostgreSQL 17.
- DRF configura Basic, JWT e Session authentication; permissão padrão `IsAuthenticated`, com exceções por endpoint. Views de Dashboard têm verificações próprias `is_staff`/`is_superuser`.
- Deploy descrito/configurado com Docker Compose, Gunicorn, Nginx, volume de dados PostgreSQL e volumes de static/media.
- Não foram localizados RabbitMQ, LangGraph, Celery, canal de eventos ou processo AI Team nas configurações inspecionadas.

## Convenções

Nos mapas, caixas identificadas com **Existente** descrevem elementos constatados no código/configuração. Caixas **Proposto** são possibilidades de desenho, sem alegar que estejam implantadas. Setas de fluxo proposto não significam integração implementada.

## Limites e pontos a validar antes de implementação

Este é um retrato do repositório, não da configuração de produção em execução. Confirmar topologia, políticas de retenção, classificação e base legal dos dados, autenticação entre serviços, capacidade e requisitos de latência com os responsáveis. Não conceder aos agentes acesso direto ao banco ou segredo reutilizável de usuário humano. Dados pessoais e campos de credencial exigem exclusão ou mascaramento na camada de leitura.
