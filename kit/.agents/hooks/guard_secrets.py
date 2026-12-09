#!/usr/bin/env python3
"""Hook PreToolUse (Write|Edit|MultiEdit): impede gravar segredos em arquivos.

Também bloqueia escrita em arquivos .env (exceto .env.example/.env.sample/.env.template).
Falha aberta em erro interno.
"""

import json
import re
import sys
from pathlib import PurePath

PATTERNS = [
    (r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----", "chave privada"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS access key"),
    (r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", "token do GitHub"),
    (r"\bgithub_pat_[A-Za-z0-9_]{40,}\b", "token do GitHub"),
    (r"\bsk-ant-[A-Za-z0-9_-]{20,}", "chave da Anthropic"),
    (r"\bsk-(proj-)?[A-Za-z0-9]{32,}\b", "chave estilo OpenAI"),
    (r"\bAIza[0-9A-Za-z_-]{35}\b", "chave do Google"),
    (r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b", "token do Slack"),
    (r"\b(sk|rk)_live_[A-Za-z0-9]{20,}\b", "chave do Stripe"),
    (r"(?i)\b(password|senha|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]", "credencial literal"),
]
ENV_OK = {".env.example", ".env.sample", ".env.template"}


def collect_text(tool_input: dict) -> str:
    parts = [tool_input.get("content", ""), tool_input.get("new_string", "")]
    for edit in tool_input.get("edits", []) or []:
        parts.append(edit.get("new_string", ""))
    return "\n".join(p for p in parts if isinstance(p, str))


def check(tool_input: dict):
    path = tool_input.get("file_path", "") or ""
    name = PurePath(path).name
    if (name == ".env" or name.startswith(".env.")) and name not in ENV_OK:
        return f"escrita em {name}"
    text = collect_text(tool_input)
    for pattern, label in PATTERNS:
        if re.search(pattern, text):
            return f"possível {label} no conteúdo"
    return None


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        tool_input = event.get("tool_input") or {}
    except Exception:
        return 0
    reason = check(tool_input)
    if reason:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"Bloqueado pelo Alicerce: {reason}. "
                "Use variável de ambiente e documente em .env.example.",
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
