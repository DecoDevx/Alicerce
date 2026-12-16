---
name: sdd-sessao
description: Organiza a própria sessão de trabalho da IA — uma etapa por sessão, checkpoint ao fechar etapa, limpeza de contexto, retomada em sessão nova e trabalho em paralelo sem misturar features. Use ao terminar uma etapa ou task, quando o contexto passar de 70%, ao trocar de assunto, ao retomar trabalho em outro dia ou outra IA, ou quando pedirem para organizar, salvar ou retomar a sessão.
---
# sdd-sessao — a IA cuida da própria organização

O que fica no chat se perde; o que fica nos arquivos continua. Esta skill mantém o chat curto e
os arquivos em dia, para qualquer sessão (ou outra IA) retomar sem reler a conversa.

## Regras
1. **Uma etapa por sessão.** specify, plan, tasks e cada bloco de implement em sessões próprias.
   Não misture features no mesmo chat.
2. **Estado nos arquivos, não na conversa.** O que importa vai para `memory/state.md › Agora`
   (≤ 15 linhas), `memory/log.md` e os artefatos em `specs/`.
3. **Checkpoint antes de limpar.** Nunca `/clear` nem sessão nova sem checkpoint.
4. **Contexto é orçamento.** ≥ 70% (status line vermelha) → checkpoint e sessão limpa, mesmo no meio da etapa.

## Formato do Agora (só o presente)
```
## Agora
- Atualizado: AAAA-MM-DD HH:MM
- Etapa: <etapa e status em poucas palavras>
- Próximo passo: <uma ação concreta>
- Feature ativa: NNN-slug
- Bloqueios: — | <o que impede>
- Nota: <só o que não está em nenhum arquivo>
```
Até 15 linhas curtas e o limite de caracteres de `.alicerce/config.json` (padrão 1500). Versões, entregas e
decisões passadas vão para `memory/log.md`. Agora inchado custa tokens em toda sessão nova.

## Checkpoint (ao fim de etapa, de task, ou com contexto alto)
```
python .agents/bin/alicerce.py agora --etapa "<etapa e status>" --proximo "<ação concreta>" [--feature NNN-slug] [--nota "<o que a próxima sessão precisa saber>"]
python .agents/bin/alicerce.py log <feature> <etapa> <resultado>
```
- `--nota` só para o que não está em nenhum arquivo (ex.: "usuário prefere migração em 2 fases").
- Artefato em edição: salve a seção atual antes do checkpoint.
- Depois, diga ao usuário em uma linha: "Checkpoint feito. Pode limpar (/clear) ou abrir nova sessão."

## Retomada
- **Claude Code:** o hook `SessionStart` já injeta o Agora e nomeia a sessão `SDD · <feature> · <etapa>`.
  Continue pelo "Próximo passo". Leia só os artefatos que ele citar.
- **Outra IA ou chat sem hooks:** `python .agents/bin/alicerce.py handoff` gera o texto de retomada;
  cole como primeira mensagem (ou nas instruções do projeto, em apps de chat).

## Paralelo sem bagunça
Tasks marcadas `∥` em `tasks.md` podem rodar em sessões simultâneas, cada uma em seu worktree/branch
(`git worktree add ../proj-T-003 -b feat/T-003`). Cada sessão faz checkpoint só da própria task
(`--nota "T-003: …"`). Quem integrar atualiza o Agora geral ao final.

## O que os hooks fazem sozinhos (Claude Code)
| Momento | Hook | Efeito |
|---|---|---|
| Abrir/retomar sessão | `session_start.py` | injeta Agora (≤ 20 linhas) e nomeia a sessão |
| A cada pedido | `prompt_title.py` | atualiza o nome se a feature/etapa mudou (sem custo de contexto) |
| Compactação | `pre_compact.py` | instrui o resumo a manter IDs, decisões, arquivos e próximo passo |
| Fim de resposta | `stop_guard.py` | se specs mudaram depois do último checkpoint, lembra uma vez |
| Sempre | `statusline.py` | mostra feature · etapa · % de contexto · custo |

Título escolhido pela pessoa com `/rename` nunca é sobrescrito.
