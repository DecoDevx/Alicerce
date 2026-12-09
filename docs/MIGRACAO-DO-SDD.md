# De SDD/SSPDD para Alicerce

O que veio de cada parte do framework anterior e o que mudou.

## Comandos

| SDD / SSPDD | Alicerce | Mudança |
|---|---|---|
| `/guidelines` | `sdd-constitution` (novo) e `sdd-onboard` (existente) | Separado por cenário; onboard usa cartographer e gera guidelines descritivos |
| `/discovery` | módulo A de `sdd-specify` | Uma etapa a menos; discovery leve continua dentro da entrevista |
| `/prd` | `sdd-specify` | Sem tecnologia na spec; termos vagos viram métrica ou questão em aberto |
| `/clarify` + `/checklist` | `sdd-clarify` (`--checklist`) | Unificados |
| `/techspec` | `sdd-plan` | §6 Normas cita só os guidelines que importam (item do roadmap original) |
| `/spdd-canvas` | dentro de `sdd-plan`/`sdd-tasks`/`sdd-review` | Canvas só na trilha completa |
| `/tasks` | `sdd-tasks` | IDs `T-NNN`; campo Normas aponta para o plano |
| `/analyze` | `sdd-analyze` | Parte automática no CLI (`validate`, `trace`) |
| `/implement` + `/tdd` | `sdd-implement` | TDD decidido pelo tipo de task, dentro da mesma skill |
| `/tests` | `sdd-implement` + subagente `qa` | — |
| `/code-review` | `sdd-review` | Salvaguardas aprendidas viram seção própria |
| `/spdd-sync` | `sdd-sync` | Igual na essência: uma divergência por vez, três resoluções |
| decision-record | `sdd-decision` | Mesmos tipos ADR/BDR/SDR/DDR, índice em `docs/decisions/README.md` |
| `/designer` | subagente `designer` + guideline `design.md` | — |
| (roadmap) migração | `sdd-migrate` | Estratégia, mapeamento legado → novo, testes de paridade |
| — | `sdd-quick` | Novo: trilha rápida |
| — | `sdd-docs` | Novo: documentação com humanizer |
| — | `sdd` | Novo: roteador |

## Arquivos e scripts

| Antes | Agora |
|---|---|
| `init.ps1` / `init.py` | `alicerce init` (multiplataforma, mescla arquivos existentes) |
| `update.ps1` | `alicerce update` (hash por arquivo, `.alicerce-new` em conflito) |
| `generate_platform.py` | `alicerce sync` |
| `validate.py` + `validate-rules.json` por skill | `alicerce validate` + um `rules.json` |
| `check_rf_coverage.py`, `trace-ids.ps1` | `alicerce trace` |
| `claude_costs.ps1` / `gemini_costs.ps1` | `alicerce costs` (Python, qualquer SO) |
| `memory/state.md` com Artifact Registry | `state.md` enxuto + `versao`/`baseado_em` no frontmatter de cada artefato |
| `docs/prd/`, `docs/techspec/`, `docs/tasks/`, `docs/spdd/` | `specs/NNN-feature/` |
| `comportamento.md` | `.agents/rules/comportamento.md` (mesmas regras de saída, mais economia de contexto) |
| `.agents/templates/en_US` | só pt_BR por enquanto; para outro idioma, duplique `templates/` e `rules.json` |

## Migrar um workspace SSPDD existente

1. `alicerce init` na raiz (mescla `CLAUDE.md`/`AGENTS.md`).
2. Para cada feature: `mkdir specs/NNN-nome` e mova `prd → spec.md`, `techspec → plan.md`,
   `tasks → tasks.md`, `canvas → canvas.md`.
3. Acrescente o frontmatter (`artefato`, `feature`, `versao`, `status`, `baseado_em`) e rode
   `alicerce validate --feature NNN`. Os erros mostram exatamente que seção renomear.
4. Mova as DRs para `docs/decisions/` e monte o índice.
5. Copie o que for útil de `memory/state.md` antigo para o novo; o resto vai para `memory/log.md`.
