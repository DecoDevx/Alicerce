#!/usr/bin/env python3
"""Hook UserPromptSubmit: mantém o título da sessão igual à feature/etapa atual.

Não adiciona nada ao contexto (zero token). Só emite saída quando o título precisa mudar.
"""

import sys

from _estado import emit, may_set_title, project_root, read_event, session_title


def main() -> int:
    event = read_event()
    try:
        title = session_title(project_root(event))
    except Exception:
        return 0
    if may_set_title(event, title):
        emit({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": title}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
