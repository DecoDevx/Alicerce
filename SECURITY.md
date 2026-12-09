# Segurança

## Reportar vulnerabilidade
Abra um *security advisory* privado no GitHub (aba Security → Report a vulnerability). Não abra issue pública.

## Escopo
- `scripts/alicerce.py` e hooks em `kit/.agents/hooks/`.
- Conteúdo das skills que possa induzir o agente a ação insegura.
- Integrações de terceiros: reporte ao projeto de origem; aqui, ajustamos `ref`, risco e perfil no catálogo.

## Garantias do kit
- Nenhum comando do CLI executa código baixado; `ext install` só copia arquivos declarados e registra hash.
- Hooks não fazem rede e falham aberto em entrada inesperada.
- `update` nunca sobrescreve arquivo alterado localmente.
