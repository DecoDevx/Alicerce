# AGENTS.md — {{PROJECT_NAME}}

Instruções para qualquer agente de IA (Codex, Cursor, Copilot, Gemini, OpenCode…). O Claude Code recebe o
mesmo conteúdo por `.claude/rules/alicerce.md`. Kit **Alicerce** v{{KIT_VERSION}} · SDD (Spec-Driven Development).

## Antes de qualquer coisa
1. Leia a seção `## Agora` de `memory/state.md` (só ela; o resto é consulta sob demanda).
2. Siga as regras sempre ativas:
   - `.agents/rules/principios.md` — como pensar e mudar código
   - `.agents/rules/comportamento.md` — como se comunicar e economizar tokens
   - `.agents/rules/seguranca.md` — o que nunca fazer
3. Não sabe por onde começar? Use a skill `sdd` (roteador): ela lê o estado e indica o próximo passo.

<!-- alicerce:fluxo:start -->
<!-- alicerce:fluxo:end -->

## Skills (carregue o SKILL.md só quando for usar)
<!-- alicerce:skills:start -->
<!-- alicerce:skills:end -->

## Subagentes especialistas
Definidos em `.agents/agents/`. Use-os para trabalho isolado (exploração ampla, revisão independente),
mantendo o contexto principal limpo.

## Ferramentas do kit
`python .agents/bin/alicerce.py <comando>` — `validate`, `trace`, `agora`, `log`, `mudanca`, `handoff`, `new`,
`doctor`, `sync`, `costs`, `ext`. Rode `validate` e `trace` antes de declarar uma etapa concluída.
Ao fechar etapa: checkpoint (skill `sdd-sessao`).
