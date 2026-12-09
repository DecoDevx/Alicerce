---
artefato: plan
feature: 001-recuperar-senha
versao: 1
status: aprovado
baseado_em: [spec@1]
---
# Plano técnico — Recuperar senha por e-mail

## 1. Visão Técnica
Novo módulo `auth/recovery` com dois endpoints. Token aleatório de 32 bytes, guardado só como hash.
E-mail sai pela fila existente de notificações.

## 2. Decisões
| Decisão | Alternativas descartadas | DR |
|---|---|---|
| Guardar só o hash SHA-256 do token | token em texto puro | SDR-001 |

## 3. Modelo de Dados
Tabela `password_reset_tokens`: `id`, `user_id` (FK), `token_hash` (único), `expires_at`, `used_at` (nulo).
Migração nova, reversível.

## 4. Contratos
- `POST /auth/recovery` `{email}` → 202 sempre (RN-002); 429 ao exceder RNF-001.
- `POST /auth/recovery/confirm` `{token, password}` → 204; 410 se expirado/usado; 422 se a senha não atende à política.

## 5. Arquitetura
Controller → `RecoveryService` → `TokenRepository`; envio via `NotificationQueue`. Rate limit no middleware existente.

## 6. Normas aplicáveis
- Erros no envelope padrão (`docs/guidelines/api.md` §Erros).
- Serviços sem acesso direto ao ORM fora do repositório (`docs/guidelines/arquitetura.md` §Dependências).

## 7. Testes
| Nível | O que cobre | Ferramenta |
|---|---|---|
| Unitário | RN-001, RN-002, expiração | pytest |
| Integração | RF-001 e RF-002 ponta a ponta | pytest + banco de teste |

## 8. Segurança e Observabilidade
Comparação de hash em tempo constante; log do evento sem e-mail nem token; métrica `recovery_requests_total`.

## 9. Rastreabilidade
| RF | Componentes | Testes |
|---|---|---|
| RF-001 | RecoveryService.request, NotificationQueue | test_request_* |
| RF-002 | RecoveryService.confirm, TokenRepository | test_confirm_* |

## 10. Riscos e Questões em Aberto
- Atraso na fila de e-mail acima de 5 min reduz a utilidade do link: monitorar.
