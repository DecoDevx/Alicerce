# Alicerce — kit SDD para trabalhar com agentes de IA

Kit de **Spec-Driven Development** em português, pensado primeiro para o Claude Code e utilizável por
qualquer agente que leia `AGENTS.md` (Codex, Cursor, Copilot, Gemini CLI, OpenCode).

A spec vem antes do código e é a fonte da verdade. O kit dá a estrutura para isso funcionar no dia a
dia: skills para cada etapa, templates, validação automática, rastreabilidade, memória do projeto,
hooks de segurança e integrações com as ferramentas que ampliam o agente.

```
python3 scripts/alicerce.py init --path ../meu-projeto --platforms claude,codex
```

Ou, de dentro de qualquer agente de IA aberto na pasta do projeto:

> Leia `https://github.com/DecoDevx/Alicerce/blob/main/BOOTSTRAP.md` e execute.

---

## Por que existe

Agente de IA sem spec produz código plausível e desalinhado: inventa requisito, esquece caso de erro,
muda arquivo que ninguém pediu e alucina API. O SDD troca o prompt solto por artefatos versionados
(spec → plano → tasks) que humanos aprovam e máquinas validam.

O Alicerce resolve também o que costuma travar a adoção:

| Problema comum do SDD | Como o kit trata |
|---|---|
| Pesado demais para tarefa pequena | Três trilhas: rápida (um arquivo), padrão e completa |
| Spec e código se separam com o tempo | `sdd-sync`, versões nos artefatos e detecção de artefato desatualizado |
| Gasta muito token | Contexto sempre carregado com menos de 2 mil palavras, skills sob demanda, estado injetado em 15 linhas, subagentes baratos para exploração |
| Chats longos e bagunçados, contexto estourando | `sdd-sessao`: uma etapa por sessão, sessão nomeada pela feature, checkpoint + `/clear`, compactação guiada, status line com % de contexto |
| Cada IA tem um formato | Fonte única em `.agents/`; `sync` gera `.claude/`, `.cursor/`, `GEMINI.md` e Copilot |
| Atualizar o kit quebra customizações | `update` com hash por arquivo: o que você mudou nunca é sobrescrito |
| Skills de terceiros mudam sem aviso | `ext install` grava commit e hash em lockfile; `ext verify` e o CI acusam diferença |
| Projeto já existente | `sdd-onboard` mapeia o código e cria guidelines a partir do que existe |
| Projeto que já tem SDD próprio | **modo adaptado**: o kit detecta as pastas, arquivos e comandos do projeto e se encaixa neles, sem estrutura paralela |
| A IA pula etapas e sai codando | **portão da spec**: editar código sem task, quick ou mudança aberta gera aviso (ou bloqueio, se você quiser) |
| Ajustes pequenos viram bagunça ou passam sem registro | `alicerce mudanca`: um pedido por entrada em `mudancas.md` da feature, sem pasta nova |
| A IA diz "pronto" sem rodar os testes do projeto | `alicerce check` roda specs, lint e testes **do projeto** (detectados sozinhos); a IA é lembrada se esquecer |
| Regras que só valem enquanto a IA lembra | hooks do git (segredo e spec no commit, check no push) e `alicerce ci` no PR valem para qualquer pessoa ou IA |
| Agentes do projeto esquecidos | os agentes de `.claude/agents/` (revisão, segurança, testes) entram no implement e no review |
| O Claude não carrega o kit quando o CLAUDE.md é do projeto | o kit chega por `.claude/rules/`, independente do CLAUDE.md, que fica só com o que é do projeto |

## O fluxo

```mermaid
flowchart LR
    subgraph Base["Uma vez por projeto"]
        O[sdd-onboard<br/>código existente] --> C
        C[sdd-constitution<br/>princípios e stack]
    end
    C --> R{sdd<br/>roteador}
    R -->|bug / ajuste| Q[sdd-quick] --> I
    R -->|feature| S[sdd-specify] --> P[sdd-plan] --> T[sdd-tasks] --> I[sdd-implement]
    S -.completa.-> CL[sdd-clarify] -.-> P
    T -.completa.-> A[sdd-analyze] -.-> I
    I --> V[sdd-review]
    V -.completa.-> SY[sdd-sync]
    V --> D[sdd-docs]
```

Cada seta é um **gate**: o artefato anterior precisa estar `aprovado` e passar em
`alicerce validate`. Detalhes em [docs/FLUXOS.md](docs/FLUXOS.md).

## O que vai para o projeto

```
meu-projeto/
├── AGENTS.md              # entrada para qualquer IA (≈ 50 linhas + índice de skills gerado)
├── CLAUDE.md              # do projeto: comandos e convenções (o kit não mexe se já existir)
├── .agents/               # FONTE CANÔNICA (edite aqui)
│   ├── rules/             # princípios, comportamento/tokens, segurança — sempre ativos
│   ├── skills/            # 16 skills sdd-* + skills externas vendorizadas
│   ├── agents/            # 8 subagentes (explorer, architect, security, qa…)
│   ├── templates/         # spec, plan, tasks, canvas, quick, review, decision… + rules.json
│   ├── hooks/             # segurança, estado da sessão, título, compactação, checkpoint, status line
│   ├── integrations.json  # catálogo de plugins/skills externos com risco e comandos
│   └── bin/alicerce.py    # CLI (cópia do kit)
├── .claude/               # GERADO por `sync`: rules/alicerce*.md, skills, agents, settings.json
├── .alicerce/config.json  # modo (kit | adaptado), pastas, nomes de arquivos, portão
├── memory/
│   ├── constitution.md    # princípios estáveis
│   ├── state.md           # onde estamos (seção "Agora" ≤ 15 linhas)
│   └── log.md             # histórico, uma linha por etapa
├── specs/NNN-feature/     # spec.md, plan.md, tasks.md, canvas.md, review-*.md, deviations.md
├── docs/decisions/        # ADR, BDR, SDR, DDR
├── docs/guidelines/       # stack, arquitetura, código, testes, segurança…
└── .github/workflows/sdd.yml   # gate de CI: validate + trace + ext verify
```

## Integrações

| Integração | Para quê | Perfil |
|---|---|---|
| [karpathy-guidelines](https://github.com/forrestchang/andrej-karpathy-skills) | pensar antes, simplicidade, mudança cirúrgica, objetivo verificável | essencial |
| [humanizer](https://github.com/blader/humanizer) | texto para humanos sem cara de IA (docs, PR, changelog, spec narrativa) | essencial |
| [cartographer](https://github.com/kingbootoshi/cartographer) | mapa do código em `docs/CODEBASE_MAP.md` | essencial |
| [claude-code-setup](https://claude.com/plugins/claude-code-setup) | recomenda hooks, MCP e subagentes para a stack | essencial |
| [claude-mem](https://github.com/thedotmack/claude-mem) | memória entre sessões | memoria |
| [headroom](https://github.com/chopratejas/headroom) | compressão de contexto | economia |
| [OmniRoute](https://github.com/diegosouzapw/OmniRoute) | gateway multi-provedor com fallback | gateway |

Os riscos de cada uma (inclusive CVEs do OmniRoute) estão em
[kit/.agents/INTEGRACOES.md](kit/.agents/INTEGRACOES.md). Os princípios do karpathy-guidelines também
estão resumidos em `rules/principios.md`, então o kit continua funcionando sem rede.

## CLI

| Comando | O que faz |
|---|---|
| `init` | instala em projeto novo ou existente, mesclando o que já existe |
| `update --from <repo>` | atualiza o kit; arquivo alterado por você vira `.alicerce-new` para revisão |
| `sync` | regenera espelhos por plataforma e o índice de skills |
| `new <slug> [--rapida\|--completa]` | cria `specs/NNN-slug/` e registra no estado |
| `validate [arquivos] [--feature N] [--all]` | seções, IDs, Gherkin por RF, placeholders, versões desatualizadas |
| `trace <N> [--code src]` | RF → plano → tasks (→ código/testes) |
| `approve` / `bump` | aprova artefato (checa origem) / nova versão e aviso do que ficou desatualizado |
| `log` | registra etapa em `memory/log.md` |
| `check` | verificação única: specs, rastreio, integrações, lint e testes do projeto |
| `ci` | o check no GitHub + portão do PR |
| `mapa` | inventário do código em `docs/CODEBASE_MAP.md` (sem plugin) |
| `githooks` | liga os hooks do git (pre-commit, commit-msg, pre-push) |
| `mudanca` | ajuste pequeno numa feature já especificada (abre, fecha, descarta) |
| `adaptar` | detecta SDD próprio do projeto e ajusta o kit a ele |
| `agora` / `handoff` | checkpoint da sessão / texto de retomada para sessão nova ou outra IA |
| `doctor` | saúde do kit: espelhos, estado, lock, versões de ferramentas |
| `costs` | tokens do Claude Code por dia e modelo, com % de cache |
| `ext list\|plan\|install\|verify` | integrações externas |

Só Python 3.10+ e biblioteca padrão. Sem dependências para manter.

## Documentação

- [docs/FLUXOS.md](docs/FLUXOS.md) — trilhas, gates, quem faz o quê em cada etapa
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — decisões de projeto do kit e economia de tokens
- [docs/MANUTENCAO.md](docs/MANUTENCAO.md) — versionar, atualizar projetos, criar skill nova
- [docs/MIGRACAO-DO-SDD.md](docs/MIGRACAO-DO-SDD.md) — de onde veio cada parte do SDD/SSPDD anterior
- [examples/001-recuperar-senha](examples/001-recuperar-senha) — spec, plano e tasks completos e válidos

## Referências

Projetos abertos que inspiraram o Alicerce ou que ele usa:

| Projeto | O que tem a ver |
|---|---|
| [github/spec-kit](https://github.com/github/spec-kit) | o kit de SDD do GitHub: constitution → specify → plan → tasks → implement |
| [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | SDD leve, iterativo, com propostas de mudança sobre specs existentes |
| [bmad-code-org/BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) | agentes por papel (analista, PM, arquiteto) e portões humanos entre etapas |
| [obra/superpowers](https://github.com/obra/superpowers) | metodologia em skills: brainstorm, plano, TDD e revisão |
| [anthropics/skills](https://github.com/anthropics/skills) | skills oficiais da Anthropic e o formato `SKILL.md` |
| [agentskills/agentskills](https://github.com/agentskills/agentskills) | o padrão aberto de Agent Skills usado em `.agents/skills/` |
| [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills) | princípios contra erros típicos de LLM (integração `karpathy-guidelines`) |
| [blader/humanizer](https://github.com/blader/humanizer) | texto sem marcas de IA (integração `humanizer`) |

Licença MIT.
