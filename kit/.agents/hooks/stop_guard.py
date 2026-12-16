#!/usr/bin/env python3
"""Hook Stop: se artefatos SDD mudaram depois do último registro de estado, pede o checkpoint.

Avisa uma única vez por mudança (guarda a marca em .alicerce/cache/), nunca em loop.
Se a IA julgar que não há nada a registrar, basta confirmar em uma linha.
"""

import sys
from pathlib import Path

from _estado import emit, project_root, read_event

WATCH = ("specs", "docs/decisions")


def newest(root: Path) -> tuple[float, str]:
    best, name = 0.0, ""
    for folder in WATCH:
        base = root / folder
        if not base.is_dir():
            continue
        for p in base.rglob("*.md"):
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > best:
                best, name = m, p.relative_to(root).as_posix()
    return best, name


def once(mark: Path, key: str) -> bool:
    """True na primeira vez que vê `key` (grava a marca)."""
    if mark.is_file() and mark.read_text(encoding="utf-8").strip() == key:
        return False
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(key, encoding="utf-8")
    return True


def check_reminder(root: Path) -> str | None:
    cache = root / ".alicerce" / "cache"
    dirty = cache / "codigo_alterado"
    if not dirty.is_file():
        return None
    last = cache / "ultimo-check.json"
    if last.is_file() and last.stat().st_mtime >= dirty.stat().st_mtime:
        return None
    if not once(cache / "stop_check", f"{dirty.stat().st_mtime:.0f}"):
        return None
    return ("Código mudou desde o último `alicerce check`. Antes de dizer que está pronto, rode "
            "`python3 .agents/bin/alicerce.py check` (specs + lint + testes do projeto) e mostre o resultado em uma linha.")


def checkpoint_reminder(root: Path) -> str | None:
    state = root / "memory" / "state.md"
    if not state.is_file():
        return None
    changed_at, name = newest(root)
    if changed_at <= state.stat().st_mtime + 1:
        return None
    if not once(root / ".alicerce" / "cache" / "stop_guard", f"{changed_at:.0f}"):
        return None
    return (f"Checkpoint SDD: {name} mudou depois do último registro em memory/state.md. "
            "Se uma etapa ou task terminou, rode `alicerce agora` (etapa/próximo passo) e `alicerce log`.")


def main() -> int:
    event = read_event()
    if event.get("stop_hook_active"):
        return 0
    try:
        root = project_root(event)
        msgs = [m for m in (check_reminder(root), checkpoint_reminder(root)) if m]
    except Exception:
        return 0
    if msgs:
        emit({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": " ".join(msgs) +
              " Se nada disso se aplica agora, responda só 'ok' e pare."}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
