# Fluxos

## Escolha da trilha

| Pergunta | Sim → |
|---|---|
| Cabe em um dia, sem contrato novo, sem mudança no modelo de dados, sem dado sensível novo? | **Rápida** |
| Envolve várias integrações, dado sensível, regra regulatória ou migração de legado? | **Completa** |
| Nenhuma das anteriores | **Padrão** |

A skill `sdd` decide sozinha quando o pedido deixa claro; senão faz uma pergunta.

## Trilha rápida

```
sdd-quick ──► quick.md (problema, RF-001 + Gherkin, arquivos, verificação)
   │  validate + "ok" do usuário + approve
   ▼
sdd-implement (TDD se houver lógica) ──► sdd-review enxuto ──► log
```

Bug sempre começa reproduzido: teste que falha ou passo a passo com evidência.

## Dentro e fora da IA

| Momento | Dentro da IA (Claude Code) | Fora da IA (qualquer pessoa ou ferramenta) |
|---|---|---|
| Pedido chega | roteador indica a trilha se não há item de trabalho | — |
| Edição de código | portão da spec (aviso ou bloqueio) | — |
| Fim da resposta | lembra checkpoint e `alicerce check` se faltou | — |
| `git commit` | — | pre-commit: segredo e spec inválida barram |
| `git push` | — | pre-push: `alicerce check` (lint e testes do projeto) |
| Pull request | — | `alicerce ci`: specs, rastreio, integrações e portão do PR |

O mesmo `alicerce check` serve para a IA declarar pronto, para o push e (sem os testes) para o CI.

## Ajuste numa feature que já existe (mudança)

Pedido pequeno sobre algo já especificado não precisa de pasta nova nem do fluxo inteiro:

```
alicerce mudanca 002-pre "barra de filtros fixa" --rf RF-004 --criterio "Dado … Quando … Então …"
   → specs/002-pre/mudancas.md  ### M-007 … Status: aberta
implementar (o portão libera porque há mudança aberta)
alicerce mudanca 002-pre --fechar M-007  +  alicerce log …
```

Se o ajuste muda um comportamento escrito na spec, atualize o RF (`alicerce bump`) no mesmo PR.

## Portão da spec

O hook `spec_gate` olha a feature ativa (`memory/state.md › Agora`) antes de cada edição de código:

| Há item de trabalho? | `portao.modo: aviso` (padrão) | `portao.modo: bloqueio` |
|---|---|---|
| task pendente aprovada, quick aprovado ou mudança aberta | segue | segue |
| não | segue e avisa a IA uma vez por sessão | a edição é negada com o motivo |

Specs, docs, memória e arquivos `.md` nunca passam pelo portão. Para liberar outras pastas: `portao.livres`.

## Projeto que já tem SDD próprio (modo adaptado)

`alicerce adaptar` (automático no init/update) lê o projeto e grava em `.alicerce/config.json`:

| Detecta | Exemplo |
|---|---|
| pasta de funcionalidades | `specs/funcionalidades/{NNN}-*` |
| nomes dos arquivos | `spec.md`, `plano.md`, `tarefas.md`, `estado.md` |
| pasta de decisões | `specs/adr` |
| comandos de cada etapa | `/especificar`, `/planejar`, `/tarefas`, `/implementar`, `/conferir-spec`, `/entregar` |

As regras geradas dizem à IA para seguir o fluxo do projeto, que prevalece em conflito. O kit fica com sessão,
estado, segurança, portão e verificação. `alicerce new` é recusado (a feature nasce pelo comando do projeto).

## Trilha padrão

| Etapa | Entrada | Saída | Gate para seguir |
|---|---|---|---|
| `sdd-specify` | pedido + constituição | `spec.md` (RF com Gherkin, RNF com métrica, RN, fora do escopo) | validate ok + aprovação humana |
| `sdd-plan` | spec aprovada + guidelines | `plan.md` (decisões, dados, contratos, **normas citadas**, testes, rastreabilidade) | validate + trace + aprovação |
| `sdd-tasks` | spec + plano | `tasks.md` (T-NNN auto-contidas, dependências, paralelismo) | validate + trace (todo RF Must com task) + aprovação |
| `sdd-implement` | **uma** task + plano §6/§8 | código + testes; task marcada `feita` | testes e lint passando |
| `sdd-review` | diff + task + plano | `review-*.md` (critérios, segurança, qualidade, conformidade) | nenhum CRÍTICO |
| `sdd-docs` | artefatos + git log | changelog, PR, README (passados pelo humanizer) | — |

## Trilha completa (acrescenta)

- `sdd-clarify` depois da spec: até 5 perguntas por rodada, ordenadas por impacto; `--checklist` gera os
  "testes unitários" da spec.
- `canvas.md` (REASONS) no plano: R, E, A, S, N preenchidos por `sdd-plan`; O por `sdd-tasks`;
  Salvaguardas por `sdd-review`. Serve de prompt executável para implementação em paralelo.
- `sdd-analyze` antes de implementar: contradições, terminologia, lacunas, violação da constituição.
- `sdd-sync` depois de implementar: divergências spec ↔ código resolvidas uma a uma, registradas em `deviations.md`.
- `sdd-decision` sempre que houver trade-off real.
- `sdd-migrate` quando há legado: mapeamento legado → novo e testes de paridade.

## Projeto existente (brownfield)

```
init ──► sdd-onboard
          1. mapa do código (cartographer ou explorer) → docs/CODEBASE_MAP.md
          2. diagnóstico em 15 linhas
          3. guidelines DESCRITIVOS (o que o código já faz) + exceções conhecidas
          4. claude-code-setup → automações recomendadas
          5. specs de base (000-*) só para o que for crítico
       ──► segue pelas trilhas normais
```

O objetivo é chegar a **spec-anchored** (código e spec andando juntos) sem reescrever nada.

## Versões e desatualização

Todo artefato tem `versao`, `status` e `baseado_em`:

```yaml
artefato: plan
versao: 2
status: aprovado
baseado_em: [spec@3]
```

Mudou a spec? `alicerce bump specs/001-x/spec.md` → versão 4, volta a `rascunho`, e o CLI avisa que
`plan.md` e `tasks.md` ficaram desatualizados. `validate` e o CI falham até que sejam revisados.

## Sessões (organização da própria IA)

O trabalho vive nos arquivos; o chat é descartável. Cada etapa roda numa sessão própria:

```
sessão nova ──► hook injeta "Agora" + nomeia "SDD · 001-login · plan"
   │  trabalho da etapa (status line mostra % de contexto)
   │  ≥ 70% de contexto ou etapa concluída
   ▼
checkpoint: alicerce agora --etapa … --proximo …  +  alicerce log …
   ▼
/clear ou sessão nova ──► retoma do "Próximo passo" sem reler a conversa
```

- Compactação automática não perde o fio: o hook `pre_compact.py` diz ao resumo o que manter.
- Esqueceu o checkpoint? O hook `stop_guard.py` lembra uma vez quando uma spec mudou depois do último registro.
- Outra IA ou chat sem hooks: `alicerce handoff` gera o texto de retomada.
- Tasks paralelas (`∥`): uma sessão por task, cada uma no seu worktree.

## Quem faz o quê

| Papel | Etapas | Subagente de apoio |
|---|---|---|
| PO / negócio | specify, clarify, aprovação da spec | designer (telas) |
| Arquiteto / tech lead | constitution, plan, decision, aprovação do plano | architect, database |
| Dev + IA | tasks, implement, sync | explorer, qa |
| Revisor | review, analyze | security, qa, spec-reviewer |
