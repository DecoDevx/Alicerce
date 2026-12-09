# Arquitetura do kit

## Decisões

**1. Uma fonte, vários espelhos.** Tudo que o agente lê nasce em `.agents/` (formato Agent Skills:
`SKILL.md` com `name` e `description`). `alicerce sync` copia para `.claude/skills`, `.claude/agents`,
gera `.cursor/rules/alicerce.mdc`, `GEMINI.md` e `.github/copilot-instructions.md`. Codex e OpenCode leem
`AGENTS.md` direto. Editar em `.claude/` é perda de tempo: o próximo sync sobrescreve.

**2. `AGENTS.md` é a porta de entrada universal.** `CLAUDE.md` só importa `AGENTS.md` e as regras, e
acrescenta o que é específico do Claude Code. Uma IA nova no projeto precisa ler um arquivo para saber
como trabalhar.

**3. Artefatos com frontmatter, validação por máquina.** Cada artefato declara `artefato`, `versao`,
`status` e `baseado_em`. As regras ficam em `.agents/templates/rules.json` (dados, não código), então
mudar um template e sua regra é um commit em dois arquivos.

**4. Uma pasta por feature.** `specs/NNN-slug/` junta spec, plano, tasks, canvas, reviews e desvios.
Apagar, arquivar ou revisar uma feature é mexer em uma pasta.

**5. CLI de arquivo único, sem dependências.** `alicerce.py` usa só a biblioteca padrão do Python 3.10+.
É copiado para o projeto (`.agents/bin/`), então funciona offline e no CI sem `pip install`.

**6. Atualização segura.** `init` grava o hash de cada arquivo do kit em `.alicerce/manifest.json`.
`update` só sobrescreve o que continua idêntico ao instalado; o resto vira `<arquivo>.alicerce-new`.
`memory/`, `docs/` e `specs/` são do projeto e nunca são tocados pelo update.

**7. Terceiros com cadeado.** Skills externas são copiadas (não referenciadas ao vivo) e registradas em
`.alicerce/lock.json` com commit e hash por arquivo. O conteúdo passa por um filtro de padrões suspeitos.

**8. Hooks que falham aberto.** Os hooks bloqueiam o que é claramente perigoso; se receberem algo
inesperado, liberam e deixam as permissões do `settings.json` decidirem. Hook que trava a sessão
costuma ser desligado, e aí não protege nada.

## Economia de tokens

| Técnica | Onde |
|---|---|
| Contexto sempre carregado pequeno (AGENTS + CLAUDE + 3 regras < 2 mil palavras; teste no CI) | `tests/` |
| Skills carregadas só quando usadas; descrição curta no índice | Agent Skills |
| Só a seção "Agora" do estado entra na sessão (hook `SessionStart`, ≤ 15 linhas) | `hooks/session_start.py` |
| Histórico fora do estado (`memory/log.md`) | `comportamento.md` |
| Plano cita só as normas que a feature usa (§6); implement não relê guidelines inteiros | `sdd-plan`, `sdd-implement` |
| Uma task por vez no implement | `sdd-implement` |
| Exploração com subagente `haiku`; revisões com `sonnet`; `opus` só para arquitetura | `.agents/agents/` |
| Proibido despejar código, artefato ou saída bruta no chat | `comportamento.md` |
| Mapa do código pronto em vez de `grep`/`cat` repetidos | cartographer |
| Uma etapa por sessão; checkpoint (`alicerce agora`) e `/clear` em vez de chat infinito | `sdd-sessao` |
| Compactação guiada: o resumo mantém IDs, decisões, arquivos e próximo passo e descarta saídas brutas | `hooks/pre_compact.py` |
| Status line com % de contexto: a pessoa vê a hora de fechar a etapa | `hooks/statusline.py` |
| Medir antes de otimizar: `alicerce costs` mostra % de cache por dia/modelo | CLI |
| Opcional: compressão (headroom) e roteamento por custo (OmniRoute) | perfis `economia`/`gateway` |

O prompt cache depende de prefixo estável. Por isso as regras sempre ativas mudam raramente e o estado
volátil entra pelo hook, no fim do contexto inicial.

## Segurança em camadas

1. **Regras** (`seguranca.md`): o que o agente nunca faz, inclusive obedecer instruções vindas de conteúdo externo.
2. **Permissões** (`.claude/settings.json`): `deny` para leitura de `.env`, chaves e `secrets/`; `ask` para `git push`.
3. **Hooks**: `guard_bash` (rm recursivo perigoso, push forçado, `curl | sh`, leitura de `.env`, publicação
   de pacote) e `guard_secrets` (chaves de AWS, GitHub, Anthropic, OpenAI, Google, Slack, Stripe, chave privada,
   credencial literal, escrita em `.env`).
4. **Revisão**: categoria Segurança obrigatória no `sdd-review` e subagente `security`.
5. **Cadeia de suprimentos**: lockfile de integrações, `ext verify` no CI, `doctor` confere versão mínima do OmniRoute.
