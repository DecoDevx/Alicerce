---
name: sdd-specify
description: Cria ou atualiza a especificação (spec.md) de uma feature por entrevista — problema, personas, requisitos funcionais com Gherkin, não-funcionais mensuráveis, regras de negócio e escopo. Use quando o usuário pedir uma feature nova, uma mudança de comportamento, um PRD, ou quando o roteador sdd indicar a trilha padrão ou completa.
---
# sdd-specify — o QUÊ e o PORQUÊ (sem tecnologia)

## Preparação
1. Leia `## Agora` de `memory/state.md` e o Propósito em `memory/constitution.md`.
2. Feature nova: `python .agents/bin/alicerce.py new <slug>` (cria `specs/NNN-slug/spec.md`).
   Feature existente: leia a spec, rode `alicerce bump <spec>` (versão +1, volta a rascunho).
3. Argumento `--completa` → anote a trilha completa em `memory/state.md`.

## Entrevista (uma pergunta por vez; pule o que já foi dito)
A. Problema, quem sofre, como medimos sucesso
B. Funcionalidades obrigatórias (Must) e, para cada uma, "como você saberia que funciona?"
C. Desejáveis (Should/Could) e o que fica para depois (Won't)
D. Não-funcionais: desempenho, disponibilidade, segurança/LGPD, compatibilidade — sempre com número
E. Regras de negócio (validações, limites, cálculos)
F. Fora do escopo e quem aprova
G. Interface? Fluxos de tela principais (detalhe visual fica com o subagente `designer`)

## Escrita
- Template `.agents/templates/spec.md`. Salve a cada seção.
- RF: `### RF-NNN — título`, prioridade, história de usuário e **Gherkin obrigatório** (Dado/Quando/Então).
- Sem tecnologia na spec (nada de "tabela", "endpoint", "React"). Isso é do plano.
- Termo vago ("rápido", "fácil", "seguro") → transforme em métrica ou vire `Q-NNN` em Questões em Aberto.
- Seções Contexto e Problema são texto para humanos → aplique `humanizer`.

## Gate
1. `python .agents/bin/alicerce.py validate specs/NNN-slug/spec.md` → 0 erros.
2. Questões em aberto que bloqueiam → `sdd-clarify` (obrigatório na trilha completa).
3. Mostre resumo (nº de RF/RNF/RN, questões) e peça aprovação. Aprovado →
   `alicerce approve specs/NNN-slug/spec.md`.

## Handoff
`memory/state.md` (Features + Agora) e `alicerce log NNN-slug specify "vN aprovado"`. Próximo: `sdd-plan NNN`.
