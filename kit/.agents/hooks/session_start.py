#!/usr/bin/env python3
"""Hook SessionStart: injeta só a seção '## Agora' de memory/state.md (economia de tokens).

Saída em texto puro vira contexto da sessão. Limita o tamanho para não inflar o contexto.
"""

import os
import sys
from pathlib import Path

MAX_LINES = 20


def agora(state: Path) -> str:
    lines, inside = [], False
    for line in state.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.strip() == "## Agora"
            continue
        if inside and line.strip():
            lines.append(line)
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES] + [f"- (seção Agora tem {len(lines)} linhas; resuma para ≤ 15)"]
    return "\n".join(lines)


def main() -> int:
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    state = root / "memory" / "state.md"
    if not state.exists():
        return 0
    try:
        body = agora(state)
    except Exception:
        return 0
    if body:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("Estado SDD do projeto (memory/state.md › Agora):\n" + body)
        print("Use a skill `sdd` se não houver tarefa definida.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
