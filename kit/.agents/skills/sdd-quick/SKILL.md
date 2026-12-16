---
name: sdd-quick
description: Trilha rápida do SDD para bugs e ajustes pequenos — mini-spec em um arquivo (quick.md) com critério Gherkin, aprovação rápida e implementação. Use para correção de bug, ajuste de texto/configuração, refatoração local ou mudança de até um dia sem novo contrato nem novo modelo de dados.
---
# sdd-quick — pequeno, mas com spec

## Ajuste numa feature que já tem spec
Não crie pasta nova. Registre a mudança e implemente:
```
python .agents/bin/alicerce.py mudanca <feature> "<pedido>" --rf RF-NNN --criterio "Dado … Quando … Então …"
```
Se o ajuste muda comportamento descrito na spec: `alicerce bump` na spec, atualize o RF e peça o ok.
Ao entregar: `alicerce mudanca <feature> --fechar M-NNN` e `alicerce log`.

## Critério de entrada (todos)
≤ 1 dia · sem API/contrato novo · sem mudança de modelo de dados · sem dado sensível novo.
Falhou algum → recomende a trilha padrão (`sdd-specify`).

## Passos
1. `python .agents/bin/alicerce.py new <slug> --rapida` → `specs/NNN-slug/quick.md`.
2. Bug: reproduza primeiro (teste que falha ou passo a passo com evidência). Não corrija sem reproduzir.
3. Preencha quick.md: problema, RF-001 com Gherkin, arquivos, verificação, fora do escopo. Salve.
4. `alicerce validate` → mostre o resumo em 3 linhas e peça "ok". → `alicerce approve`.
5. Implemente seguindo `sdd-implement` (TDD se houver lógica).
6. `alicerce check` verde; depois `sdd-review` em modo enxuto (critérios + segurança + conformidade).
7. Log e state em uma linha cada.
