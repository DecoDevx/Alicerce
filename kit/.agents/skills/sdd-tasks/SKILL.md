---
name: sdd-tasks
description: Quebra spec e plano aprovados em tasks atômicas, auto-contidas, ordenadas por dependência e com paralelismo marcado (tasks.md). Use depois que o plano for aprovado ou quando pedirem backlog, quebra de tarefas ou planejamento de implementação.
---
# sdd-tasks — passos executáveis

## Gate
`spec.md` e `plan.md` com `status: aprovado` e sem stale (`alicerce validate --feature NNN`).

## Regras de quebra
- Uma task = uma unidade revisável (ideal ≤ 4h, máximo 1 dia). [G] tem que ser quebrada.
- Auto-contida: quem implementa lê **só a task + plano §6** e consegue trabalhar.
- Ordem: fundação (modelo, migração, contratos) → lógica → interface → integração → testes de ponta a ponta.
- Marque paralelismo (`T-003 ∥ T-004`) quando não há arquivo nem dependência em comum.
- Task de teste não fica toda no fim: cada task traz seus próprios critérios verificáveis.
- Mock `PENDENTE` no plano → task explícita de substituição.

## Escrita (template `tasks.md`)
Campos obrigatórios por task: `RF`, `Depende de`, `Arquivos`, `Fazer`, `Normas`, `Critérios de aceite`, `Status`.
IDs `T-NNN` sequenciais. `baseado_em: [spec@v, plan@v]`.
Pergunte ao usuário só: restrições de ordem externas, granularidade preferida, prazos.

## Trilha completa
Preencha a dimensão **O** do canvas com a lista ordenada.

## Gate de saída
`alicerce validate` + `alicerce trace NNN` (todo RF Must coberto por ≥ 1 task) → aprovação →
`alicerce approve specs/NNN/tasks.md`. Trilha completa → `sdd-analyze NNN` antes de implementar.

## Handoff
State (`Agora`: próxima task) + log. Próximo: `sdd-implement NNN T-001`.
