---
name: sdd-review
description: Revisa o código implementado contra critérios de aceite, spec, plano, guidelines e segurança (OWASP), gera review.md e extrai salvaguardas para as próximas tasks. Use depois de implementar uma task ou feature, antes de merge, ou quando pedirem code review.
---
# sdd-review — confere antes de juntar

## Escopo
Diff da task/feature (`git diff` contra a branch base). Leia a task, plano §6–§8 e canvas S.
Revisão grande → delegue partes ao subagente `security` e `qa`; revisor não deve ser o mesmo contexto
que implementou quando o risco for alto.

## Agentes e verificação
- Rode `python .agents/bin/alicerce.py check --completo` primeiro; check vermelho = REPROVADO.
- Use os agentes do projeto listados em `.alicerce/config.json › agentes` (revisão, segurança, testes) além dos
  do kit. Segurança é obrigatória quando o diff toca autenticação, cripto, permissões ou dados pessoais.
- Rodadas seguintes: revise só o `git diff` desde a revisão anterior.

## Categorias (todas obrigatórias)
1. **Critérios de aceite**: cada Gherkin tem teste e o teste verifica o "Então".
2. **Segurança**: validação de entrada, injeção (SQL/comando/caminho), authn/authz, segredos, logs com dado sensível,
   dependências novas (versão fixa, CVE). Nunca pule.
3. **Qualidade**: simplicidade, mudanças cirúrgicas, nomes conforme normas, erros tratados com contexto.
4. **Conformidade**: abordagem, modelo de dados e contratos iguais ao plano; nada fora do escopo.
5. **Observabilidade**: logs/métricas previstos no plano.

## Saída
`specs/NNN/review-<task|feature>.md` (template `review.md`). Finding: `[SEVERIDADE] arquivo:linha — problema → recomendação`.
Resultado: APROVADO | APROVADO COM RESSALVAS | REPROVADO (qualquer CRÍTICO = reprovado).
Salvaguardas aprendidas → seção própria e, na trilha completa, dimensão S do canvas.
Dívida técnica aceita conscientemente → `sdd-decision` (ADR).

## Fechamento
`alicerce validate` no review · state + log. Reprovado → lista exata do que corrigir.
Feature concluída e aprovada → sugira `sdd-docs` (changelog/PR) e marque a feature como `concluída`.
