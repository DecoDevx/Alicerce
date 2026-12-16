---
name: sdd-implement
description: Implementa UMA task aprovada (ou uma mudança da trilha rápida) com fidelidade à spec, normas do plano e salvaguardas, usando TDD quando houver lógica. Use quando pedirem para implementar, codar ou executar uma task T-NNN, ou quando o roteador indicar implementação.
---
# sdd-implement — uma task por vez

## Gate
`tasks.md` aprovado com task pendente, `quick.md` aprovado, ou mudança aberta em `mudancas.md`.
Na trilha completa, canvas aprovado. O hook `spec_gate` avisa (ou bloqueia, se configurado) edição de código sem isso.
Sem gate → pare e diga qual etapa falta. Não implemente "só um pouquinho" sem spec.

## Contexto mínimo (nesta ordem)
1. A task (só ela) em `tasks.md`.
2. Plano §6 Normas e §8 Segurança; canvas N e S se existir.
3. Arquivos listados na task. Outros arquivos só se a task exigir.

## Execução
1. Reescreva os critérios de aceite como verificações concretas (comando/teste).
2. **TDD quando houver lógica** (regra de negócio, parser, validação, cálculo):
   vermelho (teste falha pelo motivo certo) → verde (mínimo para passar) → refatorar sem quebrar.
   Config, migração, template, documentação: implementação direta + verificação manual.
3. Mudanças cirúrgicas (ver `principios.md` §3). Nada fora da task.
4. Comentário de rastreio só onde ajuda: `# RF-001` em testes; no código, apenas se o padrão do projeto pedir.
5. Rode `python .agents/bin/alicerce.py check` (specs + lint + testes do projeto, com os comandos de
   `.alicerce/config.json`). Itere até ficar verde. Testes escritos por agente do projeto (`agentes.testes`) primeiro, se houver.
6. Encontrou algo que a spec não cobre? **Pare e pergunte.** Se a resposta mudar requisito → `sdd-sync`.

## Fechamento
- Marque a task `Status: feita` em `tasks.md` (e no canvas O, se houver), ou feche a mudança com `alicerce mudanca <feature> --fechar M-NNN`.
- Chat: arquivos tocados (uma linha cada) + critérios verificados. Sem colar código.
- `alicerce log NNN implement "T-001 feita"`; `## Agora` → próxima task ou `sdd-review`.
- Fim de um bloco de tasks ou da feature → `sdd-review`.
