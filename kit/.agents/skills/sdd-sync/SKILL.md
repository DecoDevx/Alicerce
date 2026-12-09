---
name: sdd-sync
description: Detecta divergência entre especificação (spec, plano, canvas) e o código implementado e resolve uma de cada vez — atualizar a spec, reverter o código ou aceitar com justificativa — registrando em deviations.md. Use quando o código evoluiu diferente do planejado, depois de hotfix, quando a implementação revelou requisito novo, ou periodicamente em projetos spec-anchored.
---
# sdd-sync — manter spec e código juntos

## 1. Detecção
Compare o diff (desde o último sync/review) com spec, plano §3–§5 e canvas (E, A, S, N, Salvaguardas):
entidade/campo novo, dependência nova, fluxo diferente, regra de negócio alterada, salvaguarda violada,
comportamento sem RF de origem. Não invente divergência para seção vazia.

## 2. Decisão — uma divergência por vez
Mostre: onde, o que a spec diz, o que o código faz. Ofereça:
- **Atualizar spec** — o código está certo. `alicerce bump` no artefato, edite, peça reaprovação.
  Mudou spec → plano/tasks ficam stale; avise.
- **Reverter código** — a spec está certa. Descreva o ajuste (não edite código de produção nesta skill).
- **Aceitar com justificativa** — temporário e consciente. Registre prazo.

## 3. Registro
`specs/NNN/deviations.md` (template `deviations.md`), uma linha por divergência (`DEV-NNN`).
Decisão de impacto duradouro → `sdd-decision`.

## Fechamento
`alicerce validate --feature NNN` · state + log ("sync: N divergências, X spec / Y código / Z aceitas").
