# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versões [SemVer](https://semver.org/lang/pt-BR/).

## [1.3.4] — 2026-12-17
### Alterado
- Portão do PR mostra quais arquivos de código mudaram e o comando para registrar a mudança.
- Manutenção: pastas do kit fora de publicações estáticas (aprendido no App do André, onde `.githooks/` iria para o Pages).

## [1.3.3] — 2026-12-17
### Alterado
- `sdd.yml`: `actions/checkout` fixado por commit, `persist-credentials: false`, `timeout-minutes: 10` e o Python do
  runner (sem `setup-python`), para passar em políticas de segurança de workflow.
- `check`: projeto sem comando de lint não aparece como "pronto em parte".

## [1.3.2] — 2026-12-17
### Corrigido
- Portões (IA e PR) tratavam `.cursor/` e `.githooks/` gerados pelo kit como código.

## [1.3.1] — 2026-12-17
### Adicionado
- `alicerce mapa`: inventário do código em `docs/CODEBASE_MAP.md` (pastas, linguagens, manifestos, scripts,
  entradas, testes, maiores arquivos) sem plugin e sem gastar tokens. É o caminho do `sdd-onboard` quando o
  cartographer não está disponível (sessões na nuvem, outras IAs). O texto escrito fora do bloco gerado é preservado.

## [1.3.0] — 2026-12-16
O kit passa a agir no projeto inteiro, dentro e fora da IA.
### Adicionado
- **Comandos e agentes do projeto detectados** (`package.json` em qualquer pasta, `scripts/testar.py`, pytest,
  Makefile; `.claude/agents/` do projeto) e gravados em `.alicerce/config.json` › `comandos` e `agentes`.
  As regras do Claude e o `AGENTS.md` dizem à IA quais comandos rodar e quais agentes chamar.
- **`alicerce check`**: uma verificação só — specs, rastreio, integrações, lint e testes do próprio projeto.
  Scripts npm que são só `node arquivo` rodam mesmo sem `npm install`.
- **`alicerce ci`** e `sdd.yml` de uma linha: o CI faz o check e o **portão do PR** (código mudou sem nada em
  specs → aviso, ou erro com `ci.portao_pr: bloqueio`), com resumo na página do job.
- **Hooks do git** (`.githooks/`, ligados pelo `sync` e no início da sessão): pre-commit barra segredo e spec
  inválida; pre-push roda o check (pula se já rodou na mesma árvore); commit-msg exige ID se
  `git.exigir_id_no_commit`. Valem para pessoas e para qualquer IA. `ALICERCE_SKIP=1` pula uma vez.
- **Roteador de pedidos** (hook do Claude): pedido de mudança sem item de trabalho aberto recebe uma linha com a
  trilha certa (mudança, quick ou especificação), uma vez por sessão.
- **Lembrete de check**: se a IA editou código e não rodou o check, o fim da resposta lembra uma vez.
- Template de PR com a checagem SDD (criado só se o projeto não tiver um).
### Alterado
- Validação básica no modo adaptado (arquivo vazio) vira aviso, para não derrubar o CI por formato antigo.

## [1.2.1] — 2026-12-16
### Alterado
- Modo adaptado carrega o kit enxuto no Claude (fluxo, sessão e ferramentas, ~3 KB): as regras de engenharia,
  comportamento e segurança ficam as do projeto. `regras_completas: true` no config volta a carregar tudo.

## [1.2.0] — 2026-12-16
Correções a partir do uso real em dois projetos (um com SDD próprio, outro iniciado com o kit).
### Corrigido
- **O Claude Code deixava de ver o kit** quando o `CLAUDE.md` era do projeto (sem `@AGENTS.md`). Agora o kit chega
  por `.claude/rules/alicerce.md` (sempre carregado) e `.claude/rules/alicerce-artefatos.md` (só ao mexer em specs).
  O `CLAUDE.md` passa a ser só do projeto: o kit cria um esqueleto se faltar e nunca mais o altera.
- Descrição de skill em YAML multilinha (`description: |`) aparecia como "/" no índice.
- `.gitignore`/`.gitattributes` mesclados apareciam como "alterados localmente" no doctor.
- `.gitattributes` do kit forçava LF no projeto inteiro; agora vale só para os arquivos do kit.
### Adicionado
- **Modo adaptado** (`.alicerce/config.json`, `alicerce adaptar`): para projetos que já têm SDD próprio. Detecta
  pasta de funcionalidades, nomes de arquivos (spec/plano/tarefas/estado), pasta de decisões e as skills de fluxo do
  projeto; regras, validate, trace, handoff e hooks passam a usar esse layout. Detectado sozinho no init/update.
- **Portão da spec** (hook `spec_gate.py`): editar código sem item de trabalho da feature ativa gera aviso
  (padrão) ou bloqueio (`portao.modo`).
- **Mudanças** (`alicerce mudanca`, `mudancas.md`): ajuste pequeno numa feature já especificada, com critério e status.
- Início de sessão avisa quando o Agora passou do limite de caracteres ou está dias atrás das specs.
- Doctor: Agora sem as linhas padrão, estado atrasado em relação às specs (git), implementação sem item de trabalho
  e sem review, CLAUDE.md com imports antigos.
### Alterado
- Título da sessão usa só o ID da feature.
- Referências do README: só projetos abertos conhecidos.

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
