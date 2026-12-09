# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versões [SemVer](https://semver.org/lang/pt-BR/).

## [1.1.0] — 2026-12-09
### Adicionado
- Organização da sessão pela própria IA (skill `sdd-sessao`): uma etapa por sessão, checkpoint antes de
  limpar o contexto, retomada em sessão nova ou em outra IA, trabalho em paralelo por worktree.
- Comandos `alicerce agora` (atualiza a seção Agora sem a IA reescrever o arquivo) e `alicerce handoff`
  (texto de retomada para colar em qualquer IA).
- Hooks do Claude Code: título automático da sessão (`SDD · feature · etapa`, sem sobrescrever `/rename`),
  instruções de compactação que preservam IDs, decisões e próximo passo, e lembrete único de checkpoint
  quando specs mudam.
- Status line com feature, etapa, % de contexto (vermelho a partir de 70%) e custo da sessão.
### Alterado
- `session_start.py` responde em JSON (contexto + título).
- `update` roda o `sync` com a CLI nova (antes usava a versão antiga já carregada).

> **Vindo da 1.0.x:** depois do `update`, rode `python3 .agents/bin/alicerce.py sync` uma vez para ativar os hooks novos.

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
