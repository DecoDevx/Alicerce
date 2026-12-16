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
DEFAULT_MAX_CHARS = 1500
DEFAULT_FILES = {"spec": "spec.md", "plan": "plan.md", "tasks": "tasks.md", "quick": "quick.md",
                 "mudancas": "mudancas.md", "estado": None}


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
    feature = active_feature(lines) or agora_field(lines, "Feature ativa")[:24]
    etapa = agora_field(lines, "Etapa")
    if feature:
        etapa = etapa.replace(feature, "").strip(" ·:-")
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


def load_config(root: Path) -> dict:
    cfg = {"modo": "kit", "features": "specs/{NNN}-*", "arquivos": dict(DEFAULT_FILES),
           "portao": {"modo": "aviso", "livres": []}, "agora_max_caracteres": DEFAULT_MAX_CHARS}
    try:
        user = json.loads((root / ".alicerce" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        user = {}
    for key, val in user.items():
        if isinstance(val, dict) and isinstance(cfg.get(key), dict):
            cfg[key] = {**cfg[key], **val}
        else:
            cfg[key] = val
    return cfg


def active_feature(lines: list[str]) -> str:
    m = re.match(r"(\d{3}(?:-[\w.-]+)?)", agora_field(lines, "Feature ativa"))
    return m.group(1) if m else ""


def feature_folder(root: Path, cfg: dict, feature: str) -> Path | None:
    if not feature:
        return None
    pattern = cfg.get("features", "specs/{NNN}-*").replace("{NNN}", "[0-9][0-9][0-9]")
    dirs = [d for d in root.glob(pattern) if d.is_dir()]
    exact = [d for d in dirs if d.name == feature]
    found = exact or [d for d in dirs if d.name.startswith(feature)]
    return found[0] if len(found) == 1 else None


def git_last(root: Path, target: str) -> int | None:
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%ct", "--", target],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        return int(out) if out else None
    except Exception:
        return None


def state_lag_days(root: Path, cfg: dict) -> int:
    """Dias que memory/state.md está atrás do último commit nas specs (0 se em dia ou sem git)."""
    mine = git_last(root, "memory/state.md")
    base = cfg.get("features", "specs/{NNN}-*").split("{NNN}")[0].rstrip("/") or "specs"
    theirs = git_last(root, base)
    if not mine or not theirs:
        return 0
    return max(0, (theirs - mine) // 86400)


def emit(payload: dict) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
