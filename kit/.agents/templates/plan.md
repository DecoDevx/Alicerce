---
artefato: plan
feature: {{FEATURE}}
versao: 1
status: rascunho
baseado_em: [spec@1]
---
# Plano técnico — {{FEATURE_TITLE}}

## 1. Visão Técnica
_Resumo em 3–5 linhas: o que muda no sistema e por quê._

## 2. Decisões
| Decisão | Alternativas descartadas | DR |
|---|---|---|
| _ex.: fila para processamento assíncrono_ | _síncrono_ | ADR-001 |

## 3. Modelo de Dados
_Entidades novas/alteradas, campos, relacionamentos, migrações. Diagrama Mermaid se ajudar._

## 4. Contratos
_APIs, eventos, arquivos trocados. Para cada um: entrada, saída, erros. Integração indisponível → mock marcado PENDENTE._

## 5. Arquitetura
_Componentes tocados, fluxo principal, dependências externas._

## 6. Normas aplicáveis
_Trechos dos guidelines que valem para ESTA feature (copie só o necessário, com link)._

## 7. Testes
| Nível | O que cobre | Ferramenta |
|---|---|---|
| Unitário | regras RN-xxx | _ex.: pytest_ |

## 8. Segurança e Observabilidade
_Ameaças relevantes, validações, autorização, logs e métricas._

## 9. Rastreabilidade
| RF | Componentes | Testes |
|---|---|---|
| RF-001 | _módulo_ | _teste_ |

## 10. Riscos e Questões em Aberto
- _nenhum_
