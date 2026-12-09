---
name: sdd-docs
description: Gera ou atualiza documentação para humanos a partir dos artefatos SDD — README, changelog, release notes, descrição de PR, guia de uso — e passa o texto pela skill humanizer. Use ao concluir uma feature, preparar release ou PR, ou quando pedirem documentação, changelog ou texto para stakeholders.
---
# sdd-docs — texto que gente lê

## Fontes
Spec (Contexto, RF), plano (Visão Técnica, Contratos), review (Resultado), `memory/log.md`, `git log`.
Nunca invente funcionalidade que não está em spec aprovada e implementada.

## Saídas comuns
| Pedido | Onde | Conteúdo |
|---|---|---|
| Changelog | `CHANGELOG.md` | Keep a Changelog: Adicionado/Alterado/Corrigido/Removido, com ID da feature |
| PR | resposta ou `gh pr create` | o que muda, por quê, RFs, como testar, riscos |
| README | `README.md` | o que é, como instalar, como usar, como contribuir |
| Release notes | `docs/releases/<versao>.md` | para usuário final, sem jargão |

## Humanizer (obrigatório)
Depois de escrever, aplique a skill `humanizer` ao texto. Preserve: comandos, caminhos, IDs, números,
nomes de produto e versões. Se a skill não estiver instalada, siga o fallback em `comportamento.md`.
