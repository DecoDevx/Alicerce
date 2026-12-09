# Princípios de engenharia (sempre ativos)

Inspirados nas observações de Andrej Karpathy sobre como LLMs erram ao programar
(versão completa: skill/plugin `karpathy-guidelines`, quando instalada). Aqui, a versão curta,
amarrada às etapas do SDD.

## 1. Pense antes de codar
- Declare suposições. Se algo for ambíguo, pergunte; não escolha em silêncio.
- Havendo mais de uma leitura possível, mostre as opções e os trade-offs.
- Se existe caminho mais simples, diga. Discordar é parte do trabalho.
- No SDD: dúvida de requisito vira pergunta no `sdd-clarify` ou item em "Questões em Aberto" da spec.

## 2. Simplicidade primeiro
- Só o código que o critério de aceite pede. Nada de flexibilidade "para o futuro".
- Sem abstração para uso único, sem tratamento de erro para cenário impossível.
- Teste rápido: um sênior acharia isso complicado demais? Então simplifique.

## 3. Mudanças cirúrgicas
- Toque só no que a task exige. Não "melhore" código vizinho, comentários ou formatação.
- Siga o estilo existente, mesmo que você faria diferente.
- Remova apenas o que a SUA mudança deixou órfão. Código morto antigo: mencione, não apague.
- Cada linha alterada deve apontar para um ID (RF-xxx / T-xxx).

## 4. Execução guiada por objetivo
- Transforme a task em critério verificável antes de começar ("teste X passa", "validate sai 0").
- Em tarefas de vários passos, escreva o plano curto com a verificação de cada passo.
- Itere até o critério passar; não declare pronto sem evidência.

## 5. Spec é a fonte da verdade (SDD)
- Código diverge da spec? Pare e decida: corrigir código ou atualizar spec (via `sdd-sync`).
- Nunca implemente requisito que não está na spec aprovada. Achou lacuna: registre e pergunte.
- Decisão duradoura vira Decision Record (`sdd-decision`), não comentário solto.
