---
artefato: spec
feature: {{FEATURE}}
versao: 1
status: rascunho
baseado_em: []
---
# Spec — {{FEATURE_TITLE}}

## 1. Contexto
**Problema:** _(dor concreta, sem jargão técnico)_
**Quem sofre:** _(personas)_
**Valor esperado / métrica de sucesso:** _(mensurável)_

## 2. Requisitos Funcionais
<!-- Um bloco por RF. ID sequencial, prioridade MoSCoW, Gherkin obrigatório. -->

### RF-001 — {{TITULO}}
**Prioridade:** Must
Como _persona_, quero _ação_, para _objetivo_.

```gherkin
Cenário: _nome_
  Dado que _contexto_
  Quando _ação_
  Então _resultado observável_
```

## 3. Requisitos Não-Funcionais
| ID | Categoria | Requisito | Métrica |
|---|---|---|---|
| RNF-001 | Desempenho | _ex.: resposta da busca_ | _p95 < 300 ms_ |

## 4. Regras de Negócio
| ID | Regra | RF relacionados |
|---|---|---|
| RN-001 | _regra_ | RF-001 |

## 5. Fora do Escopo
- _o que explicitamente NÃO será feito agora_

## 6. Questões em Aberto
- _nenhuma_ ou `Q-001: pergunta — responsável`
