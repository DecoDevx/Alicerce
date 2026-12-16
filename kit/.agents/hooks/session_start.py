#!/usr/bin/env python3
"""Hook SessionStart: injeta só a seção '## Agora' de memory/state.md e nomeia a sessão.

- Contexto: no máximo 20 linhas (economia de tokens; vale também depois de /clear e compactação).
- Título: "SDD · <feature> · <etapa>", só em sessão nova/retomada/derivada e sem apagar /rename.
"""

import sys

from _estado import (MAX_AGORA, agora_lines, emit, load_config, may_set_title, project_root, read_event,
                     session_title, state_lag_days)

MAX_LINE = 300


def ensure_githooks(root, cfg) -> None:
    """Liga .githooks neste clone se o projeto pede e ninguém configurou outro gerenciador."""
    import subprocess
    if not (cfg.get("git") or {"hooks": True}).get("hooks", True):
        return
    if not (root / ".githooks" / "pre-commit").is_file() or (root / ".husky").is_dir():
        return
    try:
        cur = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True,
                             text=True, timeout=3).stdout.strip()
        if not cur:
            subprocess.run(["git", "-C", str(root), "config", "core.hooksPath", ".githooks"], timeout=3)
    except Exception:
        pass


def main() -> int:
    event = read_event()
    try:
        root = project_root(event)
        lines = agora_lines(root)
    except Exception:
        return 0
    if not lines:
        return 0
    cfg = load_config(root)
    limit = int(cfg.get("agora_max_caracteres") or 1500)
    total = sum(len(ln) for ln in lines)
    lines = [ln if len(ln) <= MAX_LINE else ln[:MAX_LINE] + "…" for ln in lines[:MAX_AGORA]]
    if total > limit or len(lines) >= MAX_AGORA:
        lines.append(f"- ATENÇÃO: a seção Agora tem {total} caracteres (limite {limit}). Antes de começar, "
                     "resuma-a (só o presente) e mova o histórico para memory/log.md (skill sdd-sessao).")
    ensure_githooks(root, cfg)
    lag = state_lag_days(root, cfg) if event.get("source", "startup") in ("startup", "resume") else 0
    if lag >= 1:
        lines.append(f"- ATENÇÃO: este Agora está {lag} dia(s) atrás das últimas mudanças em specs. Confira o estado "
                     "real (estado da funcionalidade, git log) e atualize com `alicerce agora` antes de seguir.")
    context = ("Estado SDD do projeto (memory/state.md › Agora):\n" + "\n".join(lines) +
               "\nUse a skill `sdd` se não houver tarefa definida. Uma etapa por sessão (skill `sdd-sessao`).")
    out = {"hookEventName": "SessionStart", "additionalContext": context}
    if event.get("source", "startup") in ("startup", "resume", "fork"):
        title = session_title(root)
        if may_set_title(event, title):
            out["sessionTitle"] = title
    emit({"hookSpecificOutput": out})
    return 0


if __name__ == "__main__":
    sys.exit(main())
