---
artefato: spec
feature: 001-recuperar-senha
versao: 1
status: aprovado
baseado_em: []
---
# Spec — Recuperar senha por e-mail

## 1. Contexto
**Problema:** quem esquece a senha abre chamado no suporte e espera, em média, 2 dias para voltar a usar o sistema.
**Quem sofre:** clientes finais e a equipe de suporte, que recebe cerca de 40 chamados por semana só disso.
**Valor esperado / métrica de sucesso:** 80% das recuperações concluídas sem suporte em até 30 dias após o lançamento.

## 2. Requisitos Funcionais

### RF-001 — Solicitar link de recuperação
**Prioridade:** Must
Como cliente, quero informar meu e-mail e receber um link de recuperação, para voltar a acessar minha conta.

```gherkin
Cenário: e-mail cadastrado
  Dado que existe uma conta ativa com o e-mail "ana@exemplo.com"
  Quando eu solicito a recuperação para "ana@exemplo.com"
  Então recebo um e-mail com link válido por 30 minutos
  E vejo a mensagem "Se o e-mail estiver cadastrado, você receberá um link"

Cenário: e-mail não cadastrado
  Dado que não existe conta com o e-mail "x@exemplo.com"
  Quando eu solicito a recuperação para "x@exemplo.com"
  Então vejo a mesma mensagem do cenário anterior
  E nenhum e-mail é enviado
```

### RF-002 — Definir nova senha
**Prioridade:** Must
Como cliente, quero definir uma nova senha pelo link recebido, para concluir a recuperação.

```gherkin
Cenário: link válido
  Dado que tenho um link de recuperação emitido há 10 minutos
  Quando defino uma senha que atende à política
  Então a senha é trocada, o link é invalidado e minhas sessões abertas são encerradas

Cenário: link expirado ou já usado
  Dado que tenho um link emitido há 31 minutos ou já utilizado
  Quando tento abri-lo
  Então vejo "Link expirado" e a opção de pedir outro
```

## 3. Requisitos Não-Funcionais
| ID | Categoria | Requisito | Métrica |
|---|---|---|---|
| RNF-001 | Segurança | Limitar solicitações por e-mail e por IP | máx. 5 por hora |
| RNF-002 | Desempenho | Resposta da solicitação | p95 < 500 ms (envio do e-mail é assíncrono) |

## 4. Regras de Negócio
| ID | Regra | RF relacionados |
|---|---|---|
| RN-001 | Link expira em 30 minutos e vale para um uso | RF-001, RF-002 |
| RN-002 | Resposta idêntica para e-mail cadastrado ou não (não revelar cadastro) | RF-001 |

## 5. Fora do Escopo
- Recuperação por SMS
- Troca de e-mail da conta

## 6. Questões em Aberto
- nenhuma
