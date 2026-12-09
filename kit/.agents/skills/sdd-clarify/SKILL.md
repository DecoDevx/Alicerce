---
name: sdd-clarify
description: Caça ambiguidades, lacunas e contradições na spec e resolve uma por vez com o usuário, atualizando o documento. Inclui checklist de qualidade dos requisitos (testes unitários da spec). Use quando a spec tiver Questões em Aberto, termos vagos, RF sem Gherkin claro, ou antes do plano na trilha completa.
---
# sdd-clarify — a spec está boa o bastante?

## 1. Varredura (silenciosa)
Leia a spec e marque, por RF/RNF:
- **Vago**: adjetivo sem métrica, "etc.", "e afins", "quando necessário".
- **Incompleto**: Gherkin só com caminho feliz; falta erro, limite, vazio, permissão negada, concorrência.
- **Contraditório**: dois RF/RN que não podem valer juntos.
- **Implícito**: depende de algo que não está escrito (cadastro prévio, papel de usuário, integração).
- **Não testável**: critério que ninguém conseguiria verificar.

## 2. Perguntas (no máximo 5 por rodada, uma por vez)
Ordene por impacto em retrabalho. Cada pergunta traz uma opção recomendada.
Após cada resposta, atualize a spec na hora (RF, Gherkin, RN ou Fora do Escopo) e remova o `Q-NNN`.

## 3. Checklist de qualidade (modo `--checklist`)
Gere ao final do arquivo de spec, em `## Anexo — Checklist`, itens marcáveis:
completude (todos os Must com cenário de erro), clareza (sem termo vago), consistência (IDs únicos,
RN referenciam RF existentes), mensurabilidade (todo RNF com métrica), escopo (fora do escopo explícito).

## Saída
Spec atualizada e validada (`alicerce validate`). Se mudou depois de aprovada: `alicerce bump`.
Resumo: N ambiguidades resolvidas, N pendentes (com responsável).
