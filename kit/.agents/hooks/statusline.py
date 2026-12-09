#!/usr/bin/env python3
"""Status line do Claude Code: feature/etapa SDD, uso do contexto e custo da sessão.

Exemplo: SDD 001-login · plan │ ctx 63% → checkpoint + /clear │ US$ 0.42
Cores: verde < 50%, amarelo 50–69%, vermelho ≥ 70% (hora de fechar a etapa e limpar o contexto).
"""

import sys

from _estado import agora_field, agora_lines, project_root, read_event

GREEN, YELLOW, RED, DIM, RESET = "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"


def main() -> int:
    event = read_event()
    try:
        root = project_root(event)
        lines = agora_lines(root)
    except Exception:
        lines, root = [], None
    feature = agora_field(lines, "Feature ativa") or "sem feature ativa"
    etapa = agora_field(lines, "Etapa").split("(")[0].strip()
    parts = [f"SDD {feature}" + (f" · {etapa}" if etapa else "")]
    ctx = (event.get("context_window") or {}).get("used_percentage")
    if isinstance(ctx, (int, float)):
        color = GREEN if ctx < 50 else (YELLOW if ctx < 70 else RED)
        hint = " → checkpoint + /clear" if ctx >= 70 else ""
        parts.append(f"{color}ctx {ctx:.0f}%{hint}{RESET}")
    cost = (event.get("cost") or {}).get("total_cost_usd")
    if isinstance(cost, (int, float)) and cost > 0:
        parts.append(f"{DIM}US$ {cost:.2f}{RESET}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(" │ ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
