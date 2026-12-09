#!/usr/bin/env python3
"""Hook SessionStart: injeta só a seção '## Agora' de memory/state.md e nomeia a sessão.

- Contexto: no máximo 20 linhas (economia de tokens; vale também depois de /clear e compactação).
- Título: "SDD · <feature> · <etapa>", só em sessão nova/retomada/derivada e sem apagar /rename.
"""

import sys

from _estado import MAX_AGORA, agora_lines, emit, may_set_title, project_root, read_event, session_title


def main() -> int:
    event = read_event()
    try:
        root = project_root(event)
        lines = agora_lines(root)
    except Exception:
        return 0
    if not lines:
        return 0
    if len(lines) > MAX_AGORA:
        lines = lines[:MAX_AGORA] + [f"- (seção Agora tem {len(lines)} linhas; resuma para ≤ 15)"]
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
