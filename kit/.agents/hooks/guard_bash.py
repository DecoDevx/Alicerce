#!/usr/bin/env python3
"""Hook PreToolUse (Bash): bloqueia comandos destrutivos ou que exponham segredos.

Lê o JSON do evento em stdin. Para bloquear, imprime a decisão 'deny' em stdout e sai 0.
Qualquer erro interno libera o comando (falha aberta) para não travar a sessão — as regras
de permissão do settings.json continuam valendo.
"""

import json
import re
import sys

RULES = [
    (r"\brm\s+(-[a-zA-Z]*[rR][a-zA-Z]*\s+)+(/|~|\$HOME|\*|\.\.?)(\s|/?$)", "rm recursivo em raiz, home ou curinga"),
    (r"\bgit\s+push\b.*(--force\b|-f\b)(?!-with-lease)", "git push --force (use --force-with-lease em branch própria)"),
    (r"\bgit\s+reset\s+--hard\s+(origin/)?(main|master)\b", "git reset --hard na branch principal"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f[a-zA-Z]*d", "git clean -fd apaga arquivos não versionados"),
    (r"(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(ba|z)?sh\b", "download executado direto no shell"),
    (r"\b(cat|less|more|head|tail|bat|type)\b[^|;&]*(^|[\s/])\.env(?!\.(example|sample|template)\b)(\.[\w-]+)?(\s|$)",
     "leitura de arquivo .env"),
    (r"\b(cat|less|more|head|tail)\b[^|;&]*\.(pem|key|p12|pfx)\b", "leitura de chave privada"),
    (r"\bchmod\s+(-R\s+)?777\b", "chmod 777"),
    (r"\bmkfs(\.\w+)?\b|\bdd\s+if=.*\bof=/dev/", "operação de disco destrutiva"),
    (r":\(\)\s*\{\s*:\|:&\s*\};:", "fork bomb"),
    (r"\b(npm|pnpm|yarn)\s+publish\b|\bpip\s+.*upload\b|\btwine\s+upload\b", "publicação de pacote"),
]


def check(command: str):
    for pattern, reason in RULES:
        if re.search(pattern, command):
            return reason
    return None


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        command = (event.get("tool_input") or {}).get("command", "") or ""
    except Exception:
        return 0
    reason = check(command)
    if reason:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"Bloqueado pelo Alicerce: {reason}. "
                "Se for intencional, peça ao usuário para rodar manualmente.",
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
