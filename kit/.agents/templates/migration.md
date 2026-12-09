---
artefato: migration
feature: {{FEATURE}}
versao: 1
status: rascunho
baseado_em: [spec@1]
---
# Estratégia de migração — {{FEATURE_TITLE}}

## 1. Legado
_Sistema, stack, local do código, quem conhece._

## 2. Estratégia
_Big bang | strangler fig | paralelo com comparação | por módulo. Justificativa e rollback._

## 3. Mapeamento legado → novo
| Legado (arquivo/função) | Comportamento | Novo (componente) | RF | Paridade |
|---|---|---|---|---|

## 4. Testes de paridade
_Mesma entrada no legado e no novo, saídas comparadas. Conjunto de dados, tolerâncias, onde rodam._

## 5. Comportamentos que mudam de propósito
_Cada um com BDR/ADR._

## 6. Corte e desligamento
_Critérios de go/no-go, janela, plano de volta._
