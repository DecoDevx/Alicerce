---
name: sdd-migrate
description: Planeja e conduz migração de sistema legado para nova stack ou arquitetura com SDD — estratégia, mapeamento legado → novo, testes de paridade e plano de corte. Use quando a feature envolver reescrever, portar ou substituir código existente, ou quando pedirem migração, modernização ou strangler.
---
# sdd-migrate — o legado é a referência

Roda junto da trilha completa: spec descreve o comportamento que deve ser preservado (ou mudado de propósito).

## 1. Entender o legado
Mapa do legado (cartographer ou `explorer`) restrito ao escopo. Liste entradas, saídas, efeitos colaterais,
regras escondidas (validações, arredondamentos, fusos, encoding) e dados reais de exemplo.

## 2. Estratégia (`specs/NNN/migration.md`, template `migration.md`)
Escolha com o usuário: big bang · strangler fig · execução paralela com comparação · por módulo.
Registre ADR com rollback.

## 3. Mapeamento
Tabela legado → novo com RF de origem. Cada linha tem status de paridade:
`igual` (testado) · `muda de propósito` (BDR) · `descartado` (justificado).

## 4. Testes de paridade
Mesma entrada nos dois sistemas, saídas comparadas automaticamente. Inclua casos de borda tirados de produção
(anonimizados). Vira task explícita em `sdd-tasks` e critério de aceite em `sdd-review`.

## 5. Ajustes nas outras skills
- `sdd-plan`: §4 Contratos com compatibilidade; §10 riscos de dados.
- `sdd-review`: categoria extra "Paridade" — comportamento difere do legado sem BDR = CRÍTICO.
- Corte: critérios go/no-go e plano de volta em §6 do migration.md.
