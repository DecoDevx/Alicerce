---
name: sdd
description: Roteador do SDD. Lê o estado do projeto, escolhe a trilha (rápida, padrão, completa) e indica ou inicia a próxima etapa. Use no início de qualquer sessão sem tarefa clara, quando o usuário pedir "status", "próximo passo", "por onde começo", ou descrever um trabalho novo sem dizer qual etapa rodar.
---
# sdd — roteador

## Passos
1. Leia `memory/state.md` (seção `## Agora` e tabela Features). Não leia mais nada ainda.
2. Classifique a situação:
   | Situação | Ação |
   |---|---|
   | `memory/constitution.md` com Propósito vazio e código existente | `sdd-onboard` |
   | `memory/constitution.md` com Propósito vazio e repositório vazio | `sdd-constitution` |
   | Pedido novo do usuário | escolher trilha (abaixo) e rodar a 1ª etapa |
   | Feature em andamento | próxima etapa da tabela de fluxo |
3. Escolha da trilha — pergunte só se não der para inferir:
   - **Rápida**: correção ou ajuste pequeno, sem contrato/modelo de dados novo, ≤ 1 dia → `sdd-quick`.
   - **Padrão**: feature normal → `sdd-specify`.
   - **Completa**: várias integrações, dados sensíveis, regulatório, migração → `sdd-specify` com `--completa`
     (ativa clarify, analyze, canvas, sync obrigatórios). Migração de legado → também `sdd-migrate`.
4. Antes de avançar de etapa, confira o gate: artefato anterior com `status: aprovado` e
   `python .agents/bin/alicerce.py validate --feature <NNN>` sem erro.

## Fluxo por trilha
```
rápida:   quick → implement → review
padrão:   specify → plan → tasks → implement (por task) → review
completa: specify → clarify → plan (+canvas) → tasks → analyze → implement → sync → review
```

## Saída
Uma linha: situação atual + próximo comando sugerido. Se o usuário já deu a tarefa, execute a etapa.
Ao concluir qualquer etapa, feche com o checkpoint da skill `sdd-sessao`.
