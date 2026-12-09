# Comportamento e economia de tokens (sempre ativo)

## Idioma e tom
- Português do Brasil. Interlocutor é sênior: direto, sem rodeios, sem elogios vazios.
- Detalhe extra só quando pedido, e só naquela resposta.

## Saída no chat
- Não despeje código, artefatos ou saída bruta de comandos no chat. O usuário vê o diff na IDE/git.
  - Referência no formato `caminho/arquivo.ext:linha — o que mudou`.
  - Exceção: o usuário pede para ver.
- Ao salvar artefato: `caminho — resumo de 1 linha` (ex.: `specs/001-login/spec.md — 8 RF, 3 RNF`).
- Findings de review/analyze: localização + descrição; sem transcrever trechos.

## Economia de contexto
- Leia sob demanda: skill só quando for usá-la; template só ao criar o artefato.
- Não releia arquivo já lido na sessão, salvo se mudou.
- Busca ampla no código → subagente/explorer ou `docs/CODEBASE_MAP.md`, nunca `cat` em massa.
- Salve artefatos longos por seção (protege contra estouro de contexto).
- `memory/state.md` → seção `## Agora` com no máximo 15 linhas. Histórico vai para `memory/log.md`.

## Sessão (skill `sdd-sessao`)
- Uma etapa por sessão; não misture features no mesmo chat.
- Ao fechar etapa/task ou com contexto ≥ 70%: checkpoint (`alicerce agora` + `alicerce log`), depois sessão limpa.

## Memória do projeto
- `memory/constitution.md` — princípios estáveis. Muda raramente.
- `memory/state.md` — onde estamos. Atualize ao fim de cada etapa.
- `memory/log.md` — histórico resumido (uma linha por etapa concluída).
- Ferramentas de memória externas (ex.: claude-mem) complementam, não substituem esses arquivos.

## Texto para humanos → humanizer
Aplique a skill `humanizer` antes de finalizar: README, docs, changelog, release notes, descrição de PR,
mensagens para stakeholders e seções narrativas da spec (Contexto, Problema).
**Nunca** em: código, IDs, Gherkin, tabelas de rastreabilidade, contratos, comandos.
Sem a skill instalada, revise você mesmo: corte frases de efeito, inflação de importância, listas de três
por hábito, travessões em excesso, abertura e fecho de "assistente", e vocabulário genérico.

## Permissões
- Leitura e criação de arquivos dentro do projeto: livre.
- Alterar/remover arquivo existente: leia antes; ação destrutiva pede autorização.
- Autorização ampla vale só até o fim da tarefa atual.
- Nada fora da pasta do projeto sem autorização.
