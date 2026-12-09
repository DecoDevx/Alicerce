# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versões [SemVer](https://semver.org/lang/pt-BR/).

## [1.0.1] — 2026-12-09
### Corrigido
- `update` no Windows marcava `AGENTS.md` como conflito: o hash agora ignora CRLF/LF.
### Adicionado
- `.gitattributes` com `eol=lf` no repositório e nos projetos (mesclado se já existir).

## [1.0.0] — 2026-12-09
### Adicionado
- Três trilhas SDD (rápida, padrão, completa) e roteador `sdd`.
- 15 skills: sdd, onboard, constitution, specify, clarify, plan, tasks, analyze, implement, review, sync,
  decision, quick, docs, migrate.
- 8 subagentes com modelo por custo: explorer (haiku), architect (opus), database, security, qa, devops,
  designer, spec-reviewer (sonnet).
- Templates com frontmatter versionado e `rules.json` para validação.
- CLI `alicerce.py`: init, update, sync, new, validate, trace, approve, bump, log, doctor, costs, ext.
- Hooks do Claude Code: guarda de comandos, guarda de segredos, injeção da seção "Agora".
- Catálogo de integrações com perfis, lockfile e verificação: karpathy-guidelines, humanizer,
  cartographer, claude-code-setup, claude-mem, headroom, OmniRoute.
- Espelhos para Claude Code, Cursor, Copilot e Gemini; Codex/OpenCode via `AGENTS.md`.
- Workflow de CI para projetos (`validate`, `trace`, `ext verify`).
