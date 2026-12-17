# Manutenção

## Versionamento do kit

SemVer em `VERSION` e entrada em `CHANGELOG.md` a cada release.

| Mudança | Versão |
|---|---|
| Texto de skill, nova regra de validação que só gera aviso, correção | patch |
| Skill nova, comando novo, campo opcional novo em template | minor |
| Campo obrigatório novo em template, mudança de layout de pastas, regra que passa a dar erro | major (com nota de migração) |

Release: `python -m unittest discover -s tests` verde → atualizar `VERSION` e `CHANGELOG.md` → tag `vX.Y.Z`.

## Atualizar um projeto

```
python3 .agents/bin/alicerce.py update --from https://github.com/DecoDevx/Alicerce
python3 .agents/bin/alicerce.py doctor
```

- Arquivo do kit que você não alterou é substituído.
- Arquivo que você alterou fica como está; a versão nova vem ao lado como `.alicerce-new`. Compare,
  incorpore o que quiser e apague o `.alicerce-new`.
- `memory/`, `docs/` e `specs/` nunca são tocados.
- O `update` roda `sync` no fim.

### Projeto com trabalho em andamento

O update só mexe em `.agents/`, `.claude/`, `AGENTS.md`/`CLAUDE.md` (bloco do kit) e na própria CLI.
Specs, memória e código ficam intactos. Para não atrapalhar o que está em curso:

1. Termine a task atual e faça o checkpoint (`alicerce agora` + `alicerce log`).
2. Numa sessão curta (ou no terminal), rode o `update` numa branch, revise e faça merge do PR.
   Vindo da 1.0.x, rode também `alicerce sync` uma vez depois do update.
3. Abra sessão nova. Hooks e permissões já valem na sessão aberta (o Claude Code recarrega o
   `settings.json`), mas skills novas e o título automático aparecem a partir da próxima sessão.

Prefira customizar **acrescentando** (nova regra em arquivo próprio, nova skill com nome próprio) a editar
arquivos do kit. Menos conflito em todo update.

## Configuração por projeto (`.alicerce/config.json`)

Arquivo do projeto (o update nunca sobrescreve). Chaves principais:

| Chave | Padrão | Para quê |
|---|---|---|
| `modo` | `kit` | `adaptado` quando o projeto já tem SDD próprio |
| `features` | `specs/{NNN}-*` | onde ficam as pastas das funcionalidades |
| `arquivos` | spec.md, plan.md, tasks.md, quick.md, mudancas.md | nomes por etapa; `estado` para arquivo de estado por feature |
| `decisoes` | `docs/decisions` | pasta dos registros de decisão |
| `fluxo` | `sdd-*` | comando de cada etapa (no modo adaptado, os do projeto) |
| `portao.modo` | `aviso` | `aviso`, `bloqueio` ou `desligado` |
| `portao.livres` | — | padrões de arquivo que não passam pelo portão |
| `agora_max_caracteres` | 1500 | tamanho máximo da seção Agora |
| `comandos` | detectados | `lint`, `rapido`, `completo` e `timeout_s` usados pelo `check` e pelo pre-push |
| `agentes` | detectados | agentes do projeto por papel: `revisao`, `seguranca`, `testes` |
| `git.hooks` | `true` | liga `.githooks/` neste clone (sync e início de sessão) |
| `git.exigir_id_no_commit` | `false` | commit-msg exige um ID (RF-, T-, M-, NNN-feature) |
| `ci.portao_pr` | `aviso` | `aviso`, `bloqueio` ou `desligado` para PR com código e sem specs |
| `ci.rodar_comandos` | `false` | o CI também roda lint e testes do projeto (se o projeto não tem workflow próprio) |
| `regras_completas` | sim no modo kit, não no adaptado | carregar no Claude também princípios, comportamento e segurança do kit |

Depois de editar: `alicerce sync`.

## Projeto publicado como site estático
Pastas do kit não devem ir para a publicação: `.agents/`, `.alicerce/`, `.claude/`, `.githooks/`, `memory/`,
`specs/`. Se o deploy copia a raiz do repositório (Pages, Netlify, S3), coloque-as na lista de exclusão dele.

## Criar uma skill

1. `kit/.agents/skills/<nome>/SKILL.md` com frontmatter:
   ```yaml
   ---
   name: <nome>            # igual ao nome da pasta
   description: <o que faz>. Use quando <gatilhos concretos>.
   ---
   ```
   A descrição é o que decide quando o agente carrega a skill: seja específico nos gatilhos.
2. Corpo com menos de 200 linhas (o teste cobra). Detalhe longo vai para arquivos ao lado,
   referenciados pelo SKILL.md e lidos só quando preciso.
3. Se a skill gera artefato: template em `templates/` e regra em `templates/rules.json`.
4. Cite a skill em `AGENTS.md` se ela entra em alguma trilha (o índice é gerado sozinho).
5. Rode os testes e `alicerce sync` num projeto de teste.

## Criar uma regra de validação

Em `kit/.agents/templates/rules.json`, por tipo de artefato:

| Chave | Efeito |
|---|---|
| `required_sections` | headings que precisam existir (comparação por prefixo) |
| `required_ids` | prefixos que precisam aparecer ao menos uma vez (`RF`, `T`…) |
| `gherkin_for` + `id_heading` | cada bloco com aquele ID precisa de Dado/Quando/Então |
| `task_fields` | campos obrigatórios em cada `### T-NNN` |
| `result_values` | valores aceitos na seção Resultado |

## Atualizar uma integração externa

1. Revise o repositório de origem na versão nova.
2. Troque `ref` em `.agents/integrations.json` pela tag/commit revisado.
3. `alicerce ext install <nome>` → revise o diff no git → commit (inclui `.alicerce/lock.json`).

## Saúde contínua

- `alicerce doctor` no começo da semana ou no CI.
- `alicerce costs --dias 7` para ver se o cache está alto e onde os tokens vão.
- Seção "Agora" do estado grande demais? Mova para `memory/log.md`.
- Reveja `memory/constitution.md` a cada trimestre: princípio que ninguém segue vira ruído.
