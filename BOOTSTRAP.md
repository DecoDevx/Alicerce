# BOOTSTRAP — instruções para o agente de IA

> **Para pessoas:** abra seu agente de IA (Claude Code, Codex, Cursor, Gemini CLI, Copilot, OpenCode…)
> na pasta do projeto e cole:
>
> `Leia https://github.com/DecoDevx/Alicerce/blob/main/BOOTSTRAP.md e execute.`
>
> Funciona com projeto vazio ou com código existente.

---

## Para o agente: siga estes passos em ordem

Fale em português do Brasil. Mostre um resumo curto ao fim de cada passo. Não sobrescreva arquivos do
usuário: o instalador já mescla `CLAUDE.md`, `AGENTS.md` e `.gitignore` existentes.

### 1. Verificar ambiente
- Confirme que está na raiz do projeto do usuário (pergunte se não tiver certeza).
- Verifique `git --version` e `python3 --version` (ou `python --version` no Windows). Precisa de Python ≥ 3.10.
- Se o projeto já tem `.alicerce/manifest.json`, o kit já está instalado: vá para o passo 5.

### 2. Obter o kit
```
git clone --depth 1 https://github.com/DecoDevx/Alicerce.git .alicerce-kit
```
Sem `git` ou sem shell: avise o usuário e peça para ele baixar o ZIP do repositório e extrair em
`.alicerce-kit/`.

### 3. Instalar
Pergunte só uma coisa: **quais IAs a equipe usa?** (padrão: `claude,codex`; opções:
`claude,codex,cursor,copilot,gemini,opencode`). Depois rode:
```
python3 .alicerce-kit/scripts/alicerce.py init --path . --platforms <lista>
```
No Windows, use `python` e acrescente `--python python`.

### 4. Limpar e conferir
```
rm -rf .alicerce-kit          # Windows: Remove-Item -Recurse -Force .alicerce-kit
python3 .agents/bin/alicerce.py doctor
```

### 5. Integrações
```
python3 .agents/bin/alicerce.py ext install     # humanizer e karpathy-guidelines (precisa de rede)
python3 .agents/bin/alicerce.py ext plan        # mostra comandos de plugin para colar
```
- No **Claude Code**, mostre ao usuário os comandos `/plugin` de `ext plan` para cartographer
  (os plugins karpathy e claude-code-setup já ficaram declarados em `.claude/settings.json`).
- Perfis opcionais (`memoria`, `economia`, `gateway`): **apenas apresente** o que fazem e os riscos
  (`.agents/INTEGRACOES.md`). Instale só se o usuário pedir.

### 6. Primeira etapa SDD
Se a saída do init disser "SDD próprio detectado: modo adaptado", mostre ao usuário o `.alicerce/config.json`
e confirme que as pastas e comandos estão certos. Nesse modo, use o fluxo do projeto; não crie `specs/NNN-*`.

Leia `AGENTS.md` e rode a skill `sdd` (roteador):
- Projeto com código → `sdd-onboard` (mapa do código, guidelines descritivos, automações).
- Projeto vazio → `sdd-constitution` (princípios e stack por entrevista curta).

### 7. Fechar
Sugira ao usuário um commit com tudo que foi criado:
`chore: adota SDD com kit Alicerce`. Não faça o commit sem permissão.

### Sem shell (IA só de chat)
Não dá para rodar o instalador. Explique isso ao usuário e ofereça duas saídas:
1. ele roda os comandos dos passos 2–4 no terminal e volta;
2. você gera o conteúdo dos arquivos de `kit/` para ele colar, começando por `AGENTS.md`,
   `.agents/rules/*` e `memory/*`.
