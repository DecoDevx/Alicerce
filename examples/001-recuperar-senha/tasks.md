---
artefato: tasks
feature: 001-recuperar-senha
versao: 1
status: aprovado
baseado_em: [spec@1, plan@1]
---
# Tasks — Recuperar senha por e-mail

## Resumo
- Total: 3 tasks · Paralelizáveis: T-002 ∥ T-003 depois de T-001
- Ordem sugerida: T-001 → (T-002 ∥ T-003)

## Tasks

### T-001 — Migração e repositório de tokens [P]
- **RF:** RF-001, RF-002
- **Depende de:** —
- **Arquivos:** `migrations/0042_password_reset_tokens.py` (criar), `auth/recovery/repository.py` (criar)
- **Fazer:**
  - [ ] Criar tabela conforme plano §3
  - [ ] Repositório com `create`, `find_valid_by_hash`, `mark_used`
- **Normas:** plano §6 (repositório)
- **Critérios de aceite:**
  - [ ] Migração sobe e desce sem erro
  - [ ] `find_valid_by_hash` ignora token expirado ou usado (teste)
- **Status:** pendente

### T-002 — Solicitar recuperação [M]
- **RF:** RF-001
- **Depende de:** T-001
- **Arquivos:** `auth/recovery/service.py`, `auth/recovery/routes.py`
- **Fazer:**
  - [ ] Endpoint `POST /auth/recovery` com resposta 202 idêntica (RN-002)
  - [ ] Rate limit RNF-001
- **Normas:** plano §6
- **Critérios de aceite:**
  - [ ] Cenários Gherkin do RF-001 passam
  - [ ] 6ª solicitação na mesma hora retorna 429
- **Status:** pendente

### T-003 — Confirmar nova senha [M]
- **RF:** RF-002
- **Depende de:** T-001
- **Arquivos:** `auth/recovery/service.py`, `auth/recovery/routes.py`
- **Fazer:**
  - [ ] Endpoint `POST /auth/recovery/confirm`
  - [ ] Invalidar token e encerrar sessões
- **Normas:** plano §6
- **Critérios de aceite:**
  - [ ] Cenários Gherkin do RF-002 passam
- **Status:** pendente
