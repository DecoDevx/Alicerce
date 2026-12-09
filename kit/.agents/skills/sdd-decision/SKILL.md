---
name: sdd-decision
description: Registra uma decisão duradoura como Decision Record — ADR (arquitetura), BDR (negócio), SDR (segurança) ou DDR (design) — com contexto, opções, decisão e consequências, e atualiza o índice. Use quando houver escolha com trade-off real, quando alguém perguntar "por que fizemos assim", ou quando outra skill pedir um DR.
---
# sdd-decision — decisões que precisam ser lembradas

## Quando NÃO criar
Escolha óbvia, reversível em minutos, ou já coberta por guideline. DR demais vira ruído.

## Passos
1. Tipo: ADR técnico · BDR negócio/escopo · SDR segurança · DDR design/UX.
2. Número: maior existente do tipo em `docs/decisions/` + 1 (`ADR-003`).
3. Arquivo `docs/decisions/<ID>-<titulo-curto>.md` (template `decision.md`). Pelo menos duas opções reais.
4. `status: proposta` → usuário confirma → `aceita`. Substituída → `substituida por <ID>`.
5. Adicione linha no índice `docs/decisions/README.md` e cite o ID no artefato que originou (plano §2, review…).
6. Princípio novo para todo o projeto → também em `memory/constitution.md`.
