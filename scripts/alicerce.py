#!/usr/bin/env python3
"""Alicerce — CLI do kit SDD (Spec-Driven Development).

Arquivo único, só biblioteca padrão do Python 3.10+. Roda no repositório do kit
(`python scripts/alicerce.py init ...`) e dentro dos projetos (`python .agents/bin/alicerce.py ...`).

Comandos:
  init      instala o kit em um projeto (novo ou existente)
  update    atualiza o kit preservando arquivos que você alterou
  sync      regenera espelhos por plataforma (.claude/, .cursor/, GEMINI.md…) e o índice de skills
  new       cria a pasta de uma feature (specs/NNN-slug) a partir do template
  validate  valida artefatos (seções, IDs, Gherkin, placeholders, versões desatualizadas)
  trace     matriz de rastreabilidade RF → plano → tasks (→ código, opcional)
  approve   marca artefato como aprovado (checa validação e aprovação dos artefatos de origem)
  bump      sobe a versão de um artefato e mostra o que ficou desatualizado
  log       registra etapa concluída em memory/log.md
  agora     mostra ou atualiza a seção "Agora" de memory/state.md (checkpoint de sessão)
  handoff   gera o texto de retomada para uma sessão nova (qualquer IA)
  doctor    diagnóstico de saúde do kit no projeto
  costs     consumo de tokens do Claude Code neste projeto → memory/costs.md
  ext       integrações externas: list | plan | install | verify
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

__version__ = "1.1.0"

SCRIPT = Path(__file__).resolve()
KIT_IN_REPO = SCRIPT.parent.parent / "kit"
MANIFEST = Path(".alicerce/manifest.json")
LOCK = Path(".alicerce/lock.json")
RENDERED = {"AGENTS.md", "CLAUDE.md", "memory/constitution.md", "memory/state.md", "memory/log.md"}
USER_OWNED_PREFIXES = ("memory/", "docs/", "specs/")
MARKER_START = "<!-- alicerce:start -->"
MARKER_END = "<!-- alicerce:end -->"
SKILLS_START = "<!-- alicerce:skills:start -->"
SKILLS_END = "<!-- alicerce:skills:end -->"
PLATFORMS = ("claude", "codex", "cursor", "copilot", "gemini", "opencode")
ID_RE = r"\b{}-\d{{3}}\b"
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z_]+\}\}")
FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
STATUS_OK = {"rascunho", "aprovado", "obsoleto"}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ───────────────────────── utilidades ─────────────────────────

def today() -> str:
    return dt.date.today().isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str | None:
    return sha256(path.read_bytes()) if path.is_file() else None


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def load_json(path: Path, default):
    if path.is_file():
        return json.loads(read(path))
    return default


def dump_json(path: Path, data) -> None:
    write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def find_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for p in (cur, *cur.parents):
        if (p / MANIFEST).is_file() or (p / "memory" / "state.md").is_file():
            return p
    return cur


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "feature"


def kit_files(kit: Path) -> list[Path]:
    return sorted(p.relative_to(kit) for p in kit.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


def is_user_owned(rel: str) -> bool:
    return rel.startswith(USER_OWNED_PREFIXES)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


# ───────────────────────── frontmatter ─────────────────────────

def parse_fm(text: str) -> dict:
    m = FM_RE.match(text)
    if not m:
        return {}
    data: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, _, val = line.partition(":")
        val = val.strip().strip("'\"")
        if val.startswith("[") and val.endswith("]"):
            data[key.strip()] = [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
        else:
            data[key.strip()] = val
    return data


def set_fm(text: str, key: str, value: str) -> str:
    m = FM_RE.match(text)
    if not m:
        raise ValueError("artefato sem frontmatter")
    block = m.group(1)
    pattern = re.compile(rf"^{re.escape(key)}:.*$", re.MULTILINE)
    block = pattern.sub(f"{key}: {value}", block) if pattern.search(block) else block + f"\n{key}: {value}"
    return f"---\n{block}\n---\n" + text[m.end():]


def body_of(text: str) -> str:
    m = FM_RE.match(text)
    return text[m.end():] if m else text


def headings(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines() if ln.startswith("#")]


def blocks(text: str, pattern: str) -> dict[str, str]:
    """Divide o texto em blocos que começam por um heading ### que casa com `pattern` (grupo 1 = ID)."""
    out: dict[str, str] = {}
    current, buf = None, []
    for line in text.splitlines():
        m = re.match(pattern, line)
        if m:
            if current:
                out.setdefault(current, "\n".join(buf))
            current, buf = m.group(1), []
            if current in out:
                out[current + "#dup"] = ""
            continue
        if current and (line.startswith("## ") or (line.startswith("### ") and not m)):
            out.setdefault(current, "\n".join(buf))
            current, buf = None, []
            continue
        if current:
            buf.append(line)
    if current:
        out.setdefault(current, "\n".join(buf))
    return out


def has_gherkin(text: str) -> bool:
    t = text.lower()
    return bool(re.search(r"\b(dado|given)\b", t) and re.search(r"\b(quando|when)\b", t)
                and re.search(r"\b(então|entao|then)\b", t))


# ───────────────────────── validate ─────────────────────────

def load_rules(root: Path) -> dict:
    for cand in (root / ".agents/templates/rules.json", KIT_IN_REPO / ".agents/templates/rules.json"):
        if cand.is_file():
            return json.loads(read(cand))
    return {}


def validate_file(path: Path, rules: dict) -> Report:
    rep = Report()
    text = read(path)
    fm = parse_fm(text)
    kind = fm.get("artefato")
    if not kind:
        rep.err("sem frontmatter com 'artefato:'")
        return rep
    rule = rules.get(kind)
    if rule is None:
        rep.warn(f"tipo de artefato desconhecido: {kind}")
        rule = {}
    for key in (("id", "status") if kind == "decision" else ("versao", "status")):
        if key not in fm:
            rep.err(f"frontmatter sem '{key}'")
    if kind != "decision":
        if fm.get("status") and fm["status"] not in STATUS_OK:
            rep.err(f"status inválido '{fm['status']}' (use {', '.join(sorted(STATUS_OK))})")
        if not str(fm.get("versao", "1")).isdigit():
            rep.err("versao deve ser inteiro")
    body = body_of(text)
    for ph in sorted(set(PLACEHOLDER_RE.findall(body))):
        rep.err(f"placeholder não preenchido: {ph}")
    heads = headings(body)
    for sec in rule.get("required_sections", []):
        if not any(h.startswith(sec) for h in heads):
            rep.err(f"seção obrigatória ausente: {sec}")
    for prefix in rule.get("required_ids", []):
        if not re.search(ID_RE.format(prefix), body):
            rep.err(f"nenhum ID {prefix}-NNN encontrado")
    if rule.get("gherkin_for"):
        if rule.get("id_heading"):
            rf_blocks = blocks(body, rule["id_heading"])
            for rid, content in rf_blocks.items():
                if rid.endswith("#dup"):
                    rep.err(f"ID duplicado: {rid[:-4]}")
                elif not has_gherkin(content):
                    rep.err(f"{rid} sem critério Gherkin completo (Dado/Quando/Então)")
        elif not has_gherkin(body):
            rep.err("sem critério Gherkin (Dado/Quando/Então)")
    if rule.get("task_fields"):
        task_blocks = blocks(body, r"^### (T-\d{3})\b")
        if not task_blocks:
            rep.err("nenhuma task no formato '### T-NNN — título'")
        for tid, content in task_blocks.items():
            if tid.endswith("#dup"):
                rep.err(f"ID duplicado: {tid[:-4]}")
                continue
            for field in rule["task_fields"]:
                if field not in content:
                    rep.err(f"{tid} sem campo {field}")
    if rule.get("result_values"):
        res = section_text(body, "## Resultado")
        if not any(v in res for v in rule["result_values"]):
            rep.err("seção Resultado sem APROVADO / APROVADO COM RESSALVAS / REPROVADO")
    check_stale(path, fm, rep)
    return rep


def section_text(body: str, title: str) -> str:
    out, inside = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.startswith(title)
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def check_stale(path: Path, fm: dict, rep: Report) -> None:
    for ref in fm.get("baseado_em", []) or []:
        name, _, ver = ref.partition("@")
        upstream = path.parent / f"{name}.md"
        if not upstream.is_file():
            if name == "spec" and (path.parent / "quick.md").is_file():
                continue
            rep.err(f"baseado_em aponta para {name}.md, que não existe")
            continue
        up_ver = parse_fm(read(upstream)).get("versao", "0")
        if ver.isdigit() and up_ver.isdigit() and int(up_ver) > int(ver):
            rep.err(f"DESATUALIZADO: baseado em {name}@{ver}, mas {name}.md está na versão {up_ver}")


def feature_dir(root: Path, ident: str) -> Path:
    specs = root / "specs"
    cand = specs / ident
    if cand.is_dir():
        return cand
    matches = sorted(d for d in specs.glob(f"{ident}*") if d.is_dir()) if specs.is_dir() else []
    if len(matches) == 1:
        return matches[0]
    raise SystemExit(f"feature '{ident}' não encontrada em specs/ ({len(matches)} correspondências)")


def artifacts_in(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob("*.md") if parse_fm(read(p)).get("artefato"))


def cmd_validate(args) -> int:
    root = find_root()
    rules = load_rules(root)
    targets: list[Path] = [Path(f) for f in args.files]
    if args.feature:
        targets += artifacts_in(feature_dir(root, args.feature))
    if args.all:
        for d in sorted((root / "specs").glob("*")) if (root / "specs").is_dir() else []:
            if d.is_dir():
                targets += artifacts_in(d)
        targets += sorted(p for p in (root / "docs/decisions").glob("*.md") if p.name != "README.md")
    if not targets:
        print("nada para validar (passe arquivos, --feature NNN ou --all)")
        return 2
    total_err = 0
    for t in targets:
        if not t.is_file():
            print(f"✗ {t}: arquivo não encontrado")
            total_err += 1
            continue
        rep = validate_file(t, rules)
        rel = os.path.relpath(t, Path.cwd())
        if args.strict:
            rep.errors += rep.warnings
            rep.warnings = []
        mark = "✗" if rep.errors else ("!" if rep.warnings else "✓")
        print(f"{mark} {rel}")
        for e in rep.errors:
            print(f"    ERRO  {e}")
        for w in rep.warnings:
            print(f"    AVISO {w}")
        total_err += len(rep.errors)
    print(f"\n{len(targets)} arquivo(s), {total_err} erro(s)")
    return 1 if total_err else 0


# ───────────────────────── trace ─────────────────────────

def spec_rfs(folder: Path) -> dict[str, str]:
    """RF → prioridade."""
    spec = folder / "spec.md"
    if spec.is_file():
        out = {}
        for rid, content in blocks(body_of(read(spec)), r"^### (RF-\d{3})\b").items():
            if rid.endswith("#dup"):
                continue
            m = re.search(r"\*\*Prioridade:\*\*\s*(\w+)", content)
            out[rid] = m.group(1) if m else "?"
        return out
    quick = folder / "quick.md"
    if quick.is_file():
        return {rid: "Must" for rid in sorted(set(re.findall(ID_RE.format("RF"), body_of(read(quick)))))}
    return {}


def task_map(folder: Path) -> dict[str, list[str]]:
    tasks = folder / "tasks.md"
    if not tasks.is_file():
        return {}
    out = {}
    for tid, content in blocks(body_of(read(tasks)), r"^### (T-\d{3})\b").items():
        if tid.endswith("#dup"):
            continue
        rf_line = next((ln for ln in content.splitlines() if "**RF:**" in ln), "")
        out[tid] = re.findall(ID_RE.format("RF"), rf_line)
    return out


def code_refs(code_dir: Path, ids: list[str]) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {i: [] for i in ids}
    skip = {".git", "node_modules", ".venv", "venv", "dist", "build", "specs", "docs", ".agents", ".claude"}
    for p in code_dir.rglob("*"):
        if not p.is_file() or any(part in skip for part in p.parts) or p.stat().st_size > 1_000_000:
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for i in ids:
            if i in txt:
                hits[i].append(str(p.relative_to(code_dir)))
    return hits


def cmd_trace(args) -> int:
    root = find_root()
    folder = feature_dir(root, args.feature)
    rfs = spec_rfs(folder)
    if not rfs:
        print(f"✗ {folder.name}: nenhum RF encontrado (spec.md ou quick.md)")
        return 1
    plan = folder / "plan.md"
    plan_txt = body_of(read(plan)) if plan.is_file() else None
    tmap = task_map(folder)
    by_rf: dict[str, list[str]] = {r: [] for r in rfs}
    problems = 0
    for tid, refs in tmap.items():
        if not refs:
            print(f"✗ {tid} sem RF de origem")
            problems += 1
        for r in refs:
            if r not in by_rf:
                print(f"✗ {tid} referencia {r}, que não existe na spec")
                problems += 1
            else:
                by_rf[r].append(tid)
    code = code_refs(Path(args.code), list(rfs)) if args.code else None
    header = "| RF | Prioridade | Plano | Tasks |" + (" Código/Testes |" if code else "")
    print(f"Rastreabilidade — {folder.name}\n\n{header}\n|---|---|---|---|" + ("---|" if code else ""))
    for r, prio in rfs.items():
        in_plan = "—" if plan_txt is None else ("✓" if re.search(rf"\b{r}\b", plan_txt) else "✗")
        tasks = ", ".join(by_rf[r]) or ("—" if not tmap else "✗")
        row = f"| {r} | {prio} | {in_plan} | {tasks} |"
        if code is not None:
            row += f" {len(code[r])} arq. |" if code[r] else " ✗ |"
        print(row)
        if in_plan == "✗":
            problems += 1
        if tmap and not by_rf[r] and prio.lower().startswith("must"):
            problems += 1
    print(f"\n{problems} problema(s)")
    return 1 if problems else 0


# ───────────────────────── new / approve / bump / log ─────────────────────────

def templates_dir(root: Path) -> Path:
    for cand in (root / ".agents/templates", KIT_IN_REPO / ".agents/templates"):
        if cand.is_dir():
            return cand
    raise SystemExit("templates não encontrados (.agents/templates)")


def cmd_new(args) -> int:
    root = find_root()
    specs = root / "specs"
    specs.mkdir(exist_ok=True)
    nums = [int(d.name[:3]) for d in specs.iterdir() if d.is_dir() and d.name[:3].isdigit()]
    num = max([n for n in nums if n > 0] + [0]) + 1
    slug = slugify(args.slug)
    feature = f"{num:03d}-{slug}"
    folder = specs / feature
    folder.mkdir()
    kind = "quick" if args.rapida else "spec"
    title = args.titulo or args.slug.replace("-", " ").strip().capitalize()
    text = read(templates_dir(root) / f"{kind}.md")
    text = text.replace("{{FEATURE}}", feature).replace("{{FEATURE_TITLE}}", title)
    write(folder / f"{kind}.md", text)
    trilha = "rápida" if args.rapida else ("completa" if args.completa else "padrão")
    update_state_feature(root, feature, title, trilha)
    print(f"{folder.relative_to(root)}/{kind}.md — criado (trilha {trilha})")
    return 0


def update_state_feature(root: Path, feature: str, title: str, trilha: str) -> None:
    state = root / "memory/state.md"
    if not state.is_file():
        return
    lines = read(state).splitlines()
    try:
        start = lines.index("## Features")
    except ValueError:
        return
    end = start + 1
    while end < len(lines) and not lines[end].startswith("## "):
        end += 1
    last_row = max((i for i in range(start, end) if lines[i].startswith("|")), default=start)
    etapa = "quick" if trilha == "rápida" else "specify"
    lines.insert(last_row + 1, f"| {feature} | {title} | {trilha} | {etapa} | rascunho |")
    text = "\n".join(lines) + "\n"
    text = re.sub(r"^- Feature ativa:.*$", f"- Feature ativa: {feature}", text, count=1, flags=re.MULTILINE)
    write(state, text)


def cmd_approve(args) -> int:
    root = find_root()
    path = Path(args.file)
    rep = validate_file(path, load_rules(root))
    if rep.errors:
        print(f"✗ {path} tem {len(rep.errors)} erro(s); rode 'validate' e corrija antes de aprovar")
        return 1
    fm = parse_fm(read(path))
    for ref in fm.get("baseado_em", []) or []:
        up = path.parent / f"{ref.partition('@')[0]}.md"
        if up.is_file() and parse_fm(read(up)).get("status") != "aprovado":
            print(f"✗ {up.name} ainda não está aprovado")
            return 1
    write(path, set_fm(read(path), "status", "aprovado"))
    print(f"✓ {path} — aprovado (v{fm.get('versao', '?')})")
    return 0


def cmd_bump(args) -> int:
    path = Path(args.file)
    text = read(path)
    fm = parse_fm(text)
    ver = int(fm.get("versao", "1")) + 1
    text = set_fm(set_fm(text, "versao", str(ver)), "status", "rascunho")
    write(path, text)
    name = path.stem
    print(f"✓ {path} — v{ver} (rascunho)")
    for sib in sorted(path.parent.glob("*.md")):
        refs = parse_fm(read(sib)).get("baseado_em", []) or []
        if any(r.partition("@")[0] == name for r in refs):
            print(f"  ! {sib.name} ficará DESATUALIZADO até ser revisado (baseado_em)")
    return 0


def cmd_log(args) -> int:
    root = find_root()
    log = root / "memory/log.md"
    entry = f"- {today()} · {args.feature} · {args.etapa} · {' '.join(args.resultado)}"
    lines = read(log).splitlines() if log.is_file() else ["# Log de etapas", ""]
    idx = next((i for i, ln in enumerate(lines) if ln.startswith("- ")), len(lines))
    lines.insert(idx, entry)
    write(log, "\n".join(lines) + "\n")
    print(entry)
    return 0


AGORA_FIELDS = {"etapa": "Etapa", "proximo": "Próximo passo", "feature": "Feature ativa", "bloqueio": "Bloqueios"}


def cmd_agora(args) -> int:
    root = find_root()
    state = root / "memory/state.md"
    if not state.is_file():
        print("memory/state.md não encontrado")
        return 1
    lines = read(state).splitlines()
    try:
        start = lines.index("## Agora")
    except ValueError:
        lines[1:1] = ["", "## Agora"]
        start = 2
    end = start + 1
    while end < len(lines) and not lines[end].startswith("## "):
        end += 1
    changes = {AGORA_FIELDS[k]: v for k, v in vars(args).items() if k in AGORA_FIELDS and v is not None}
    if args.nota:
        changes["Nota"] = args.nota
    for label, value in changes.items():
        value = value.strip() or "—"
        idx = next((i for i in range(start + 1, end) if lines[i].startswith(f"- {label}:")), None)
        if idx is None:
            last = max((i for i in range(start + 1, end) if lines[i].startswith("- ")), default=start)
            lines.insert(last + 1, f"- {label}: {value}")
            end += 1
        else:
            lines[idx] = f"- {label}: {value}"
    if changes:
        stamp = next((i for i in range(start + 1, end) if lines[i].startswith("- Atualizado:")), None)
        entry = f"- Atualizado: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}"
        if stamp is None:
            lines.insert(start + 1, entry)
        else:
            lines[stamp] = entry
        write(state, "\n".join(lines) + "\n")
    body = section_text(read(state), "## Agora").strip()
    print(body)
    n = len([ln for ln in body.splitlines() if ln.strip()])
    if n > 15:
        print(f"! Agora com {n} linhas: mova o que é histórico para memory/log.md")
    return 0


def cmd_handoff(args) -> int:
    root = find_root()
    state = root / "memory/state.md"
    agora = section_text(read(state), "## Agora").strip() if state.is_file() else "—"
    feature = next((ln.split(":", 1)[1].strip() for ln in agora.splitlines() if ln.startswith("- Feature ativa:")), "")
    out = [f"# Retomada — {root.name}", "",
           "Projeto com SDD (kit Alicerce). Leia `AGENTS.md` e siga as regras de `.agents/rules/`.",
           "Não releia o histórico; continue do estado abaixo.", "", "## Agora", agora]
    if feature and feature not in ("—", "-"):
        try:
            folder = feature_dir(root, feature)
        except SystemExit:
            folder = None
        if folder:
            out += ["", f"## Artefatos de {folder.name}"]
            for art in artifacts_in(folder):
                fm = parse_fm(read(art))
                out.append(f"- `{art.relative_to(root).as_posix()}` — v{fm.get('versao', '?')} {fm.get('status', '?')}")
            tasks = folder / "tasks.md"
            if tasks.is_file():
                pend = []
                for tid, content in blocks(body_of(read(tasks)), r"^### (T-\d{3}\b.*)$").items():
                    st = re.search(r"\*\*Status:\*\*\s*(.+)", content)
                    if not st or "feita" not in st.group(1).lower():
                        pend.append(f"- {tid.strip()}")
                if pend:
                    out += ["", "## Tasks pendentes", *pend[:8]]
    log = root / "memory/log.md"
    if log.is_file():
        recent = [ln for ln in read(log).splitlines() if ln.startswith("- ")][:3]
        if recent:
            out += ["", "## Últimas etapas", *recent]
    text = "\n".join(out) + "\n"
    if args.arquivo:
        write(root / args.arquivo, text)
        print(f"{args.arquivo} — texto de retomada salvo")
    else:
        print(text)
    return 0


# ───────────────────────── sync (plataformas) ─────────────────────────

def skill_meta(skill_md: Path) -> dict:
    fm = parse_fm(read(skill_md))
    return {"name": fm.get("name", skill_md.parent.name), "description": fm.get("description", "")}


def render_skill_index(root: Path) -> str:
    rows = ["| Skill | Quando usar | Arquivo |", "|---|---|---|"]
    for sk in sorted((root / ".agents/skills").glob("*/SKILL.md")):
        meta = skill_meta(sk)
        desc = meta["description"].split(". Use")[0].replace("|", "/")
        desc = desc[:140] + ("…" if len(desc) > 140 else "")
        rows.append(f"| `{meta['name']}` | {desc} | `{sk.relative_to(root).as_posix()}` |")
    return "\n".join(rows)


def replace_block(text: str, start: str, end: str, content: str) -> str:
    if start in text and end in text:
        pre, _, rest = text.partition(start)
        _, _, post = rest.partition(end)
        return f"{pre}{start}\n{content}\n{end}{post}"
    return text


def mirror_dir(src: Path, dst: Path) -> int:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return 1


def claude_settings(root: Path, manifest: dict) -> None:
    path = root / ".claude/settings.json"
    data = load_json(path, {})
    py = manifest.get("python", "python3")
    hook = lambda name: {"type": "command", "command": f'{py} "${{CLAUDE_PROJECT_DIR}}/.agents/hooks/{name}"'}  # noqa: E731
    ours = {
        "PreToolUse": [
            {"matcher": "Bash", "hooks": [hook("guard_bash.py")]},
            {"matcher": "Write|Edit|MultiEdit", "hooks": [hook("guard_secrets.py")]},
        ],
        "SessionStart": [{"hooks": [hook("session_start.py")]}],
        "UserPromptSubmit": [{"hooks": [hook("prompt_title.py")]}],
        "PreCompact": [{"hooks": [hook("pre_compact.py")]}],
        "Stop": [{"hooks": [hook("stop_guard.py")]}],
    }
    hooks = data.setdefault("hooks", {})
    for event, groups in ours.items():
        kept = [g for g in hooks.get(event, []) if not any(".agents/hooks/" in h.get("command", "") for h in g.get("hooks", []))]
        hooks[event] = kept + groups
    if "statusLine" not in data:
        data["statusLine"] = {"type": "command",
                              "command": f'{py} "${{CLAUDE_PROJECT_DIR:-.}}/.agents/hooks/statusline.py"'}
    perms = data.setdefault("permissions", {})
    defaults = {
        "allow": [f"Bash({py} .agents/bin/alicerce.py *)", "Bash(git status*)", "Bash(git diff*)", "Bash(git log*)"],
        "ask": ["Bash(git push*)"],
        "deny": ["Read(./.env)", "Read(./.env.local)", "Read(./.env.production)", "Read(./.env.development)",
                 "Read(./**/*.pem)", "Read(./**/*.key)", "Read(./secrets/**)", "Bash(git push --force*)"],
    }
    for k, vals in defaults.items():
        cur = perms.setdefault(k, [])
        cur.extend(v for v in vals if v not in cur)
    data = {"$schema": "https://json.schemastore.org/claude-code-settings.json", **data}
    # plugins declarados pelas integrações ativas
    catalog = load_catalog(root)
    for name in manifest.get("integrations", []):
        cl = catalog.get("integrations", {}).get(name, {}).get("claude", {})
        if cl.get("marketplace"):
            mk = cl["marketplace"]
            data.setdefault("extraKnownMarketplaces", {})[mk["name"]] = {"source": {"source": "github", "repo": mk["repo"]}}
        if cl.get("plugin"):
            data.setdefault("enabledPlugins", {})[cl["plugin"]] = True
    dump_json(path, data)


def plugin_provided_skills(root: Path, manifest: dict) -> set[str]:
    catalog = load_catalog(root).get("integrations", {})
    return {n for n in manifest.get("integrations", []) if catalog.get(n, {}).get("claude", {}).get("plugin")}


def cmd_sync(args=None, root: Path | None = None, quiet: bool = False) -> int:
    root = root or find_root()
    manifest = load_json(root / MANIFEST, {})
    platforms = manifest.get("platforms", ["claude"])
    out = []
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        write(agents_md, replace_block(read(agents_md), SKILLS_START, SKILLS_END, render_skill_index(root)))
        out.append("AGENTS.md (índice de skills)")
    if "claude" in platforms:
        skip = plugin_provided_skills(root, manifest)
        cdir = root / ".claude"
        for old in manifest.get("mirrored_skills", []):
            if (cdir / "skills" / old).is_dir():
                shutil.rmtree(cdir / "skills" / old)
        mirrored = []
        for sk in sorted((root / ".agents/skills").glob("*/SKILL.md")):
            if sk.parent.name not in skip:
                mirror_dir(sk.parent, cdir / "skills" / sk.parent.name)
                mirrored.append(sk.parent.name)
        manifest["mirrored_skills"] = mirrored
        if (root / MANIFEST).is_file():
            dump_json(root / MANIFEST, manifest)
        for old in manifest.get("mirrored_agents", []):
            (cdir / "agents" / old).unlink(missing_ok=True)
        manifest["mirrored_agents"] = []
        for ag in sorted((root / ".agents/agents").glob("*.md")):
            write(cdir / "agents" / ag.name, read(ag))
            manifest["mirrored_agents"].append(ag.name)
        if (root / MANIFEST).is_file():
            dump_json(root / MANIFEST, manifest)
        write(cdir / "skills/README.md", "<!-- gerado por alicerce sync — edite em .agents/skills/ -->\n"
              "# Espelho gerado\nNão edite aqui. Fonte: `.agents/skills/`. Regenerar: `alicerce sync`.\n")
        claude_settings(root, manifest)
        out.append(".claude/ (skills, agents, settings.json)")
    pointer = ("Siga `AGENTS.md` na raiz do projeto (instruções, trilhas SDD e índice de skills) e as regras em "
               "`.agents/rules/`. Leia um `SKILL.md` só quando for usá-lo.")
    if "cursor" in platforms:
        write(root / ".cursor/rules/alicerce.mdc",
              "---\ndescription: Kit SDD Alicerce\nalwaysApply: true\n---\n" + pointer + "\n\n"
              "@AGENTS.md\n@.agents/rules/principios.md\n@.agents/rules/comportamento.md\n@.agents/rules/seguranca.md\n")
        out.append(".cursor/rules/alicerce.mdc")
    if "copilot" in platforms:
        write(root / ".github/copilot-instructions.md", "# Instruções do projeto\n\n" + pointer + "\n")
        out.append(".github/copilot-instructions.md")
    if "gemini" in platforms:
        write(root / "GEMINI.md", "@AGENTS.md\n@.agents/rules/principios.md\n@.agents/rules/comportamento.md\n"
              "@.agents/rules/seguranca.md\n")
        out.append("GEMINI.md")
    if not quiet:
        print("sync: " + ", ".join(out))
    return 0


# ───────────────────────── init / update ─────────────────────────

def detect_scenario(target: Path) -> str:
    ignore = {".git", "README.md", "README", "LICENSE", "LICENSE.md", ".gitignore", ".alicerce", ".alicerce-kit", ".DS_Store"}
    content = [p for p in target.iterdir() if p.name not in ignore] if target.exists() else []
    return "existente (brownfield)" if content else "novo (greenfield)"


def render(text: str, ctx: dict) -> str:
    for k, v in ctx.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def merge_marked(existing: str, ours: str) -> str:
    block = f"{MARKER_START}\n{ours.strip()}\n{MARKER_END}"
    if MARKER_START in existing and MARKER_END in existing:
        pre, _, rest = existing.partition(MARKER_START)
        _, _, post = rest.partition(MARKER_END)
        return pre + block + post
    return existing.rstrip() + "\n\n" + block + "\n"


def normalized(rs: str, data: bytes) -> bytes:
    """Hash estável: ignora CRLF/LF (checkout no Windows) e o índice de skills gerado no AGENTS.md."""
    data = data.replace(b"\r\n", b"\n")
    if rs != "AGENTS.md":
        return data
    return replace_block(data.decode("utf-8"), SKILLS_START, SKILLS_END, "").encode("utf-8")


def nhash(rs: str, path: Path) -> str | None:
    return sha256(normalized(rs, path.read_bytes())) if path.is_file() else None


def install_tree(kit: Path, root: Path, ctx: dict, manifest: dict, mode: str) -> dict:
    """mode: 'init' ou 'update'. Retorna resumo {criados, atualizados, conflitos, mesclados}."""
    summary = {"criados": [], "atualizados": [], "conflitos": [], "mesclados": [], "obsoletos": []}
    old_hashes = manifest.get("files", {})
    new_hashes = {}
    kit_rel = {p.as_posix() for p in kit_files(kit)}
    for rel in kit_files(kit):
        rs = rel.as_posix()
        if mode == "update" and is_user_owned(rs):
            continue
        src_text = (kit / rel).read_bytes()
        data = src_text
        if rs in RENDERED:
            data = render(src_text.decode("utf-8"), ctx).encode("utf-8")
        dst = root / rel
        if rs in ("AGENTS.md", "CLAUDE.md") and dst.exists() and MARKER_START in read(dst) or (
                mode == "init" and rs in ("AGENTS.md", "CLAUDE.md") and dst.exists()):
            merged = merge_marked(read(dst), data.decode("utf-8"))
            if rs == "AGENTS.md" and SKILLS_START not in merged:
                merged = merged.replace(MARKER_END, f"{SKILLS_START}\n{SKILLS_END}\n{MARKER_END}")
            write(dst, merged)
            new_hashes[rs] = "marked"
            summary["mesclados"].append(rs)
            continue
        if rs in (".gitignore", ".gitattributes") and dst.exists():
            cur = read(dst).splitlines()
            add = [ln for ln in data.decode().splitlines() if ln and ln not in cur]
            if add:
                write(dst, "\n".join(cur + ["", "# alicerce"] + add) + "\n")
                summary["mesclados"].append(rs)
            continue
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            summary["criados"].append(rs)
        else:
            cur_hash = nhash(rs, dst)
            if cur_hash == sha256(normalized(rs, data)):
                pass
            elif mode == "update" and old_hashes.get(rs) == cur_hash:
                dst.write_bytes(data)
                summary["atualizados"].append(rs)
            else:
                Path(str(dst) + ".alicerce-new").write_bytes(data)
                summary["conflitos"].append(rs)
                new_hashes[rs] = old_hashes.get(rs, cur_hash)
                continue
        if not is_user_owned(rs):
            new_hashes[rs] = sha256(normalized(rs, data))
    if mode == "update":
        for rs, h in old_hashes.items():
            if rs not in kit_rel and h != "marked" and nhash(rs, root / rs) == h:
                summary["obsoletos"].append(rs)
    manifest["files"] = new_hashes
    return summary


def copy_self(root: Path, source_script: Path) -> None:
    dst = root / ".agents/bin/alicerce.py"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if source_script.resolve() != dst.resolve():
        shutil.copy2(source_script, dst)


def print_summary(summary: dict) -> None:
    labels = {"criados": "criados", "atualizados": "atualizados", "mesclados": "mesclados (bloco marcado)",
              "conflitos": "conflitos → revise os arquivos .alicerce-new", "obsoletos": "não usados pela nova versão"}
    for k, label in labels.items():
        if summary[k]:
            print(f"  {len(summary[k]):>3} {label}")
            if k in ("conflitos", "obsoletos", "mesclados"):
                for f in summary[k]:
                    print(f"        {f}")


def cmd_init(args) -> int:
    kit = Path(args.kit) if args.kit else KIT_IN_REPO
    if not kit.is_dir():
        raise SystemExit("kit não encontrado: rode a partir do repositório do Alicerce ou use --kit <pasta>")
    target = Path(args.path).resolve()
    target.mkdir(parents=True, exist_ok=True)
    if (target / MANIFEST).exists() and not args.force:
        raise SystemExit("o projeto já tem o Alicerce; use 'update' (ou --force para reinstalar)")
    scenario = detect_scenario(target)
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    bad = [p for p in platforms if p not in PLATFORMS]
    if bad:
        raise SystemExit(f"plataforma desconhecida: {', '.join(bad)} (opções: {', '.join(PLATFORMS)})")
    kit_version = read(kit.parent / "VERSION").strip() if (kit.parent / "VERSION").is_file() else __version__
    brown = scenario.startswith("existente")
    ctx = {"PROJECT_NAME": args.name or target.name, "DATE": today(), "KIT_VERSION": kit_version,
           "SCENARIO": scenario,
           "NEXT_STEP": "rodar a skill `sdd-onboard` (mapear código e gerar guidelines)" if brown
           else "rodar a skill `sdd-constitution` (princípios e stack)"}
    catalog = load_json(kit / ".agents/integrations.json", {})
    manifest = {"kit_version": kit_version, "project_name": ctx["PROJECT_NAME"], "installed_at": today(),
                "platforms": platforms,
                "python": args.python or ("python" if os.name == "nt" else "python3"),
                "integrations": [] if args.sem_integracoes else expand_profiles(catalog, catalog.get("default_profiles", []))}
    summary = install_tree(kit, target, ctx, manifest, "init")
    copy_self(target, SCRIPT)
    dump_json(target / MANIFEST, manifest)
    cmd_sync(root=target, quiet=True)
    print(f"Alicerce v{kit_version} instalado em {target} — projeto {scenario}")
    print_summary(summary)
    print("\nPróximos passos:")
    print(f"  1. cd {target}")
    print(f"  2. {manifest['python']} .agents/bin/alicerce.py ext install   # skills externas (git) + plugins declarados")
    print(f"  3. {manifest['python']} .agents/bin/alicerce.py ext plan      # comandos de plugin por plataforma")
    print("  4. Abra o agente de IA na pasta e peça: \"use a skill sdd\"")
    return 0


def resolve_kit_source(src: str) -> tuple[Path, Path, tempfile.TemporaryDirectory | None]:
    """Retorna (pasta kit/, script alicerce.py, tmpdir)."""
    p = Path(src)
    if p.is_dir():
        base = p if (p / "kit").is_dir() else p.parent
        return base / "kit", base / "scripts/alicerce.py", None
    tmp = tempfile.TemporaryDirectory(prefix="alicerce-")
    run(["git", "clone", "--depth", "1", src, tmp.name])
    base = Path(tmp.name)
    return base / "kit", base / "scripts/alicerce.py", tmp


def cmd_update(args) -> int:
    root = find_root()
    manifest = load_json(root / MANIFEST, None)
    if manifest is None:
        raise SystemExit("projeto sem .alicerce/manifest.json; use 'init'")
    kit, script, tmp = resolve_kit_source(args.source)
    try:
        if not kit.is_dir():
            raise SystemExit(f"fonte inválida: {args.source} (esperado repositório com kit/)")
        new_version = read(kit.parent / "VERSION").strip() if (kit.parent / "VERSION").is_file() else "?"
        print(f"Atualizando Alicerce {manifest.get('kit_version')} → {new_version}")
        ctx = {"PROJECT_NAME": manifest.get("project_name", root.name), "DATE": today(), "KIT_VERSION": new_version, "SCENARIO": "—",
               "NEXT_STEP": "—"}
        summary = install_tree(kit, root, ctx, manifest, "update")
        copy_self(root, script)
        manifest["kit_version"] = new_version
        manifest["updated_at"] = today()
        dump_json(root / MANIFEST, manifest)
        # sync com o CLI recém-instalado (o processo atual ainda roda o código antigo)
        res = subprocess.run([sys.executable, str(root / ".agents/bin/alicerce.py"), "sync"], cwd=root,
                             capture_output=True, text=True)
        if res.returncode != 0:
            print(f"! sync falhou; rode manualmente 'alicerce sync'\n{res.stderr.strip()}")
        print_summary(summary)
        changelog = kit.parent / "CHANGELOG.md"
        if changelog.is_file():
            print("\nVeja o que mudou em CHANGELOG.md do kit.")
    finally:
        if tmp:
            tmp.cleanup()
    return 0


# ───────────────────────── integrações externas ─────────────────────────

def load_catalog(root: Path) -> dict:
    for cand in (root / ".agents/integrations.json", KIT_IN_REPO / ".agents/integrations.json"):
        if cand.is_file():
            return json.loads(read(cand))
    return {"integrations": {}, "profiles": {}}


def expand_profiles(catalog: dict, profiles: list[str]) -> list[str]:
    out: list[str] = []
    for prof in profiles:
        for name in catalog.get("profiles", {}).get(prof, []):
            if name not in out:
                out.append(name)
    return out


def run(cmd: list[str], cwd: Path | None = None) -> str:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit(f"falhou: {' '.join(cmd)}\n{res.stderr.strip()}")
    return res.stdout.strip()


def fetch_repo(repo: str, ref: str, dest: Path) -> str:
    """Busca `ref` (branch, tag ou commit) com profundidade 1. Retorna o commit exato."""
    run(["git", "init", "-q", str(dest)])
    run(["git", "-C", str(dest), "fetch", "-q", "--depth", "1", repo, ref])
    run(["git", "-C", str(dest), "checkout", "-q", "FETCH_HEAD"])
    return run(["git", "-C", str(dest), "rev-parse", "HEAD"])


SUSPICIOUS = [
    (r"(curl|wget)[^\n|]*\|\s*(ba|z)?sh", "download executado no shell"),
    (r"(?i)ignore (all )?(previous|prior) instructions", "tentativa de sobrescrever instruções"),
    (r"[A-Za-z0-9+/]{200,}={0,2}", "bloco base64 longo"),
    (r"(?i)\b(rm\s+-rf\s+[/~])", "remoção recursiva perigosa"),
]


def scan_text(text: str) -> list[str]:
    return [label for pat, label in SUSPICIOUS if re.search(pat, text)]


def vendor(root: Path, name: str, spec: dict, lock: dict) -> None:
    v = spec["vendor"]
    ref = spec.get("ref", "main")
    with tempfile.TemporaryDirectory(prefix=f"alicerce-{name}-") as tmp:
        tmpdir = Path(tmp)
        commit = fetch_repo(spec["repo"], ref, tmpdir / "repo")
        src = tmpdir / "repo" / v.get("from", ".")
        if not src.exists():
            raise SystemExit(f"{name}: caminho '{v.get('from')}' não existe no repositório (commit {commit[:10]})")
        dst = root / v["to"]
        if dst.exists():
            shutil.rmtree(dst)
        files = {}
        patterns = v.get("files") or ["*"]
        for p in sorted(src.rglob("*")):
            rel = p.relative_to(src)
            if not p.is_file() or ".git" in rel.parts:
                continue
            if not any(fnmatch.fnmatch(rel.as_posix(), pat) for pat in patterns):
                continue
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            files[rel.as_posix()] = sha256(p.read_bytes())
        for lic in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
            lp = tmpdir / "repo" / lic
            if lp.is_file() and lic not in files:
                shutil.copy2(lp, dst / lic)
                files[lic] = sha256(lp.read_bytes())
        if not (dst / "SKILL.md").is_file():
            raise SystemExit(f"{name}: nenhum SKILL.md copiado para {v['to']}")
        alerts = []
        for f in files:
            if f.endswith((".md", ".txt", ".sh", ".py")):
                alerts += [f"{f}: {a}" for a in scan_text(read(dst / f))]
        lock[name] = {"repo": spec["repo"], "ref": ref, "commit": commit, "to": v["to"], "files": files,
                      "installed_at": today()}
        print(f"✓ {name} → {v['to']} (commit {commit[:10]}, {len(files)} arquivo(s))")
        for a in alerts:
            print(f"  ! revise: {a}")


def cmd_ext(args) -> int:
    root = find_root()
    catalog = load_catalog(root)
    integ = catalog.get("integrations", {})
    manifest = load_json(root / MANIFEST, {})
    lock = load_json(root / LOCK, {})
    if args.action == "list":
        active = set(manifest.get("integrations", []))
        prof_of = {n: p for p, names in catalog.get("profiles", {}).items() for n in names}
        print("| Integração | Perfil | Ativa | Vendorizada | Risco |\n|---|---|---|---|---|")
        for name, spec in integ.items():
            vend = lock.get(name, {}).get("commit", "")[:10] or ("—" if "vendor" not in spec else "não")
            print(f"| {name} | {prof_of.get(name, '—')} | {'sim' if name in active else 'não'} | {vend} | "
                  f"{spec.get('risk', '').split(' — ')[0]} |")
        return 0
    names = args.names or expand_profiles(catalog, args.profile or []) or manifest.get("integrations", [])
    unknown = [n for n in names if n not in integ]
    if unknown:
        raise SystemExit(f"integração desconhecida: {', '.join(unknown)}")
    if args.action == "plan":
        for name in names:
            s = integ[name]
            print(f"\n## {name} — {s.get('purpose', '')}")
            print(f"   risco: {s.get('risk', '—')}")
            if s.get("claude", {}).get("commands"):
                print("   Claude Code (dentro da sessão):")
                for c in s["claude"]["commands"]:
                    print(f"     {c}")
            for c in s.get("install", []):
                print(f"   instalar: {c}")
            for c in s.get("run", []):
                print(f"   usar:     {c}")
            if s.get("vendor"):
                print(f"   outras IAs: skill vendorizada em {s['vendor']['to']} (alicerce ext install {name})")
            elif s.get("other_platforms"):
                print(f"   outras IAs: {s['other_platforms']}")
            if s.get("notes"):
                print(f"   nota: {s['notes']}")
        return 0
    if args.action == "install":
        failed = 0
        for name in names:
            s = integ[name]
            if s.get("vendor"):
                try:
                    vendor(root, name, s, lock)
                except SystemExit as exc:
                    print(f"✗ {name}: {exc}")
                    failed += 1
                    continue
            else:
                print(f"• {name}: sem arquivos para vendorizar — veja 'ext plan {name}'")
            if name not in manifest.setdefault("integrations", []):
                manifest["integrations"].append(name)
        dump_json(root / LOCK, lock)
        dump_json(root / MANIFEST, manifest)
        cmd_sync(root=root, quiet=True)
        print("lock: .alicerce/lock.json · espelhos regenerados")
        return 1 if failed else 0
    if args.action == "verify":
        bad = 0
        for name, entry in lock.items():
            for rel, h in entry.get("files", {}).items():
                if file_hash(root / entry["to"] / rel) != h:
                    print(f"✗ {name}: {rel} difere do lock (commit {entry['commit'][:10]})")
                    bad += 1
        print("✓ integrações vendorizadas íntegras" if not bad else f"{bad} divergência(s)")
        return 1 if bad else 0
    return 2


# ───────────────────────── doctor ─────────────────────────

def version_tuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def cmd_doctor(args) -> int:
    root = find_root()
    errors = warns = 0

    def ok(msg):
        print(f"  ✓ {msg}")

    def warn(msg):
        nonlocal warns
        warns += 1
        print(f"  ! {msg}")

    def err(msg):
        nonlocal errors
        errors += 1
        print(f"  ✗ {msg}")

    print(f"Alicerce doctor — {root}")
    manifest = load_json(root / MANIFEST, None)
    if manifest:
        ok(f"kit v{manifest.get('kit_version')} · plataformas: {', '.join(manifest.get('platforms', []))}")
    else:
        err("sem .alicerce/manifest.json (rode init)")
        manifest = {}
    for rel in ("AGENTS.md", "memory/state.md", "memory/constitution.md", ".agents/rules/principios.md",
                ".agents/rules/comportamento.md", ".agents/rules/seguranca.md", ".agents/templates/rules.json"):
        if not (root / rel).is_file():
            err(f"faltando {rel}")
    if sys.version_info < (3, 10):
        warn("Python < 3.10: atualize")
    state = root / "memory/state.md"
    if state.is_file():
        txt = read(state)
        agora = section_text(txt, "## Agora")
        n = len([ln for ln in agora.splitlines() if ln.strip()])
        (warn if n > 15 else ok)(f"state.md › Agora com {n} linha(s) (limite 15)")
        if len(txt.splitlines()) > 150:
            warn("state.md passou de 150 linhas: mova histórico para memory/log.md")
    const = root / "memory/constitution.md"
    if const.is_file() and "_(uma ou duas frases" in read(const):
        warn("constituição sem Propósito: rode sdd-constitution (novo) ou sdd-onboard (existente)")
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        idx = render_skill_index(root)
        (ok if idx in read(agents_md) else warn)("índice de skills no AGENTS.md" +
                                                ("" if idx in read(agents_md) else " desatualizado: rode sync"))
    if "claude" in manifest.get("platforms", []):
        skip = plugin_provided_skills(root, manifest)
        stale = [sk.parent.name for sk in (root / ".agents/skills").glob("*/SKILL.md")
                 if sk.parent.name not in skip and
                 file_hash(root / ".claude/skills" / sk.parent.name / "SKILL.md") != file_hash(sk)]
        (warn if stale else ok)("espelho .claude/skills" + (f" desatualizado ({', '.join(stale)}): rode sync" if stale else " em dia"))
        if not (root / ".claude/settings.json").is_file():
            err("faltando .claude/settings.json (rode sync)")
    changed = [rel for rel, h in manifest.get("files", {}).items()
               if h != "marked" and (root / rel).is_file() and nhash(rel, root / rel) != h]
    if changed:
        warn(f"{len(changed)} arquivo(s) do kit alterados localmente (o update vai gerar .alicerce-new): "
             + ", ".join(changed[:5]) + ("…" if len(changed) > 5 else ""))
    leftovers = list(root.rglob("*.alicerce-new"))
    if leftovers:
        warn(f"{len(leftovers)} arquivo(s) .alicerce-new aguardando revisão")
    lock = load_json(root / LOCK, {})
    catalog = load_catalog(root).get("integrations", {})
    for name in manifest.get("integrations", []):
        if catalog.get(name, {}).get("vendor") and name not in lock:
            warn(f"integração {name} ativa mas não vendorizada: rode 'ext install {name}'")
    for name, entry in lock.items():
        for rel, h in entry.get("files", {}).items():
            p = root / entry["to"] / rel
            if file_hash(p) != h:
                err(f"{name}/{rel} difere do lock (alteração local ou adulteração)")
            elif rel.endswith(".md"):
                for alert in scan_text(read(p)):
                    warn(f"{name}/{rel}: {alert} — revise")
    omni = shutil.which("omniroute")
    if omni:
        try:
            out = subprocess.run([omni, "--version"], capture_output=True, text=True, timeout=10).stdout
            vmin = catalog.get("omniroute", {}).get("min_version", "0")
            if version_tuple(out) and version_tuple(out) < version_tuple(vmin):
                err(f"OmniRoute {out.strip()} < {vmin}: versão com falhas de segurança conhecidas, atualize")
            else:
                ok(f"OmniRoute {out.strip() or '?'}")
        except (OSError, subprocess.SubprocessError):
            warn("OmniRoute instalado, mas a versão não pôde ser lida")
    gi = root / ".gitignore"
    if not gi.is_file() or ".env" not in read(gi):
        warn(".gitignore não protege .env")
    print(f"\n{errors} erro(s), {warns} aviso(s)")
    return 1 if errors else 0


# ───────────────────────── costs ─────────────────────────

def claude_log_dir(root: Path) -> Path | None:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    for p in (root, *root.parents):
        cand = base / re.sub(r"[^A-Za-z0-9]", "-", str(p))
        if cand.is_dir():
            return cand
    return None


def cmd_costs(args) -> int:
    root = find_root()
    logdir = Path(args.logs) if args.logs else claude_log_dir(root)
    if not logdir or not logdir.is_dir():
        print("nenhum log do Claude Code encontrado para este projeto (~/.claude/projects/…)")
        return 1
    since = dt.date.today() - dt.timedelta(days=args.dias) if args.dias else None
    seen: set = set()
    by_day: dict[str, dict] = {}
    by_model: dict[str, dict] = {}
    keys = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    for f in sorted(logdir.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = rec.get("message") or {}
            usage = msg.get("usage") if isinstance(msg, dict) else None
            if not usage:
                continue
            uid = (msg.get("id"), rec.get("requestId"))
            if uid != (None, None) and uid in seen:
                continue
            seen.add(uid)
            day = (rec.get("timestamp") or "")[:10] or "?"
            if since and day != "?" and day < since.isoformat():
                continue
            for bucket, k in ((by_day, day), (by_model, msg.get("model", "?"))):
                acc = bucket.setdefault(k, {x: 0 for x in keys} | {"turnos": 0})
                acc["turnos"] += 1
                for x in keys:
                    acc[x] += int(usage.get(x) or 0)

    def fmt(n):
        return f"{n:,}".replace(",", ".")

    def table(title, data):
        rows = [f"### {title}", "| Chave | Turnos | Entrada | Saída | Cache lido | Cache criado | % cache |",
                "|---|---|---|---|---|---|---|"]
        for k in sorted(data):
            a = data[k]
            total_in = a["input_tokens"] + a["cache_read_input_tokens"] + a["cache_creation_input_tokens"]
            pct = 100 * a["cache_read_input_tokens"] / total_in if total_in else 0
            rows.append(f"| {k} | {a['turnos']} | {fmt(a['input_tokens'])} | {fmt(a['output_tokens'])} | "
                        f"{fmt(a['cache_read_input_tokens'])} | {fmt(a['cache_creation_input_tokens'])} | {pct:.0f}% |")
        return "\n".join(rows)

    report = (f"# Consumo de tokens — {root.name}\n_Gerado em {today()} a partir de {logdir}_\n\n"
              + table("Por dia", by_day) + "\n\n" + table("Por modelo", by_model) +
              "\n\n> % cache alto = contexto estável e barato. Queda brusca indica CLAUDE.md/regras mudando "
              "toda hora ou troca de modelo no meio da sessão.\n")
    write(root / "memory/costs.md", report)
    print(f"memory/costs.md — {sum(a['turnos'] for a in by_day.values())} turnos em {len(by_day)} dia(s)")
    return 0


# ───────────────────────── main ─────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="alicerce", description="Kit SDD Alicerce")
    p.add_argument("--version", action="version", version=f"alicerce {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="instala o kit em um projeto")
    s.add_argument("--path", default=".")
    s.add_argument("--name")
    s.add_argument("--platforms", default="claude,codex", help=f"lista separada por vírgula: {','.join(PLATFORMS)}")
    s.add_argument("--kit", help="pasta kit/ alternativa")
    s.add_argument("--python", help="comando do Python usado nos hooks (padrão: python3; Windows: python)")
    s.add_argument("--sem-integracoes", action="store_true", help="não ativar o perfil 'essencial'")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("update", help="atualiza o kit no projeto")
    s.add_argument("--from", dest="source", required=True, help="pasta do repositório do kit ou URL git")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("sync", help="regenera espelhos de plataforma")
    s.set_defaults(fn=lambda a: cmd_sync(a))

    s = sub.add_parser("new", help="cria specs/NNN-slug")
    s.add_argument("slug")
    s.add_argument("--titulo")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--rapida", action="store_true", help="trilha rápida (quick.md)")
    g.add_argument("--completa", action="store_true", help="marca a feature como trilha completa")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("validate", help="valida artefatos")
    s.add_argument("files", nargs="*")
    s.add_argument("--feature")
    s.add_argument("--all", action="store_true")
    s.add_argument("--strict", action="store_true", help="avisos contam como erro")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("trace", help="rastreabilidade de uma feature")
    s.add_argument("feature")
    s.add_argument("--code", help="pasta onde procurar IDs RF em código/testes")
    s.set_defaults(fn=cmd_trace)

    s = sub.add_parser("approve", help="marca artefato como aprovado")
    s.add_argument("file")
    s.set_defaults(fn=cmd_approve)

    s = sub.add_parser("bump", help="nova versão de um artefato")
    s.add_argument("file")
    s.set_defaults(fn=cmd_bump)

    s = sub.add_parser("log", help="registra etapa em memory/log.md")
    s.add_argument("feature")
    s.add_argument("etapa")
    s.add_argument("resultado", nargs="+")
    s.set_defaults(fn=cmd_log)

    s = sub.add_parser("agora", help="mostra ou atualiza a seção Agora do estado")
    s.add_argument("--etapa")
    s.add_argument("--proximo", help="próximo passo")
    s.add_argument("--feature", help="feature ativa (use '—' para nenhuma)")
    s.add_argument("--bloqueio")
    s.add_argument("--nota", help="observação curta para a próxima sessão")
    s.set_defaults(fn=cmd_agora)

    s = sub.add_parser("handoff", help="texto de retomada para uma sessão nova")
    s.add_argument("--arquivo", help="salvar em arquivo (ex.: .alicerce/cache/handoff.md) em vez de imprimir")
    s.set_defaults(fn=cmd_handoff)

    s = sub.add_parser("doctor", help="diagnóstico")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("costs", help="consumo de tokens do Claude Code")
    s.add_argument("--dias", type=int, default=0)
    s.add_argument("--logs", help="pasta de logs .jsonl (padrão: ~/.claude/projects/<projeto>)")
    s.set_defaults(fn=cmd_costs)

    s = sub.add_parser("ext", help="integrações externas")
    s.add_argument("action", choices=["list", "plan", "install", "verify"])
    s.add_argument("names", nargs="*")
    s.add_argument("--profile", action="append", help="essencial | memoria | economia | gateway")
    s.set_defaults(fn=cmd_ext)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
