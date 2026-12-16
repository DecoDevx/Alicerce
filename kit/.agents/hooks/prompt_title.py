#!/usr/bin/env python3
"""Hook UserPromptSubmit: título da sessão + roteador de pedidos.

- Título: mantém "SDD · <feature> · <etapa>" (sem custo de contexto).
- Roteador: se o pedido parece mudança de código e a feature ativa não tem item de trabalho aberto,
  acrescenta UMA linha dizendo qual trilha usar (uma vez por sessão e feature).
"""

import re
import sys

from _estado import (active_feature, agora_lines, emit, feature_folder, load_config, may_set_title, project_root,
                     read_event, session_title)

CHANGE = re.compile(r"\b(corrig|arrum|ajust|mud|alter|adicion|inclu|cri[ae]|implement|faz|fa[cç]a|coloc|tir[ae]|remov|"
                    r"troc|bug|erro|quebr|fix|add|change|implement|refator|nova? (tela|fun|regra|campo|bot))", re.I)
QUESTION = re.compile(r"^\s*(o que|como|por que|porque|qual|quais|onde|quando|explique|me (diga|mostre))\b", re.I)


def route(root, event: dict) -> str | None:
    prompt = str(event.get("prompt") or "")
    if not prompt or prompt.startswith("/") or QUESTION.search(prompt) or not CHANGE.search(prompt):
        return None
    cfg = load_config(root)
    if (cfg.get("portao") or {}).get("modo") == "desligado":
        return None
    try:
        from spec_gate import work_item
    except Exception:
        return None
    feature = active_feature(agora_lines(root))
    folder = feature_folder(root, cfg, feature) if feature else None
    if folder is not None and work_item(folder, cfg) is None:
        return None
    mark = root / ".alicerce" / "cache" / "roteador"
    key = f"{event.get('session_id', '')}|{feature}"
    try:
        if mark.is_file() and mark.read_text(encoding="utf-8") == key:
            return None
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(key, encoding="utf-8")
    except OSError:
        pass
    f = cfg.get("fluxo") or {}
    specify = f.get("specify") or "sdd-specify"
    return ("Roteador SDD: este pedido muda o sistema e não há item de trabalho aberto"
            + (f" em {feature}" if feature else " (nenhuma feature ativa)") + ". Antes de codar: ajuste pequeno numa "
            "feature existente → `alicerce mudanca <feature> \"<pedido>\" --criterio \"Dado … Quando … Então …\"`; "
            f"bug/ajuste novo → `sdd-quick`; funcionalidade nova → `{specify}`. Confirme a trilha com o usuário em uma linha.")


def main() -> int:
    event = read_event()
    out = {"hookEventName": "UserPromptSubmit"}
    try:
        root = project_root(event)
        title = session_title(root)
        if may_set_title(event, title):
            out["sessionTitle"] = title
        hint = route(root, event)
        if hint:
            out["additionalContext"] = hint
    except Exception:
        return 0
    if len(out) > 1:
        emit({"hookSpecificOutput": out})
    return 0


if __name__ == "__main__":
    sys.exit(main())
