---
name: sdd-analyze
description: Análise cruzada e somente leitura entre spec, plano, tasks e canvas de uma feature — cobertura de requisitos, contradições, termos inconsistentes, versões desatualizadas e violações da constituição. Use antes de implementar na trilha completa, quando artefatos mudaram, ou quando pedirem para checar consistência ou rastreabilidade.
---
# sdd-analyze — os artefatos contam a mesma história?

Não edita nada. Produz relatório e recomenda qual skill corrige cada achado.

## 1. Checagens automáticas
```
python .agents/bin/alicerce.py validate --feature NNN
python .agents/bin/alicerce.py trace NNN
```
Cobrem: seções obrigatórias, IDs, Gherkin, placeholders, stale (`baseado_em` antigo), RF sem plano/task.

## 2. Checagens semânticas (você)
- **Contradição**: plano decide algo que a spec proíbe; task faz algo fora do escopo.
- **Terminologia**: mesmo conceito com nomes diferentes entre artefatos.
- **Lacuna**: RNF sem estratégia no plano; RN sem teste; contrato sem tratamento de erro.
- **Constituição**: algum princípio inegociável violado?
- **Excesso**: task ou componente sem RF de origem (sinal de escopo inventado).

## 3. Relatório (no chat, compacto)
Tabela: `Severidade | Artefato:seção | Achado | Corrigir com`. Severidade CRÍTICO bloqueia implementação.
Para análise longa, delegue ao subagente `spec-reviewer` e traga só o resumo.
