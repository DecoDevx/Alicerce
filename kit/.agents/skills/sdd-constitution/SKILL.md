---
name: sdd-constitution
description: Define a constituição e os guidelines técnicos de um projeto novo por entrevista curta (stack, arquitetura, código, testes, segurança, observabilidade, git, design). Use no início de um projeto greenfield, ao adicionar um novo sistema ao workspace, ou quando pedirem para revisar princípios e padrões técnicos.
---
# sdd-constitution — princípios e guidelines (greenfield)

## Regras da entrevista
- Uma pergunta por vez. Ofereça uma recomendação com justificativa curta em cada pergunta.
- Pule o que já estiver decidido em `memory/constitution.md` ou `docs/guidelines/`.
- Aceite "decida você": escolha o padrão mais simples e popular da stack e registre como suposição.

## Módulos (pule os que não se aplicam)
A. Propósito e usuários · B. Stack (linguagem, framework, banco, infra, versões)
C. Arquitetura (padrão, camadas, pastas, regras de dependência) · D. Código (nomes, erros, lint/format)
E. Testes (pirâmide, ferramentas, cobertura mínima, comando) · F. API (estilo, versionamento, erros, paginação)
G. Segurança (autenticação, autorização, segredos, dados pessoais/LGPD) · H. Observabilidade (logs, métricas)
I. Git (branches, commits, PR, CI) · J. Design/UI (só se houver interface)

## Saída
1. `docs/guidelines/<arquivo>.md` por módulo (template `guideline.md`), salvando ao fim de cada módulo.
2. `memory/constitution.md`: Propósito, 5–9 princípios inegociáveis verificáveis, resumo da stack, DoD.
3. Decisões com trade-off real → `sdd-decision` (ADR/SDR).
4. `memory/state.md`: Sistemas → guidelines `ok`; `## Agora` → próximo: primeira feature.
5. `CLAUDE.md`: preencha Comandos (instalar, testar, rodar) e Convenções. Curto; nada de estado ou histórico.
6. Se o kit estiver no Claude Code, sugira `claude-code-setup` depois que houver código.
