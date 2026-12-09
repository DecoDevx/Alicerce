# Integrações externas

O kit funciona sem nenhuma delas. Cada uma resolve um problema específico e entra por perfil.
Catálogo com comandos exatos: `.agents/integrations.json`. Ver o que instalar: `alicerce ext plan`.

## Perfis

| Perfil | Integrações | Padrão |
|---|---|---|
| essencial | karpathy-guidelines, humanizer, cartographer, claude-code-setup | ligado |
| memoria | claude-mem | desligado |
| economia | headroom | desligado |
| gateway | omniroute | desligado |

## Onde cada uma entra no fluxo SDD

| Integração | Etapa | O que faz ali |
|---|---|---|
| karpathy-guidelines | implement, review | versão completa dos princípios de `rules/principios.md` |
| humanizer | specify (texto narrativo), docs | limpa o texto antes de ir para pessoas |
| cartographer | onboard, migrate, plan | gera e atualiza `docs/CODEBASE_MAP.md` |
| claude-code-setup | onboard, doctor | sugere hooks, MCP e subagentes para a stack detectada |
| claude-mem | todas | lembra o que aconteceu em sessões anteriores |
| headroom | sessões longas | comprime saídas de ferramenta, logs e buscas |
| omniroute | todas | manda tarefas baratas para modelos baratos e segura a sessão quando a cota acaba |

## Como o kit instala

- **Skills em Markdown** (humanizer, karpathy-guidelines): `alicerce ext install` busca o repositório no
  `ref` do catálogo, copia só os arquivos declarados para `.agents/skills/<nome>/`, grava o commit e o hash
  de cada arquivo em `.alicerce/lock.json` e procura padrões suspeitos (shell remoto, "ignore previous
  instructions", base64 longo). `alicerce ext verify` e o CI acusam qualquer alteração depois disso.
- **Plugins do Claude Code**: declarados em `.claude/settings.json` (`enabledPlugins` /
  `extraKnownMarketplaces`) quando o nome do marketplace é conhecido; o Claude Code pede confirmação
  quando você confia na pasta. Os demais aparecem em `ext plan` com o comando `/plugin` para colar.
- **Ferramentas** (headroom, omniroute): o kit nunca instala sozinho. `ext plan` mostra o comando.

Antes de usar em equipe, troque `"ref": "main"` por uma tag ou commit que você revisou.

## Cuidados por integração

**claude-mem.** Observa toda chamada de ferramenta. Confira onde a memória fica guardada antes de usar
em código de cliente. Ele complementa `memory/state.md`, não substitui: o estado oficial do projeto
continua versionado no git e legível por qualquer IA. Não ligue junto com `headroom --memory`.

**headroom.** A compressão com ML pode reescrever trechos. Bom para logs, buscas e saídas grandes;
para escrever spec, prefira sessão sem compressão. O `wrap` pode registrar um servidor de memória de
código no escopo do usuário: use `--code-memory none` se não quiser isso.

**omniroute.** Teve RCE crítica sem autenticação (CVE-2026-88062, versões < 3.8.49) e falhas de
autenticação corrigidas em 3.8.52. Regras do kit: versão ≥ 3.8.52 (o `doctor` confere), escutar só em
localhost, login obrigatório ligado, nunca expor em rede. Provedores gratuitos podem guardar o que você
envia: não use com código de cliente sem autorização. Se usar omniroute com compressão, desligue o headroom.

## Adicionar uma integração nova

1. Entrada em `.agents/integrations.json` com `purpose`, `used_by`, `risk` e, se for skill, `vendor`.
2. Inclua num perfil (ou crie um).
3. `alicerce ext install <nome>` e revise o que foi copiado.
4. Cite a integração na skill do kit que vai usá-la, com fallback para quando ela não estiver instalada.
