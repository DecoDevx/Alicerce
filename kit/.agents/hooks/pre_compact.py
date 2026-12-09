#!/usr/bin/env python3
"""Hook PreCompact: orienta o resumo da compactação para preservar o que importa no SDD.

A saída deste hook vira instrução para o resumo que o Claude Code gera ao compactar.
Resultado: depois da compactação a sessão continua no ponto certo, com menos tokens.
"""

import sys

from _estado import agora_lines, project_root, read_event

INSTRUCTIONS = """Ao resumir esta conversa, siga o formato SDD abaixo e seja conciso.

PRESERVE (literal):
- Feature, trilha e etapa atuais; próximo passo combinado.
- IDs citados (RF-, RNF-, RN-, T-, ADR/BDR/SDR/DDR-) e o estado de cada task tocada.
- Decisões tomadas nesta sessão e o motivo de cada uma, em uma linha.
- Arquivos criados ou alterados (só o caminho e o que mudou em poucas palavras).
- Testes ou validações que falham agora, com o erro em uma linha.
- Perguntas em aberto para o usuário e pedidos dele ainda não atendidos.
- Restrições e preferências que o usuário deu nesta sessão.

DESCARTE:
- Conteúdo de arquivos, diffs e saídas de comando (os arquivos estão no disco).
- Caminhos de exploração que não deram em nada.
- Texto de skills, templates e regras (são relidos quando necessário).

Termine o resumo com: "Retomar: <próximo passo>"."""


def main() -> int:
    event = read_event()
    parts = [INSTRUCTIONS]
    try:
        lines = agora_lines(project_root(event))
    except Exception:
        lines = []
    if lines:
        parts.append("Estado salvo em memory/state.md › Agora (não precisa repetir no resumo):\n" + "\n".join(lines[:15]))
    custom = event.get("custom_instructions")
    if custom:
        parts.append(f"Instrução adicional do usuário: {custom}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("\n\n".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
