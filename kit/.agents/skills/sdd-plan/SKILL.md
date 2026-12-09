---
name: sdd-plan
description: Transforma uma spec aprovada em plano técnico (plan.md) — decisões de arquitetura, modelo de dados, contratos, normas aplicáveis dos guidelines, estratégia de testes, segurança e matriz de rastreabilidade RF → componentes → testes. Na trilha completa gera também o REASONS canvas. Use depois que a spec for aprovada ou quando pedirem techspec, arquitetura ou desenho técnico de uma feature.
---
# sdd-plan — o COMO

## Gate de entrada
- `specs/NNN/spec.md` com `status: aprovado`. Senão, pare e indique `sdd-specify`/`sdd-clarify`.
- `docs/guidelines/` preenchido. Senão, indique `sdd-constitution` ou `sdd-onboard`.
- No Claude Code, trabalhe em **Plan Mode** até a aprovação.

## Contexto (leia só o necessário)
Spec inteira · `docs/guidelines/stack.md` e `arquitetura.md` · demais guidelines só se a feature tocar o tema ·
`docs/CODEBASE_MAP.md` para localizar onde a mudança entra. Busca ampla no código → subagente `explorer`.
Decisão arquitetural difícil → subagente `architect`. Modelo de dados não trivial → `database`.

## Perguntas técnicas
Só o que guidelines e código não respondem. Uma por vez, com recomendação.
Integração indisponível → proponha contrato mock marcado `PENDENTE` + task de substituição.

## Escrita (template `.agents/templates/plan.md`, salve a cada seção)
- §2 Decisões: toda escolha com alternativa real descartada → `sdd-decision` (ADR/SDR/DDR) e link.
- §6 Normas: **copie só os trechos dos guidelines que valem para esta feature**, com link. Assim
  `sdd-implement` não relê guidelines inteiros (economia de tokens).
- §9 Rastreabilidade: todo RF da spec aparece. Confirme com `alicerce trace NNN`.
- `baseado_em: [spec@<versão atual>]`.

## Trilha completa: canvas
Crie `specs/NNN/canvas.md` (template `canvas.md`) preenchendo R, E, A, S, N a partir de spec e plano.
O e Salvaguardas entram em `sdd-tasks` e `sdd-review`.

## Gate de saída
`alicerce validate specs/NNN/plan.md` e `alicerce trace NNN` sem erro → revisão independente opcional
pelo subagente `spec-reviewer` → aprovação do usuário → `alicerce approve specs/NNN/plan.md`.

## Handoff
State + `alicerce log NNN plan "vN aprovado"`. Próximo: `sdd-tasks NNN`.
