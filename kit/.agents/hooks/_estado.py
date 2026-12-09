"""Funções comuns aos hooks: leitura da seção '## Agora' de memory/state.md e título da sessão.

Só biblioteca padrão. Nenhuma função levanta exceção para o chamador: em erro, devolve vazio.
"""

import json
import os
import re
import sys
from pathlib import Path

TITLE_PREFIX = "SDD · "
MAX_AGORA = 20


def project_root(event: dict | None = None) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    if event:
        ws = event.get("workspace") or {}
        for key in ("project_dir", "current_dir"):
            if ws.get(key):
                return Path(ws[key])
        if event.get("cwd"):
            return Path(event["cwd"])
    return Path.cwd()


def read_event() -> dict:
    try:
        return json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace") or "{}")
    except Exception:
        return {}


def agora_lines(root: Path) -> list[str]:
    state = root / "memory" / "state.md"
    try:
        text = state.read_text(encoding="utf-8")
    except OSError:
        return []
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.strip() == "## Agora"
            continue
        if inside and line.strip():
            lines.append(line)
    return lines


def agora_field(lines: list[str], name: str) -> str:
    for line in lines:
        m = re.match(rf"^-\s*{re.escape(name)}:\s*(.*)$", line.strip())
        if m:
            value = m.group(1).strip()
            return "" if value in ("", "—", "-") else value
    return ""


def session_title(root: Path) -> str:
    lines = agora_lines(root)
    feature = agora_field(lines, "Feature ativa")
    etapa = agora_field(lines, "Etapa")
    etapa = re.sub(r"\s*\(.*?\)\s*", "", etapa)[:24]
    parts = [feature or root.name]
    if etapa:
        parts.append(etapa)
    return (TITLE_PREFIX + " · ".join(parts))[:60]


def may_set_title(event: dict, desired: str) -> bool:
    """Não sobrescreve título escolhido pela pessoa (/rename, --name)."""
    current = event.get("session_title")
    if current and not str(current).startswith(TITLE_PREFIX):
        return False
    return current != desired


def emit(payload: dict) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
