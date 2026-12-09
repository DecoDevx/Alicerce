@AGENTS.md
@.agents/rules/principios.md
@.agents/rules/comportamento.md
@.agents/rules/seguranca.md

# Específico do Claude Code
- A seção `## Agora` de `memory/state.md` já chega pelo hook `SessionStart`. Não releia o arquivo inteiro.
- Skills do kit aparecem como `/sdd`, `/sdd-specify`, `/sdd-plan` etc. (espelhadas em `.claude/skills/`).
- Use **Plan Mode** nas etapas `sdd-plan` e `sdd-tasks`; saia dele só com a spec aprovada.
- Exploração ampla do código → subagente `explorer` (barato). Revisão de artefato → `spec-reviewer`.
- Plugins recomendados e comandos de instalação: `python .agents/bin/alicerce.py ext plan`.
- Depois de mudanças grandes de estrutura, atualize o mapa com `/cartographer` (se instalado).
