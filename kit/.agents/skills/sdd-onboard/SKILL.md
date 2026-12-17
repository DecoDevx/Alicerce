---
name: sdd-onboard
description: Adota o SDD em um projeto que já tem código. Mapeia o código (cartographer ou fallback), gera guidelines a partir do que existe, recomenda automações (claude-code-setup) e cria specs de base das funcionalidades atuais. Use quando o repositório já tem código e ainda não tem constitution/guidelines preenchidos, ou quando pedirem "organizar projeto existente", "mapear o código", "adotar SDD aqui".
---
# sdd-onboard — projeto existente (brownfield)

Objetivo: chegar ao nível **spec-anchored** — código e specs convivendo — sem reescrever nada.

## Fase 0 — O projeto já tem SDD próprio?
Rode `python .agents/bin/alicerce.py adaptar`. Se ele achar pastas de funcionalidades, plano/tarefas ou skills
de fluxo do projeto, mostre o resultado ao usuário e, com o ok, rode `adaptar --salvar`.
No **modo adaptado** o kit se encaixa no que existe: não crie `specs/NNN-*` paralelas, não duplique constituição
nem guidelines (aponte para os do projeto em `memory/constitution.md`), e pule as fases 3 e 5.

## Fase 1 — Mapa do código (silenciosa)
1. Se `docs/CODEBASE_MAP.md` existe e é recente, use-o.
2. Senão, no Claude Code com o plugin **cartographer**: rode `/cartographer`. Ele gera `docs/CODEBASE_MAP.md`.
3. Sem cartographer (sessões na nuvem, outras IAs): rode `python .agents/bin/alicerce.py mapa`. Ele grava o
   inventário (pastas, linguagens, manifestos, scripts, entradas, testes, maiores arquivos) sem gastar tokens.
   Depois, com o subagente `explorer`, preencha as seções que o inventário não sabe:
   visão geral (diagrama Mermaid), estrutura de pastas com propósito, pontos de entrada, módulos e
   dependências entre eles, fluxos principais, onde mexer para cada tipo de mudança, stack detectada.
   Leia manifestos (package.json, pyproject, pom, go.mod, Dockerfile, CI) antes de abrir código-fonte.

## Fase 2 — Diagnóstico (mostre ao usuário em ≤ 15 linhas)
Stack, arquitetura aparente, testes existentes (e como rodam), CI, riscos visíveis (segredos no repo,
dependências velhas, ausência de testes). Pergunte só o que o código não responde.

## Fase 3 — Guidelines descritivos
Gere `docs/guidelines/*.md` (template `.agents/templates/guideline.md`) **descrevendo o que o código já faz**.
Onde o código for inconsistente, registre em "Exceções conhecidas" e pergunte qual padrão vale daqui em diante.
Preencha `memory/constitution.md` (Propósito, Princípios, Stack) e a tabela Sistemas de `memory/state.md`.

## Fase 4 — Automações (Claude Code)
Com o plugin **claude-code-setup**: peça "recommend automations for this project" e apresente só as
recomendações compatíveis com o kit (hooks, MCP, subagentes). Instalar exige confirmação.
Fora do Claude Code: rode `python .agents/bin/alicerce.py ext plan` e mostre o que se aplica.

## Fase 5 — Specs de base (opcional, sob demanda)
Para cada funcionalidade crítica que o usuário apontar: crie `specs/000-<nome>/spec.md` com
`status: aprovado`, RFs extraídos do comportamento atual (engenharia reversa) e Gherkin do que já acontece.
Isso vira a base para mudanças futuras via `sdd-specify` (bump de versão).

## Comandos, agentes e hooks
O `sync` detecta os comandos de teste/lint (package.json, scripts/testar.py, pytest, Makefile) e os agentes do
projeto em `.claude/agents/`, e grava em `.alicerce/config.json`. Confira com `alicerce doctor` e corrija o JSON
se a detecção errou. Rode `alicerce check` uma vez para saber o ponto de partida. Os hooks do git ficam ativos
pelo `sync`; se o projeto usa husky ou outro gerenciador, chame `alicerce githook <nome>` de lá.

## CLAUDE.md
O `CLAUDE.md` é do projeto: comandos, convenções e restrições que valem em toda sessão, curto (ideal < 60 linhas).
Estado, histórico e versões não entram nele: vão para `memory/state.md › Agora` e `memory/log.md`.
O kit chega ao Claude por `.claude/rules/alicerce.md`; não copie regras do kit para o `CLAUDE.md`.

## Handoff
`memory/log.md` + `## Agora` → próximo passo: primeira feature com `sdd` ou `sdd-specify`.
