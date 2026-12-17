#!/usr/bin/env python3
"""Hook PreToolUse (Write|Edit|MultiEdit): portão da spec.

Código só muda com item de trabalho da feature ativa: task pendente, quick aprovado ou mudança aberta
(modo adaptado: tarefas da funcionalidade ou mudança aberta). Arquivos de specs, docs e memória ficam livres.

Modos (.alicerce/config.json › portao.modo):
- aviso (padrão): deixa editar e avisa a IA uma vez por sessão e feature;
- bloqueio: nega a edição com o motivo;
- desligado.
Falha aberta em qualquer erro.
"""

import fnmatch
import re
import sys
from pathlib import Path

from _estado import active_feature, agora_lines, emit, feature_folder, load_config, project_root, read_event

ALWAYS_FREE = ["specs/**", "docs/**", "memory/**", ".agents/**", ".claude/**", ".alicerce/**", ".github/**",
               ".vscode/**", ".cursor/**", ".githooks/**", "*.md", "*.mdc", "*.txt",
               ".gitignore", ".gitattributes"]


def status_of(block: str) -> str:
    m = re.search(r"\*\*Status:\*\*\s*(.+)", block)
    return m.group(1).strip().lower() if m else ""


def entries(path: Path, prefix: str) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    parts = re.split(rf"^### {prefix}-\d{{3}}", text, flags=re.MULTILINE)[1:]
    return [status_of(p.split("\n## ")[0]) for p in parts]


def approved(path: Path) -> bool:
    try:
        head = path.read_text(encoding="utf-8")[:600]
    except OSError:
        return False
    return bool(re.search(r"^status:\s*aprovado", head, re.MULTILINE))


def work_item(folder: Path, cfg: dict) -> str | None:
    """Devolve None se há item de trabalho; senão, o motivo."""
    files = cfg["arquivos"]
    mud = folder / (files.get("mudancas") or "mudancas.md")
    if any(st.startswith("aberta") for st in entries(mud, "M")):
        return None
    if cfg.get("modo") == "adaptado":
        tasks = folder / (files.get("tasks") or "tasks.md")
        return None if tasks.is_file() else f"{folder.name} sem tarefas planejadas nem mudança aberta"
    quick = folder / (files.get("quick") or "quick.md")
    if quick.is_file() and approved(quick):
        return None
    spec = folder / (files.get("spec") or "spec.md")
    tasks = folder / (files.get("tasks") or "tasks.md")
    if not spec.is_file() or not approved(spec):
        return f"spec de {folder.name} não está aprovada"
    if tasks.is_file() and approved(tasks) and any(st and "feita" not in st for st in entries(tasks, "T")):
        return None
    return f"{folder.name} sem task pendente aprovada nem mudança aberta"


def main() -> int:
    event = read_event()
    try:
        root = project_root(event)
        cfg = load_config(root)
        mode = (cfg.get("portao") or {}).get("modo", "aviso")
        if mode == "desligado":
            return 0
        target = Path((event.get("tool_input") or {}).get("file_path", ""))
        if not target.is_absolute():
            target = root / target
        try:
            rel = target.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return 0
        free = ALWAYS_FREE + list((cfg.get("portao") or {}).get("livres") or [])
        if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(Path(rel).name, g) for g in free):
            return 0
        try:
            dirty = root / ".alicerce" / "cache" / "codigo_alterado"
            dirty.parent.mkdir(parents=True, exist_ok=True)
            dirty.write_text(rel, encoding="utf-8")
        except OSError:
            pass
        if not (root / "memory" / "state.md").is_file():
            return 0
        feature = active_feature(agora_lines(root))
        if not feature:
            reason = "nenhuma 'Feature ativa' no Agora de memory/state.md"
        else:
            folder = feature_folder(root, cfg, feature)
            reason = f"feature ativa {feature} não encontrada" if folder is None else work_item(folder, cfg)
        if reason is None:
            return 0
        fix = ("Registre o item antes de seguir: `alicerce mudanca <feature> \"<pedido>\" --criterio \"…\"` "
               "para ajuste pequeno, ou o fluxo normal (spec → tarefas). Defina a feature com "
               "`alicerce agora --feature NNN-slug`.")
        if mode == "bloqueio":
            emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                         "permissionDecisionReason": f"Portão SDD: {reason}. {fix}"}})
            return 0
        mark = root / ".alicerce" / "cache" / "portao"
        key = f"{event.get('session_id', '')}|{feature}|{reason}"
        try:
            if mark.is_file() and mark.read_text(encoding="utf-8") == key:
                return 0
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text(key, encoding="utf-8")
        except OSError:
            pass
        emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext":
              f"Portão SDD (aviso): editando código com {reason}. {fix} Se o usuário pediu para seguir assim, "
              "registre a mudança depois, no mesmo turno."}})
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
