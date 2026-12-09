# AGENTS.md — {{PROJECT_NAME}}

Instruções para qualquer agente de IA (Claude Code, Codex, Cursor, Copilot, Gemini, OpenCode…).
Este projeto segue **SDD (Spec-Driven Development)** com o kit **Alicerce** v{{KIT_VERSION}}.

## Antes de qualquer coisa
1. Leia a seção `## Agora` de `memory/state.md` (só ela — o resto é consulta sob demanda).
2. Siga as regras sempre ativas:
   - `.agents/rules/principios.md` — como pensar e mudar código
   - `.agents/rules/comportamento.md` — como se comunicar e economizar tokens
   - `.agents/rules/seguranca.md` — o que nunca fazer
3. Não sabe por onde começar? Use a skill `sdd` (roteador): ela lê o estado e indica o próximo passo.

## Fonte da verdade
- **Spec manda no código.** Nada é implementado sem `specs/<NNN-feature>/spec.md` com `status: aprovado`
  (exceto a trilha rápida, que usa `quick.md`).
- Princípios e decisões estáveis: `memory/constitution.md` e `docs/decisions/`.
- Padrões técnicos do sistema: `docs/guidelines/`.
- Mapa do código (projetos existentes): `docs/CODEBASE_MAP.md`.

## Trilhas (escolha pelo tamanho do trabalho)
| Trilha | Quando | Fluxo |
|---|---|---|
| Rápida | bug, ajuste ≤ 1 dia, sem mudança de contrato | `sdd-quick` → `sdd-review` |
| Padrão | feature comum | `sdd-specify` → `sdd-plan` → `sdd-tasks` → `sdd-implement` → `sdd-review` |
| Completa | várias integrações, alto risco, regulado | Padrão + `sdd-clarify`, `sdd-analyze`, `sdd-sync`, `sdd-decision` |

Projeto existente sem estrutura? Comece por `sdd-onboard`. Projeto novo? `sdd-constitution`.

## Skills (carregue o SKILL.md só quando for usar)
<!-- alicerce:skills:start -->
<!-- alicerce:skills:end -->

## Subagentes especialistas
Definidos em `.agents/agents/`. Use-os para trabalho isolado (exploração ampla, revisão independente),
mantendo o contexto principal limpo.

## Ferramentas do kit
`python .agents/bin/alicerce.py <comando>` — `new`, `validate`, `trace`, `agora`, `handoff`, `log`, `doctor`, `sync`, `costs`, `ext`.
Rode `validate` e `trace` antes de declarar uma etapa concluída. Ao fechar etapa: checkpoint (`sdd-sessao`).
