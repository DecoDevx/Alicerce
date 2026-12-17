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
  mudanca   registra ajuste pequeno numa feature já especificada (mudancas.md)
  adaptar   detecta um SDD próprio do projeto e ajusta o kit a ele (.alicerce/config.json)
  check     verificação única: specs, rastreio, integridade e os testes/lint do próprio projeto
  ci        o check no GitHub Actions + portão do PR (código sem item de trabalho)
  mapa      gera/atualiza docs/CODEBASE_MAP.md a partir do código (sem plugin)
  githooks  instala os hooks do git (pre-commit, commit-msg, pre-push) para quem não usa IA também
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

__version__ = "1.3.4"

SCRIPT = Path(__file__).resolve()
KIT_IN_REPO = SCRIPT.parent.parent / "kit"
MANIFEST = Path(".alicerce/manifest.json")
LOCK = Path(".alicerce/lock.json")
CONFIG = Path(".alicerce/config.json")
RENDERED = {"AGENTS.md", "CLAUDE.md", "memory/constitution.md", "memory/state.md", "memory/log.md"}
USER_OWNED_PREFIXES = ("memory/", "docs/", "specs/")
USER_OWNED_FILES = {"CLAUDE.md", ".github/pull_request_template.md"}          # criados se faltarem, nunca sobrescritos
MERGED_FILES = {".gitignore", ".gitattributes"}   # linhas acrescentadas, nunca rastreados por hash
FLUXO_START = "<!-- alicerce:fluxo:start -->"
FLUXO_END = "<!-- alicerce:fluxo:end -->"
STAGES = ("specify", "clarify", "plan", "tasks", "implement", "review", "docs")
DEFAULT_CONFIG = {
    "modo": "kit",
    "features": "specs/{NNN}-*",
    "arquivos": {"spec": "spec.md", "plan": "plan.md", "tasks": "tasks.md", "quick": "quick.md",
                 "mudancas": "mudancas.md", "estado": None},
    "decisoes": "docs/decisions",
    "fluxo": {st: f"sdd-{st}" for st in STAGES},
    "portao": {"modo": "aviso",
               "livres": ["specs/**", "docs/**", "memory/**", ".agents/**", ".claude/**", ".alicerce/**",
                          ".github/**", ".vscode/**", "*.md", "*.txt"]},
    "agora_max_caracteres": 1500,
    "regras_completas": None,     # None = sim no modo kit, não no adaptado (o projeto já tem as dele)
    "comandos": {"rapido": None, "completo": None, "lint": None, "timeout_s": 900},
    "agentes": {"revisao": [], "seguranca": [], "testes": []},
    "git": {"hooks": True, "exigir_id_no_commit": False},
    "ci": {"portao_pr": "aviso"},
}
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
    return rel.startswith(USER_OWNED_PREFIXES) or rel in USER_OWNED_FILES


def deep_merge(base: dict, extra: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(root: Path) -> dict:
    return deep_merge(DEFAULT_CONFIG, load_json(root / CONFIG, {}))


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
    last = None
    for line in m.group(1).splitlines():
        if line[:1] in (" ", "\t") and last:          # continuação (YAML | ou >, ou linha quebrada)
            cur = data[last]
            data[last] = (cur + " " if cur else "") + line.strip()
            continue
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if val in ("|", ">", "|-", ">-", "|+", ">+"):
            data[key], last = "", key
            continue
        val = val.strip("'\"")
        last = key
        if val.startswith("[") and val.endswith("]"):
            data[key] = [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
            last = None
        else:
            data[key] = val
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


def validate_file(path: Path, rules: dict, adapted: bool = False) -> Report:
    rep = Report()
    text = read(path)
    fm = parse_fm(text)
    kind = fm.get("artefato")
    if not kind and adapted:
        if not body_of(text).strip():
            rep.warn("arquivo vazio")
        for ph in sorted(set(PLACEHOLDER_RE.findall(text))):
            rep.err(f"placeholder não preenchido: {ph}")
        rep.warn("formato do projeto (sem frontmatter): só validação básica")
        return rep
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
    entries = rule.get("entries") or ({"prefix": "T", "fields": rule["task_fields"]} if rule.get("task_fields") else None)
    if entries:
        prefix = entries["prefix"]
        entry_blocks = blocks(body, rf"^### ({prefix}-\d{{3}})\b")
        if not entry_blocks and not entries.get("optional"):
            rep.err(f"nenhuma entrada no formato '### {prefix}-NNN — título'")
        for eid, content in entry_blocks.items():
            if eid.endswith("#dup"):
                rep.err(f"ID duplicado: {eid[:-4]}")
                continue
            for field in entries["fields"]:
                if field not in content:
                    rep.err(f"{eid} sem campo {field}")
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


def feature_dirs(root: Path, cfg: dict | None = None) -> list[Path]:
    cfg = cfg or load_config(root)
    pattern = cfg["features"].replace("{NNN}", "[0-9][0-9][0-9]")
    return sorted(d for d in root.glob(pattern) if d.is_dir())


def feature_base(root: Path, cfg: dict | None = None) -> Path:
    cfg = cfg or load_config(root)
    return root / cfg["features"].split("{NNN}")[0].rstrip("/")


def feature_dir(root: Path, ident: str) -> Path:
    ident = ident.strip().rstrip("/").split("/")[-1]
    m = re.match(r"\d{3}(-[\w.-]+)?", ident)
    key = m.group(0) if m else ident
    dirs = feature_dirs(root)
    exact = [d for d in dirs if d.name == key]
    matches = exact or [d for d in dirs if d.name.startswith(key)]
    if len(matches) == 1:
        return matches[0]
    where = load_config(root)["features"]
    raise SystemExit(f"feature '{ident}' não encontrada em {where} ({len(matches)} correspondências)")


def artifacts_in(folder: Path, cfg: dict | None = None) -> list[Path]:
    found = [p for p in folder.glob("*.md") if parse_fm(read(p)).get("artefato")]
    if cfg and cfg.get("modo") == "adaptado":
        for name in cfg["arquivos"].values():
            if name and (folder / name).is_file() and folder / name not in found:
                found.append(folder / name)
    return sorted(found)


def cmd_validate(args) -> int:
    root = find_root()
    rules = load_rules(root)
    cfg = load_config(root)
    adapted = cfg.get("modo") == "adaptado"
    targets: list[Path] = [Path(f) for f in args.files]
    if args.feature:
        targets += artifacts_in(feature_dir(root, args.feature), cfg)
    if args.all:
        for d in feature_dirs(root, cfg):
            targets += artifacts_in(d, cfg)
        dec = root / cfg["decisoes"]
        targets += sorted(p for p in dec.glob("*.md") if p.name != "README.md" and parse_fm(read(p)).get("artefato"))
    if not targets:
        print("nada para validar (passe arquivos, --feature NNN ou --all)")
        return 2
    total_err = 0
    for t in targets:
        if not t.is_file():
            print(f"✗ {t}: arquivo não encontrado")
            total_err += 1
            continue
        rep = validate_file(t, rules, adapted)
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

def spec_rfs(folder: Path, cfg: dict | None = None) -> dict[str, str]:
    """RF → prioridade."""
    names = (cfg or DEFAULT_CONFIG)["arquivos"]
    spec = folder / (names.get("spec") or "spec.md")
    if spec.is_file() and not re.search(r"^### RF-\d{3}", read(spec), re.MULTILINE):
        found = sorted(set(re.findall(ID_RE.format("RF"), read(spec))))
        if found:
            return {rid: "?" for rid in found}
    if spec.is_file():
        out = {}
        for rid, content in blocks(body_of(read(spec)), r"^### (RF-\d{3})\b").items():
            if rid.endswith("#dup"):
                continue
            m = re.search(r"\*\*Prioridade:\*\*\s*(\w+)", content)
            out[rid] = m.group(1) if m else "?"
        return out
    quick = folder / (names.get("quick") or "quick.md")
    if quick.is_file():
        return {rid: "Must" for rid in sorted(set(re.findall(ID_RE.format("RF"), body_of(read(quick)))))}
    return {}


def task_map(folder: Path, cfg: dict | None = None) -> dict[str, list[str]]:
    tasks = folder / ((cfg or DEFAULT_CONFIG)["arquivos"].get("tasks") or "tasks.md")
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
    cfg = load_config(root)
    folder = feature_dir(root, args.feature)
    rfs = spec_rfs(folder, cfg)
    if not rfs:
        if cfg.get("modo") == "adaptado":
            print(f"! {folder.name}: a spec do projeto não usa IDs RF-NNN; rastreabilidade por ID indisponível")
            return 0
        print(f"✗ {folder.name}: nenhum RF encontrado (spec.md ou quick.md)")
        return 1
    plan = folder / (cfg["arquivos"].get("plan") or "plan.md")
    plan_txt = body_of(read(plan)) if plan.is_file() else None
    tmap = task_map(folder, cfg)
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
    cfg = load_config(root)
    if cfg.get("modo") == "adaptado":
        print(f"Este projeto usa o próprio fluxo: crie a funcionalidade com {cfg['fluxo'].get('specify') or 'a skill do projeto'}.\n"
              "Para um ajuste pequeno numa funcionalidade existente: alicerce mudanca <feature> \"<pedido>\"")
        return 1
    specs = feature_base(root, cfg)
    specs.mkdir(parents=True, exist_ok=True)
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
           "Projeto com SDD (kit Alicerce). Leia `AGENTS.md` (ou `CLAUDE.md`) e siga as regras de `.agents/rules/`.",
           "Não releia o histórico; continue do estado abaixo.", "", "## Agora", agora]
    if feature and feature not in ("—", "-"):
        try:
            folder = feature_dir(root, feature)
        except SystemExit:
            folder = None
        if folder:
            cfg = load_config(root)
            out += ["", f"## Artefatos de {folder.name}"]
            for art in artifacts_in(folder, cfg):
                fm = parse_fm(read(art))
                info = f"v{fm.get('versao', '?')} {fm.get('status', '?')}" if fm else "formato do projeto"
                out.append(f"- `{art.relative_to(root).as_posix()}` — {info}")
            est_name = cfg["arquivos"].get("estado")
            if est_name and (folder / est_name).is_file():
                tail = [ln for ln in read(folder / est_name).splitlines() if ln.strip()][-6:]
                out += ["", f"## Fim de {est_name}", *tail]
            mud = folder / (cfg["arquivos"].get("mudancas") or "mudancas.md")
            if mud.is_file():
                abertas = [f"- {mid}" for mid, c in blocks(body_of(read(mud)), r"^### (M-\d{3}\b.*)$").items()
                           if re.search(r"\*\*Status:\*\*\s*aberta", c)]
                if abertas:
                    out += ["", "## Mudanças abertas", *abertas[:8]]
            tasks = folder / (cfg["arquivos"].get("tasks") or "tasks.md")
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


LINT_SCRIPTS = ("check", "lint", "typecheck", "boundaries", "rules", "conferir", "conferir:arquitetura")
FAST_SCRIPTS = ("testar:rapido", "test:unit", "test:fast", "test", "testar")
FULL_SCRIPTS = ("testar:tudo", "test:all", "test", "testar")
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "legacy", ".venv", "venv", "vendor"}


def find_package_jsons(root: Path) -> list[Path]:
    out = []
    for depth in ("package.json", "*/package.json", "*/*/package.json"):
        for p in sorted(root.glob(depth)):
            if not any(part in SKIP_DIRS for part in p.relative_to(root).parts):
                out.append(p)
    return out


def detect_commands(root: Path) -> dict:
    found: dict = {"rapido": None, "completo": None, "lint": None}
    pkgs = find_package_jsons(root)
    # o package.json com mais scripts de teste/lint ganha (raiz em caso de empate)
    best = None
    for pkg in pkgs:
        try:
            scripts = json.loads(read(pkg)).get("scripts") or {}
        except (ValueError, OSError):
            continue
        score = sum(1 for k in scripts if k in LINT_SCRIPTS + FAST_SCRIPTS + FULL_SCRIPTS)
        if score and (best is None or score > best[0]):
            best = (score, pkg, scripts)
    if best:
        _, pkg, scripts = best
        rel = pkg.parent.relative_to(root).as_posix()
        pre = "" if rel == "." else f'cd "{rel}" && '
        if "check" in scripts:
            found["lint"] = pre + "npm run check"
        else:
            lint = [k for k in LINT_SCRIPTS if k in scripts]
            if lint:
                found["lint"] = pre + " && ".join(f"npm run {k}" for k in lint)
        fast = next((k for k in FAST_SCRIPTS if k in scripts), None)
        full = next((k for k in FULL_SCRIPTS if k in scripts), None)
        if fast:
            found["rapido"] = pre + ("npm test" if fast == "test" else f"npm run {fast}")
        if full:
            found["completo"] = pre + ("npm test" if full == "test" else f"npm run {full}")
    testar = root / "scripts/testar.py"
    if not found["rapido"] and testar.is_file():
        txt = read(testar)
        found["completo"] = "python3 scripts/testar.py"
        found["rapido"] = "python3 scripts/testar.py --rapido" if "--rapido" in txt else found["completo"]
    if not found["rapido"] and ((root / "pytest.ini").is_file() or "pytest" in (read(root / "pyproject.toml") if (root / "pyproject.toml").is_file() else "")):
        found["rapido"] = found["completo"] = "python3 -m pytest -q"
    if not found["rapido"] and (root / "Makefile").is_file():
        mk = read(root / "Makefile")
        if re.search(r"^test:", mk, re.M):
            found["rapido"] = found["completo"] = "make test"
        if re.search(r"^lint:", mk, re.M):
            found["lint"] = "make lint"
    return found


AGENT_WORDS = {"seguranca": ("segur", "secur", "cripto", "crypto"),
               "testes": ("test", "qa"),
               "revisao": ("revis", "review", "guardi", "arquitet", "architect")}


def detect_agents(root: Path, manifest: dict) -> dict:
    kit_agents = set(manifest.get("mirrored_agents") or [])
    kit_agents |= {p.name for p in (root / ".agents/agents").glob("*.md")}
    out: dict = {"revisao": [], "seguranca": [], "testes": []}
    for ag in sorted((root / ".claude/agents").glob("*.md")):
        if ag.name in kit_agents:
            continue
        fm = parse_fm(read(ag))
        text = slugify(ag.stem + " " + str(fm.get("description", "")))[:300]
        name = fm.get("name", ag.stem)
        for role in ("seguranca", "testes", "revisao"):
            if any(w in text for w in AGENT_WORDS[role]):
                out[role].append(name)
                break
    return out


def ensure_detected(root: Path, manifest: dict) -> list[str]:
    """Preenche comandos/agentes no config quando ainda não foram definidos pela pessoa."""
    path = root / CONFIG
    user = load_json(path, {})
    notes, changed = [], False
    cmds = user.get("comandos") or {}
    if not any(cmds.get(k) for k in ("rapido", "completo", "lint")):
        det = detect_commands(root)
        if any(det.values()):
            user["comandos"] = {**cmds, **{k: v for k, v in det.items() if v}}
            notes.append("comandos do projeto detectados: " + ", ".join(f"{k}=`{v}`" for k, v in det.items() if v))
            changed = True
    ags = user.get("agentes") or {}
    if not any(ags.get(k) for k in ("revisao", "seguranca", "testes")):
        det = detect_agents(root, manifest)
        if any(det.values()):
            user["agentes"] = det
            notes.append("agentes do projeto ligados ao fluxo: " + ", ".join(f"{k}: {', '.join(v)}" for k, v in det.items() if v))
            changed = True
    if changed:
        dump_json(path, user)
    return notes


def run_shell(cmd: str, root: Path, timeout: int) -> tuple[int, str]:
    try:
        res = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=timeout,
                             encoding="utf-8", errors="replace")
        return res.returncode, (res.stdout + res.stderr)
    except subprocess.TimeoutExpired:
        return 124, f"tempo esgotado ({timeout}s)"


def deps_missing(cmd: str, root: Path) -> str | None:
    """npm sem node_modules (quando o package.json tem dependências) → pular com aviso, não reprovar."""
    if "npm " not in cmd:
        return None if "python" not in cmd or shutil.which("python3") or shutil.which("python") else "Python ausente"
    if not shutil.which("npm"):
        return "npm ausente"
    m = re.match(r'cd "([^"]+)" && ', cmd)
    base = root / (m.group(1) if m else ".")
    try:
        pkg = json.loads(read(base / "package.json"))
    except (ValueError, OSError):
        return None
    scripts = pkg.get("scripts") or {}
    names = re.findall(r"npm run ([\w:.-]+)", cmd) + (["test"] if re.search(r"npm test\b", cmd) else [])
    plain = names and all(str(scripts.get(n, "")).startswith("node ") for n in names)
    if not plain and (pkg.get("dependencies") or pkg.get("devDependencies")) and not (base / "node_modules").is_dir() \
            and not (root / "node_modules").is_dir():
        return f"dependências não instaladas (rode npm install em {base.relative_to(root).as_posix() or '.'})"
    return None


def quiet_call(fn, *argv) -> tuple[int, str]:
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = fn(*argv) or 0
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
            buf.write(str(exc.code or ""))
    return code, buf.getvalue()


def run_checks(root: Path, nivel: str, feature: str | None, ci: bool = False) -> list[tuple[str, str, str]]:
    """Devolve [(nome, status ok|falhou|pulado|aviso, detalhe)]."""
    cfg = load_config(root)
    results = []
    parser = build_parser()
    old = Path.cwd()
    os.chdir(root)
    try:
        vargs = ["validate", "--feature", feature] if feature else ["validate", "--all"]
        code, out = quiet_call(lambda: cmd_validate(parser.parse_args(vargs)))
        if code == 2:
            results.append(("specs", "pulado", "nenhum artefato para validar"))
        else:
            tail = "\n".join(ln for ln in out.splitlines() if "ERRO" in ln or ln.startswith("✗"))[:1500]
            results.append(("specs", "ok" if code == 0 else "falhou", tail or out.strip().splitlines()[-1]))
        feats = [feature] if feature else [d.name for d in feature_dirs(root, cfg)
                                           if (d / (cfg["arquivos"].get("tasks") or "tasks.md")).is_file()]
        bad = []
        for f in feats:
            code, out = quiet_call(lambda f=f: cmd_trace(parser.parse_args(["trace", f])))
            if code:
                bad.append(f)
        results.append(("rastreio", "falhou" if bad else ("ok" if feats else "pulado"),
                        ", ".join(bad) or f"{len(feats)} feature(s)"))
        code, out = quiet_call(lambda: cmd_ext(parser.parse_args(["ext", "verify"])))
        results.append(("integrações", "ok" if code == 0 else "falhou", out.strip().splitlines()[-1] if out.strip() else ""))
    finally:
        os.chdir(old)
    if ci and not (cfg.get("ci") or {}).get("rodar_comandos"):
        return results
    cmds = cfg.get("comandos") or {}
    timeout = int(cmds.get("timeout_s") or 900)
    plan = [("lint", cmds.get("lint")), ("testes", cmds.get("completo") if nivel == "completo" else cmds.get("rapido"))]
    for name, cmd in plan:
        if not cmd:
            results.append((name, "pulado", "sem comando no .alicerce/config.json › comandos"))
            continue
        miss = deps_missing(cmd, root)
        if miss:
            results.append((name, "pulado", miss))
            continue
        code, out = run_shell(cmd, root, timeout)
        tail = "\n".join(out.strip().splitlines()[-12:])
        results.append((name, "ok" if code == 0 else "falhou", f"`{cmd}`" + ("" if code == 0 else "\n" + tail)))
    return results


def tree_state(root: Path) -> str:
    try:
        out = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                             capture_output=True, text=True, timeout=10).stdout
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=10).stdout.strip()
        return sha256((head + out).encode())[:16]
    except (OSError, subprocess.SubprocessError):
        return ""


def cmd_check(args) -> int:
    root = find_root()
    nivel = "completo" if args.completo else "rapido"
    results = run_checks(root, nivel, args.feature)
    icons = {"ok": "✓", "falhou": "✗", "pulado": "·", "aviso": "!"}
    print(f"alicerce check ({nivel}) — {root.name}")
    for name, st, detail in results:
        first, _, rest = detail.partition("\n")
        print(f"  {icons[st]} {name:<12} {first}")
        if st == "falhou" and rest:
            print("\n".join("      " + ln for ln in rest.splitlines()))
    failed = [r for r in results if r[1] == "falhou"]
    cache = root / ".alicerce/cache/ultimo-check.json"
    dump_json(cache, {"quando": dt.datetime.now().isoformat(timespec="seconds"), "nivel": nivel,
                      "ok": not failed, "arvore": tree_state(root), "falhas": [r[0] for r in failed]})
    skipped = [r[0] for r in results if r[1] == "pulado" and r[0] in ("lint", "testes") and "sem comando" not in r[2]]
    if failed:
        print(f"\nNÃO PRONTO: {len(failed)} falha(s)")
    elif skipped:
        print(f"\nPRONTO EM PARTE: {', '.join(skipped)} não rodou (veja o motivo acima)")
    else:
        print("\nPRONTO: tudo verde")
    return 1 if failed else 0


def changed_files(root: Path, base: str) -> list[str]:
    for ref in (f"{base}...HEAD", f"{base}..HEAD"):
        res = subprocess.run(["git", "-C", str(root), "diff", "--name-only", ref], capture_output=True, text=True)
        if res.returncode == 0:
            return [ln for ln in res.stdout.splitlines() if ln.strip()]
    return []


def is_free(rel: str, cfg: dict) -> bool:
    free = ["specs/**", "docs/**", "memory/**", ".agents/**", ".claude/**", ".alicerce/**", ".github/**",
            ".vscode/**", ".cursor/**", "*.md", "*.mdc", "*.txt", ".gitignore", ".gitattributes", ".githooks/**"]
    free += list((cfg.get("portao") or {}).get("livres") or [])
    return any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(Path(rel).name, g) for g in free)


def cmd_ci(args) -> int:
    root = find_root()
    cfg = load_config(root)
    gh = os.environ.get("GITHUB_ACTIONS") == "true"
    results = run_checks(root, "rapido", None, ci=True)
    base = args.base or (f"origin/{os.environ['GITHUB_BASE_REF']}" if os.environ.get("GITHUB_BASE_REF") else None)
    if base:
        files = changed_files(root, base)
        code = [f for f in files if not is_free(f, cfg)]
        specs_base = cfg["features"].split("{NNN}")[0].rstrip("/") or "specs"
        touched_specs = [f for f in files if f.startswith(specs_base + "/")]
        mode = (cfg.get("ci") or {}).get("portao_pr", "aviso")
        if code and not touched_specs and mode != "desligado":
            amostra = ", ".join(code[:5]) + (" …" if len(code) > 5 else "")
            msg = (f"{len(code)} arquivo(s) de código mudaram sem nenhuma mudança em {specs_base}/ ({amostra}). "
                   "Registre o item de trabalho no mesmo PR: alicerce mudanca <feature> \"<pedido>\" (ou task/quick).")
            results.append(("portão do PR", "falhou" if mode == "bloqueio" else "aviso", msg))
        else:
            results.append(("portão do PR", "ok", f"{len(code)} arquivo(s) de código, {len(touched_specs)} de specs"))
    for name, st, detail in results:
        first = detail.splitlines()[0] if detail else ""
        line = f"{name}: {first}"
        if gh and st in ("falhou", "aviso"):
            print(f"::{'error' if st == 'falhou' else 'warning'} title=Alicerce · {name}::{first}")
        print(("✓ " if st == "ok" else "✗ " if st == "falhou" else "! " if st == "aviso" else "· ") + line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("### Alicerce\n\n| Verificação | Resultado | Detalhe |\n|---|---|---|\n")
            for name, st, detail in results:
                fh.write(f"| {name} | {st} | {(detail.splitlines() or [''])[0].replace('|', '/')} |\n")
    return 1 if any(r[1] == "falhou" for r in results) else 0


HOOK_SCRIPT = """#!/bin/sh
# Gerado por alicerce githooks. Pular uma vez: ALICERCE_SKIP=1 git ...
[ -n "$ALICERCE_SKIP" ] && exit 0
ROOT=$(git rev-parse --show-toplevel)
CLI="$ROOT/.agents/bin/alicerce.py"
[ -f "$CLI" ] || exit 0
if command -v python3 >/dev/null 2>&1; then PY=python3; elif command -v python >/dev/null 2>&1; then PY=python; else
  echo "alicerce: Python não encontrado; hook {name} ignorado" >&2; exit 0; fi
exec "$PY" "$CLI" githook {name} "$@"
"""


def cmd_githooks(args) -> int:
    root = getattr(args, "root", None) or find_root()
    hooks_dir = root / ".githooks"
    current = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True,
                             text=True).stdout.strip()
    if args.remover:
        if current == ".githooks":
            subprocess.run(["git", "-C", str(root), "config", "--unset", "core.hooksPath"])
        print("hooks do git desligados neste clone")
        return 0
    if (root / ".husky").is_dir() or (current and current != ".githooks"):
        print(f"! o projeto já usa outro gerenciador de hooks ({current or '.husky'}). Chame no hook existente:\n"
              "  python3 .agents/bin/alicerce.py githook pre-commit|pre-push|commit-msg")
        return 1
    for name in ("pre-commit", "commit-msg", "pre-push"):
        path = hooks_dir / name
        write(path, HOOK_SCRIPT.replace("{name}", name))
        path.chmod(0o755)
    res = subprocess.run(["git", "-C", str(root), "config", "core.hooksPath", ".githooks"], capture_output=True)
    if res.returncode:
        print("! não consegui ajustar core.hooksPath (isto é um repositório git?)")
        return 1
    print(".githooks/ instalado (pre-commit, commit-msg, pre-push) e ativo neste clone")
    return 0


def staged(root: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--name-only", "--diff-filter=ACM"],
                         capture_output=True, text=True).stdout
    return [ln for ln in out.splitlines() if ln.strip()]


def cmd_githook(args) -> int:
    root = find_root()
    cfg = load_config(root)
    sys.path.insert(0, str(root / ".agents/hooks"))
    if args.nome == "pre-commit":
        try:
            from guard_secrets import check as secret_check  # type: ignore
        except ImportError:
            secret_check = None
        problems = []
        for rel in staged(root):
            blob = subprocess.run(["git", "-C", str(root), "show", f":{rel}"], capture_output=True)
            if b"\0" in blob.stdout[:8000]:
                continue
            text = blob.stdout.decode("utf-8", errors="replace")
            reason = secret_check({"file_path": rel, "content": text}) if secret_check else None
            if reason:
                problems.append(f"{rel}: {reason}")
        specs_base = cfg["features"].split("{NNN}")[0].rstrip("/") or "specs"
        spec_files = [f for f in staged(root) if f.startswith(specs_base + "/") and f.endswith(".md")]
        if spec_files:
            rules = load_rules(root)
            adapted = cfg.get("modo") == "adaptado"
            for rel in spec_files:
                if parse_fm(read(root / rel)).get("artefato"):
                    rep = validate_file(root / rel, rules, adapted)
                    problems += [f"{rel}: {e}" for e in rep.errors]
        if problems:
            print("alicerce pre-commit bloqueou:\n  " + "\n  ".join(problems[:20]) +
                  "\n(para pular uma vez: ALICERCE_SKIP=1 git commit ...)", file=sys.stderr)
            return 1
        return 0
    if args.nome == "commit-msg":
        if not (cfg.get("git") or {}).get("exigir_id_no_commit"):
            return 0
        msg = read(Path(args.resto[0])) if args.resto else ""
        if re.search(r"\b(RF|T|M|RN|ADR|BDR|SDR|DDR)-\d{3}\b|\b\d{3}-[a-z0-9-]+|\bT-?\d+", msg) or msg.startswith(("Merge", "Revert")):
            return 0
        print("alicerce commit-msg: cite o item de trabalho (ex.: 002-pre M-004, T-012, RF-003).", file=sys.stderr)
        return 1
    if args.nome == "pre-push":
        cache = load_json(root / ".alicerce/cache/ultimo-check.json", {})
        if cache.get("ok") and cache.get("arvore") == tree_state(root):
            return 0
        parser = build_parser()
        code, out = quiet_call(lambda: cmd_check(parser.parse_args(["check"])))
        if code:
            print(out + "\nalicerce pre-push: check falhou (para pular uma vez: ALICERCE_SKIP=1 git push)",
                  file=sys.stderr)
        return code
    return 0


MAPA_START = "<!-- alicerce:mapa:start -->"
MAPA_END = "<!-- alicerce:mapa:end -->"
MAPA_SKIP = SKIP_DIRS | {".agents", ".claude", ".alicerce", ".githooks", ".cursor", "coverage", "__pycache__",
                         ".next", ".turbo", "target", "out", ".idea", ".vscode"}
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml", "build.gradle",
             "composer.json", "Gemfile", "Dockerfile", "docker-compose.yml", "wrangler.toml", "vite.config.js",
             "tsconfig.json", "Makefile")
ENTRY_NAMES = re.compile(r"^(index|main|app|server|cli|worker)\.(html|js|mjs|cjs|ts|tsx|jsx|py|go|rs)$")
CODE_EXT = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".go", ".rs", ".java", ".kt", ".cs", ".php", ".rb",
            ".html", ".css", ".scss", ".vue", ".svelte", ".sql", ".sh", ".ps1", ".bat", ".cmd", ".swift", ".c", ".cpp", ".h"}


def scan_code(root: Path) -> list[tuple[str, int]]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in MAPA_SKIP and not d.startswith(".git"))
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.suffix.lower() not in CODE_EXT and fn not in MANIFESTS:
                continue
            try:
                if p.stat().st_size > 2_000_000:
                    continue
                n = sum(1 for _ in p.open("rb"))
            except OSError:
                continue
            out.append((p.relative_to(root).as_posix(), n))
    return out


def render_mapa(root: Path) -> str:
    files = scan_code(root)
    by_dir: dict[str, list] = {}
    for rel, n in files:
        parts = rel.split("/")
        key = "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) > 1 else ".")
        by_dir.setdefault(key, []).append((rel, n))
    exts: dict[str, int] = {}
    for rel, n in files:
        e = Path(rel).suffix.lower() or Path(rel).name
        exts[e] = exts.get(e, 0) + n
    total = f"{sum(n for _, n in files):,}".replace(",", ".")
    lines = [MAPA_START, f"_Gerado por `alicerce mapa` em {today()} · {len(files)} arquivos · "
             f"{total} linhas. Esta parte é refeita a cada execução; escreva fora dela._",
             "", "### Linguagens (linhas)",
             ", ".join(f"`{e}` " + f"{n:,}".replace(",", ".") for e, n in sorted(exts.items(), key=lambda x: -x[1])[:10]),
             "", "### Pastas", "| Pasta | Arquivos | Linhas | Exemplos |", "|---|---|---|---|"]
    for key in sorted(by_dir, key=lambda k: -sum(n for _, n in by_dir[k]))[:40]:
        items = by_dir[key]
        ex = ", ".join(f"`{Path(r).name}`" for r, _ in sorted(items, key=lambda x: -x[1])[:3])
        total = f"{sum(n for _, n in items):,}".replace(",", ".")
        lines.append(f"| `{key}` | {len(items)} | {total} | {ex} |")
    manis = [r for r, _ in files if Path(r).name in MANIFESTS]
    if manis:
        lines += ["", "### Manifestos e configuração", *[f"- `{m}`" for m in manis[:25]]]
    pk = root / "package.json"
    if pk.is_file():
        try:
            scripts = json.loads(read(pk)).get("scripts") or {}
            if scripts:
                lines += ["", "### Scripts (package.json da raiz)", *[f"- `{k}`: `{v[:90]}`" for k, v in list(scripts.items())[:20]]]
        except ValueError:
            pass
    entries = [r for r, _ in files if ENTRY_NAMES.match(Path(r).name) and r.count("/") <= 3]
    if entries:
        lines += ["", "### Pontos de entrada prováveis", *[f"- `{e}`" for e in entries[:15]]]
    tests = sorted({r.split("/")[0] + ("/" + r.split("/")[1] if r.count("/") > 1 else "")
                    for r, _ in files if re.search(r"(^|/)(tests?|testes|e2e|__tests__|spec)(/|$)|\.(test|spec)\.", r, re.I)})
    if tests:
        lines += ["", "### Onde ficam os testes", *[f"- `{t}`" for t in tests[:12]]]
    big = sorted(files, key=lambda x: -x[1])[:10]
    lines += ["", "### Maiores arquivos (candidatos a quebrar)", *[f"- `{r}` — {n} linhas" for r, n in big], MAPA_END]
    return "\n".join(lines)


def cmd_mapa(args) -> int:
    root = find_root()
    path = root / "docs/CODEBASE_MAP.md"
    block = render_mapa(root)
    if path.is_file():
        text = read(path)
        if MAPA_START in text and MAPA_END in text:
            text = replace_block(text, MAPA_START, MAPA_END, block.split("\n", 1)[1].rsplit("\n", 1)[0])
        else:
            text = text.rstrip() + "\n\n## Inventário automático\n" + block + "\n"
    else:
        text = (f"# Mapa do código — {root.name}\n\n"
                "## Visão geral\n_(o que o sistema faz e como as partes se ligam — preencher pela IA, com diagrama Mermaid)_\n\n"
                "## Onde mexer\n| Quero mudar… | Arquivo/pasta |\n|---|---|\n\n"
                "## Fluxos principais\n_(caminho de uma requisição/ação do começo ao fim)_\n\n"
                "## Inventário automático\n" + block + "\n")
    write(path, text)
    print("docs/CODEBASE_MAP.md — inventário atualizado"
          + ("" if "_(o que o sistema faz" not in text else "; preencha Visão geral, Onde mexer e Fluxos"))
    return 0


def cmd_mudanca(args) -> int:
    root = find_root()
    cfg = load_config(root)
    folder = feature_dir(root, args.feature)
    path = folder / (cfg["arquivos"].get("mudancas") or "mudancas.md")
    if args.fechar or args.descartar:
        mid = (args.fechar or args.descartar).upper()
        if not path.is_file():
            raise SystemExit(f"{path.relative_to(root)} não existe")
        text = read(path)
        lines = text.splitlines()
        start = next((i for i, ln in enumerate(lines) if re.match(rf"^### {mid}\b", ln)), None)
        if start is None:
            raise SystemExit(f"{mid} não encontrada")
        novo = "feita" if args.fechar else "descartada"
        for i in range(start + 1, len(lines)):
            if lines[i].startswith("### ") or lines[i].startswith("## "):
                break
            if lines[i].startswith("- **Status:**"):
                lines[i] = f"- **Status:** {novo} ({today()})"
                break
        write(path, "\n".join(lines) + "\n")
        print(f"{mid} — {novo}")
        return 0
    if not args.titulo:
        raise SystemExit("informe o pedido: alicerce mudanca <feature> \"<pedido>\"")
    if not path.is_file():
        tpl = read(templates_dir(root) / "mudancas.md")
        spec = folder / (cfg["arquivos"].get("spec") or "spec.md")
        spec_ver = parse_fm(read(spec)).get("versao", "1") if spec.is_file() else "1"
        tpl = (tpl.replace("{{FEATURE}}", folder.name).replace("{{FEATURE_TITLE}}", folder.name)
               .replace("{{SPEC_VER}}", spec_ver))
        if cfg.get("modo") == "adaptado":
            tpl = re.sub(r"baseado_em: \[.*?\]", "baseado_em: []", tpl)
        write(path, tpl)
    text = read(path)
    nums = [int(n) for n in re.findall(r"^### M-(\d{3})", text, re.MULTILINE)]
    mid = f"M-{(max(nums) if nums else 0) + 1:03d}"
    entry = (f"\n### {mid} — {args.titulo.strip()}\n"
             f"- **Pedido:** {today()}{' · ' + args.quem if args.quem else ''}\n"
             f"- **RF:** {args.rf or '—'}\n"
             f"- **Critério:** {args.criterio or 'Dado … Quando … Então …'}\n"
             f"- **Status:** aberta\n")
    write(path, text.rstrip() + "\n" + entry)
    print(f"{path.relative_to(root).as_posix()} — {mid} aberta")
    if not args.criterio:
        print("  ! preencha o Critério (Dado/Quando/Então) antes de implementar")
    return 0


STAGE_WORDS = {
    "specify": ("especificar", "specify", "spec", "prd", "requisit"),
    "clarify": ("esclarecer", "clarify", "clarificar", "duvida"),
    "plan": ("planejar", "plan", "techspec", "plano"),
    "tasks": ("tarefas", "tasks", "backlog"),
    "implement": ("implementar", "implement", "codar"),
    "review": ("conferir", "review", "revisar", "revisao"),
    "docs": ("entregar", "deliver", "release", "docs", "publicar"),
}
FILE_WORDS = {
    "spec": ("spec.md", "especificacao.md", "prd.md", "requisitos.md"),
    "plan": ("plan.md", "plano.md", "techspec.md", "design.md"),
    "tasks": ("tasks.md", "tarefas.md", "todo.md"),
    "estado": ("estado.md", "status.md", "state.md"),
}


def detect_layout(root: Path) -> dict | None:
    """Procura um SDD próprio (pastas NNN-* com spec/plano/tarefas, ADRs, skills do projeto)."""
    best = None
    for base in [root / "specs", *sorted(d for d in root.glob("specs/*") if d.is_dir()),
                 *sorted(d for d in root.glob("docs/*") if d.is_dir()), root / "docs"]:
        if not base.is_dir():
            continue
        kids = [d for d in base.iterdir() if d.is_dir() and re.match(r"^\d{3}-", d.name)]
        if len(kids) >= 1 and (best is None or len(kids) > best[1]):
            best = (base, len(kids), kids)
    if not best:
        return None
    base, _, kids = best
    names: dict[str, str | None] = {}
    files = {f.name.lower(): f.name for d in kids for f in d.glob("*.md")}
    for kind, opts in FILE_WORDS.items():
        names[kind] = next((files[o] for o in opts if o in files), None)
    rel = base.relative_to(root).as_posix()
    cfg = {"features": f"{rel}/{{NNN}}-*", "arquivos": {**DEFAULT_CONFIG["arquivos"], **names}}
    for cand in ("specs/adr", "docs/adr", "docs/decisions", "adr", "docs/decisoes"):
        if (root / cand).is_dir() and any((root / cand).glob("*.md")):
            cfg["decisoes"] = cand
            break
    kit_skills = {d.name for d in (root / ".agents/skills").glob("*")} if (root / ".agents/skills").is_dir() else set()
    fluxo = {}
    for sk in sorted((root / ".claude/skills").glob("*/SKILL.md")):
        name = sk.parent.name
        if name in kit_skills or name.startswith("sdd"):
            continue
        tokens = slugify(name).split("-")
        for stage in ("review", "clarify", "plan", "tasks", "implement", "docs", "specify"):
            if stage not in fluxo and any(t.startswith(w) for t in tokens for w in STAGE_WORDS[stage]):
                fluxo[stage] = f"/{name}"
                break
    own_names = cfg["arquivos"]["plan"] not in (None, "plan.md") or cfg["arquivos"]["tasks"] not in (None, "tasks.md")
    if fluxo or own_names or rel != "specs":
        cfg["modo"] = "adaptado"
        cfg["fluxo"] = {st: fluxo.get(st) for st in STAGES}
    else:
        cfg["modo"] = "kit"
    return cfg


def cmd_adaptar(args) -> int:
    root = find_root()
    found = detect_layout(root)
    if not found:
        print("Nenhum SDD próprio encontrado: o kit segue no modo padrão (specs/NNN-slug/).")
        return 0
    cfg = deep_merge(load_json(root / CONFIG, {}), found)
    print(json.dumps(cfg, indent=2, ensure_ascii=False))
    if args.salvar:
        dump_json(root / CONFIG, deep_merge(load_json(root / CONFIG, {}), found))
        cmd_sync(root=root, quiet=True)
        print(f"\n.alicerce/config.json salvo (modo {cfg['modo']}); regras regeneradas.")
    else:
        print("\nRevise e rode de novo com --salvar para aplicar.")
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
            {"matcher": "Write|Edit|MultiEdit", "hooks": [hook("spec_gate.py")]},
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


def verificacao_text(cfg: dict) -> list[str]:
    c, a = cfg.get("comandos") or {}, cfg.get("agentes") or {}
    partes = [f"lint `{c['lint']}`" if c.get("lint") else "", f"testes `{c['rapido']}`" if c.get("rapido") else ""]
    partes = [x for x in partes if x]
    out = ["", "## Pronto = `alicerce check`",
           "- Antes de dizer que uma task ou mudança está pronta: `python3 .agents/bin/alicerce.py check` "
           f"(specs, rastreio, integrações{', ' + ', '.join(partes) if partes else ''}). "
           + (f"Antes do PR: `check --completo` (`{c['completo']}`)." if c.get("completo") and c.get("completo") != c.get("rapido")
              else "Antes do PR, rode-o de novo."),
           "- Falhou: corrija e rode de novo. Não declare pronto com check vermelho; se não der para rodar, diga por quê."]
    papeis = [(k, v) for k, v in (("revisão", a.get("revisao")), ("segurança", a.get("seguranca")),
                                  ("testes", a.get("testes"))) if v]
    if papeis:
        out.append("- Agentes do projeto (use-os no implement e no review, além dos do kit): "
                   + "; ".join(f"{k} → {', '.join('`' + x + '`' for x in v)}" for k, v in papeis) + ".")
    return out


def fluxo_text(cfg: dict) -> str:
    """Bloco 'como o SDD funciona aqui', igual para AGENTS.md e .claude/rules."""
    return fluxo_base(cfg) + "\n" + "\n".join(verificacao_text(cfg)[1:])


def fluxo_base(cfg: dict) -> str:
    f, a = cfg["fluxo"], cfg["arquivos"]
    feats = cfg["features"].replace("{NNN}", "NNN")
    mud = a.get("mudancas") or "mudancas.md"
    if cfg.get("modo") == "adaptado":
        etapas = " → ".join(f"{st} `{f[st]}`" for st in STAGES if f.get(st)) or "ver o README das specs"
        arqs = ", ".join(f"{k} `{v}`" for k, v in a.items() if v and k in ("spec", "plan", "tasks", "estado"))
        return "\n".join([
            "## SDD neste projeto (modo adaptado)",
            "Este projeto já tinha SDD próprio; o kit se adapta a ele e **as regras do projeto prevalecem em conflito**.",
            f"- Etapas: {etapas}.",
            f"- Funcionalidades em `{feats}/` ({arqs}); decisões em `{cfg['decisoes']}/`.",
            f"- Código só com item de trabalho: tarefa planejada ou mudança aberta em `{mud}` da funcionalidade "
            "(`alicerce mudanca <feature> \"<pedido>\"` para ajuste pequeno).",
            "- O kit cuida de: sessão e estado (`memory/state.md › Agora`), checkpoint, segurança e verificação.",
        ])
    return "\n".join([
        "## SDD neste projeto",
        f"- **Spec manda no código.** Código só com item de trabalho aprovado da feature ativa: task em "
        f"`{a['tasks']}`, `{a['quick']}` aprovado ou mudança aberta em `{mud}`.",
        "- Trilhas: **rápida** `sdd-quick` (bug, ajuste ≤ 1 dia) · **padrão** "
        f"`{f['specify']}` → `{f['plan']}` → `{f['tasks']}` → `{f['implement']}` → `{f['review']}` · "
        f"**completa** + `{f['clarify']}`, `sdd-analyze`, `sdd-sync`, `sdd-decision`. Na dúvida: skill `sdd`.",
        "- Ajuste pequeno numa feature já especificada: `alicerce mudanca <feature> \"<pedido>\"` (sem pasta nova).",
        f"- Features em `{feats}/`; decisões em `{cfg['decisoes']}/`; constituição em `memory/constitution.md`;"
        " guidelines em `docs/guidelines/`; mapa do código em `docs/CODEBASE_MAP.md`.",
        "- Projeto existente sem estrutura: `sdd-onboard`. Projeto novo: `sdd-constitution`.",
    ])


def strip_title(text: str) -> str:
    lines = text.strip().splitlines()
    return "\n".join(lines[1:]).strip() if lines and lines[0].startswith("# ") else text.strip()


def render_claude_rules(root: Path, cfg: dict, manifest: dict) -> tuple[str, str]:
    py = manifest.get("python", "python3")
    rules_dir = root / ".agents/rules"
    parts = [
        "<!-- gerado por `alicerce sync` a partir de .agents/ e .alicerce/config.json — não edite aqui -->",
        "# Kit Alicerce",
        "",
        fluxo_text(cfg),
        "",
        "## Sessão (skill `sdd-sessao`)",
        "- O estado chega no início da sessão (seção `## Agora` de `memory/state.md`); não releia o arquivo inteiro.",
        f"- Agora: só o presente, até 15 linhas curtas e {cfg['agora_max_caracteres']} caracteres "
        "(Etapa, Próximo passo, Feature ativa, Bloqueios). Histórico vai para `memory/log.md`.",
        f"- Uma etapa por sessão. Ao fechar etapa/task ou com contexto ≥ 70%: `{py} .agents/bin/alicerce.py agora …` "
        "+ `alicerce log …`, depois sessão limpa.",
        "",
        "## Ferramentas",
        f"- `{py} .agents/bin/alicerce.py` validate · trace · agora · log · mudanca · handoff · doctor.",
        "- Busca ampla no código → subagente `explorer`; revisão independente → `spec-reviewer`.",
        "- Use Plan Mode para planejar; saia dele só com a spec aprovada.",
    ]
    full = cfg.get("regras_completas")
    if full is None:
        full = cfg.get("modo") != "adaptado"
    if not full:
        parts += ["", "Regras de engenharia, comportamento e segurança: as do projeto (CLAUDE.md, constituição). "
                  "As do kit ficam em `.agents/rules/` para consulta."]
    for name in ("principios.md", "comportamento.md", "seguranca.md") if full else ():
        src = rules_dir / name
        if src.is_file():
            body = strip_title(read(src))
            title = read(src).strip().splitlines()[0].lstrip("# ").strip()
            parts += ["", f"# {title}", body]
    main = "\n".join(parts) + "\n"
    a = cfg["arquivos"]
    globs = [cfg["features"].split("{NNN}")[0].rstrip("/") + "/**", cfg["decisoes"].rstrip("/") + "/**"]
    head = "---\npaths:\n" + "".join(f'  - "{g}"\n' for g in dict.fromkeys(globs)) + "---\n"
    head += "<!-- gerado por `alicerce sync` — carregado só quando a IA mexe em specs ou decisões -->\n"
    if cfg.get("modo") == "adaptado":
        body = "\n".join([
            "# Artefatos SDD (modo adaptado)",
            "- Siga o formato que o projeto já usa (veja o README da pasta de specs e uma funcionalidade recente).",
            f"- Ao terminar uma etapa, atualize o estado da funcionalidade (`{a.get('estado') or 'estado'}`) e o "
            "`## Agora` (`alicerce agora`).",
            f"- Ajustes pequenos: uma entrada por pedido em `{a.get('mudancas') or 'mudancas.md'}` "
            "(`alicerce mudanca`), fechada com `--fechar M-NNN` quando entregue.",
            "- Decisão técnica nova vira registro na pasta de decisões, não parágrafo solto.",
        ])
    else:
        body = "\n".join([
            "# Artefatos SDD",
            "- Crie a partir de `.agents/templates/`; frontmatter obrigatório: `artefato`, `feature`, `versao`, "
            "`status` (rascunho | aprovado | obsoleto), `baseado_em`.",
            "- IDs: RF-NNN, RNF-NNN, RN-NNN, T-NNN, M-NNN. Todo RF com Gherkin (Dado/Quando/Então).",
            "- Mudou artefato aprovado → `alicerce bump <arquivo>` (os que dependem dele ficam desatualizados).",
            "- Aprovação só depois do \"ok\" do usuário → `alicerce approve <arquivo>`.",
            "- Antes de concluir a etapa: `alicerce validate --feature NNN` e `alicerce trace NNN` sem erro.",
            "- Spec sem tecnologia; termo vago vira métrica ou questão em aberto.",
        ])
    return main, head + body + "\n"


CLAUDE_SKELETON = """# {{PROJECT_NAME}}

Instruções deste projeto que a IA precisa em toda sessão. O kit Alicerce (fluxo SDD, sessão e segurança)
chega sozinho por `.claude/rules/alicerce.md`: não copie nada dele para cá.

## Comandos
- Instalar: _(preencher)_
- Testar: _(preencher)_
- Rodar: _(preencher)_

## Convenções e restrições
- _(o que não dá para descobrir lendo o código: limites do ambiente, regras de negócio críticas, LGPD)_
"""

OLD_CLAUDE_IMPORTS = ("@AGENTS.md", "@.agents/rules/principios.md", "@.agents/rules/comportamento.md",
                      "@.agents/rules/seguranca.md")


def migrate_claude_md(root: Path, manifest: dict) -> list[str]:
    """Kit ≤ 1.1: bloco/imports no CLAUDE.md. Agora o kit chega por .claude/rules; o CLAUDE.md é do projeto."""
    notes = []
    path = root / "CLAUDE.md"
    stale_new = root / "CLAUDE.md.alicerce-new"
    if stale_new.is_file():
        stale_new.unlink()
        notes.append("CLAUDE.md.alicerce-new removido (o CLAUDE.md agora é só do projeto)")
    if not path.is_file():
        return notes
    text = read(path)
    orig = text
    if MARKER_START in text and MARKER_END in text:
        pre, _, rest = text.partition(MARKER_START)
        _, _, post = rest.partition(MARKER_END)
        text = (pre.rstrip() + "\n\n" + post.lstrip()).strip() + "\n"
    lines = [ln for ln in text.splitlines() if ln.strip() not in OLD_CLAUDE_IMPORTS]
    if "# Específico do Claude Code" in lines:
        i = lines.index("# Específico do Claude Code")
        j = i + 1
        while j < len(lines) and (lines[j].startswith("- ") or not lines[j].strip()):
            j += 1
        lines = lines[:i] + lines[j:]
    text = "\n".join(lines).strip()
    if text != orig.strip():
        if not text:
            text = render(CLAUDE_SKELETON, {"PROJECT_NAME": manifest.get("project_name", root.name)}).strip()
        write(path, text + "\n")
        notes.append("CLAUDE.md: imports/bloco antigo do kit retirados (o kit chega por .claude/rules/alicerce.md)")
    return notes


def ensure_config(root: Path) -> list[str]:
    if (root / CONFIG).is_file():
        return []
    found = detect_layout(root)
    if found and found.get("modo") == "adaptado":
        dump_json(root / CONFIG, deep_merge({"_doc": "Configuração do kit neste projeto. Ver docs do Alicerce."}, found))
        return [f"SDD próprio detectado: modo adaptado ({found['features']}); revise .alicerce/config.json"]
    dump_json(root / CONFIG, {"_doc": "Configuração do kit neste projeto. Ver docs do Alicerce.", "modo": "kit",
                              "portao": {"modo": DEFAULT_CONFIG["portao"]["modo"]}})
    return []


def cmd_sync(args=None, root: Path | None = None, quiet: bool = False) -> int:
    root = root or find_root()
    manifest = load_json(root / MANIFEST, {})
    platforms = manifest.get("platforms", ["claude"])
    out = []
    notes = ensure_config(root)
    notes += ensure_detected(root, manifest)
    cfg = load_config(root)
    if (cfg.get("git") or {}).get("hooks") and (root / ".git").exists() and not (root / ".husky").is_dir():
        hp = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True,
                            text=True).stdout.strip()
        if not hp or hp == ".githooks":
            code, _ = quiet_call(lambda: cmd_githooks(argparse.Namespace(remover=False, root=root)))
            if code == 0 and not hp:
                notes.append("hooks do git ativos (.githooks: segredos e specs no commit, check no push)")
    files = manifest.get("files", {})
    dirty = False
    if any(k in files for k in USER_OWNED_FILES | MERGED_FILES):
        for k in USER_OWNED_FILES | MERGED_FILES:
            files.pop(k, None)
        dirty = True
    agents_path = root / "AGENTS.md"
    if files.get("AGENTS.md") not in (None, "marked") and agents_path.is_file():
        # hash gravado por kit ≤ 1.1 (normalização antiga, sem o bloco de fluxo)
        raw = agents_path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        if FLUXO_START in raw and FLUXO_END in raw:
            pre, _, rest = raw.partition(FLUXO_START)
            raw = pre + FLUXO_START + "\n" + FLUXO_END + rest.partition(FLUXO_END)[2]
        old_norm = sha256(replace_block(raw, SKILLS_START, SKILLS_END, "").encode("utf-8"))
        if files["AGENTS.md"] == old_norm:
            files["AGENTS.md"] = nhash("AGENTS.md", agents_path)
            dirty = True
    if dirty:
        dump_json(root / MANIFEST, manifest)
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        txt = replace_block(read(agents_md), SKILLS_START, SKILLS_END, render_skill_index(root))
        write(agents_md, replace_block(txt, FLUXO_START, FLUXO_END, fluxo_text(cfg)))
        out.append("AGENTS.md")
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
        main_rules, art_rules = render_claude_rules(root, cfg, manifest)
        write(cdir / "rules/alicerce.md", main_rules)
        write(cdir / "rules/alicerce-artefatos.md", art_rules)
        notes += migrate_claude_md(root, manifest)
        out.append(".claude/ (rules, skills, agents, settings.json)")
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
    for n in notes:
        print(f"  • {n}")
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
    text = replace_block(data.decode("utf-8"), SKILLS_START, SKILLS_END, "")
    return replace_block(text, FLUXO_START, FLUXO_END, "").encode("utf-8")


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
        if rs in USER_OWNED_FILES:
            if not dst.exists():
                write(dst, data.decode("utf-8"))
                summary["criados"].append(rs)
            continue
        if rs == "AGENTS.md" and dst.exists() and (MARKER_START in read(dst) or mode == "init"):
            merged = merge_marked(read(dst), data.decode("utf-8"))
            if SKILLS_START not in merged:
                merged = merged.replace(MARKER_END, f"{SKILLS_START}\n{SKILLS_END}\n{MARKER_END}")
            if FLUXO_START not in merged:
                merged = merged.replace(MARKER_END, f"{FLUXO_START}\n{FLUXO_END}\n{MARKER_END}")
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
        if not is_user_owned(rs) and rs not in MERGED_FILES:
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
    print(f"Alicerce v{kit_version} instalado em {target} — projeto {scenario}")
    print_summary(summary)
    cmd_sync(root=target)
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
        print_summary(summary)
        if res.returncode != 0:
            print(f"! sync falhou; rode manualmente 'alicerce sync'\n{res.stderr.strip()}")
        else:
            print(res.stdout.rstrip())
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


def git_days_behind(root: Path, path: str, others: list[str]) -> int | None:
    """Dias entre o último commit de `path` e o último commit em `others` (None sem git)."""
    def last(target: str) -> int | None:
        try:
            out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%ct", "--", target],
                                 capture_output=True, text=True, timeout=10).stdout.strip()
            return int(out) if out else None
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
    mine = last(path)
    theirs = [t for t in (last(o) for o in others) if t]
    if mine is None or not theirs:
        return None
    return max(0, (max(theirs) - mine) // 86400)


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
    cfg = load_config(root)
    print(f"  · modo {cfg.get('modo')} · features em {cfg['features']} · portão {cfg['portao'].get('modo')}")
    state = root / "memory/state.md"
    if state.is_file():
        txt = read(state)
        agora = section_text(txt, "## Agora")
        lines_ag = [ln for ln in agora.splitlines() if ln.strip()]
        chars = sum(len(ln) for ln in lines_ag)
        limit = int(cfg.get("agora_max_caracteres") or 1500)
        if len(lines_ag) > 15 or chars > limit:
            warn(f"state.md › Agora com {len(lines_ag)} linhas e {chars} caracteres (limite 15 / {limit}): "
                 "deixe só o presente e mova o resto para memory/log.md")
        else:
            ok(f"state.md › Agora com {len(lines_ag)} linhas e {chars} caracteres")
        for field in ("Etapa", "Próximo passo", "Feature ativa"):
            if not re.search(rf"^- {field}:", agora, re.MULTILINE):
                warn(f"Agora sem a linha '- {field}:' (hooks e título da sessão dependem dela; use `alicerce agora`)")
        if len(txt.splitlines()) > 150:
            warn("state.md passou de 150 linhas: mova histórico para memory/log.md")
        stale = git_days_behind(root, "memory/state.md", [cfg["features"].split("{NNN}")[0].rstrip("/") or "specs"])
        if stale is not None and stale >= 1:
            warn(f"memory/state.md está {stale} dia(s) atrás das últimas mudanças em specs: o próximo início de "
                 "sessão vai receber um estado velho. Atualize com `alicerce agora`.")
    cmds = cfg.get("comandos") or {}
    if any(cmds.get(k) for k in ("rapido", "completo", "lint")):
        ok("comandos do projeto: " + ", ".join(f"{k} `{cmds[k]}`" for k in ("lint", "rapido", "completo") if cmds.get(k)))
    else:
        warn("sem comandos de teste/lint no .alicerce/config.json › comandos: o check só confere as specs")
    ags = cfg.get("agentes") or {}
    if any(ags.get(k) for k in ("revisao", "seguranca", "testes")):
        ok("agentes do projeto no fluxo: " + ", ".join(x for v in ags.values() if isinstance(v, list) for x in v))
    if (root / ".git").exists() and (cfg.get("git") or {}).get("hooks"):
        hp = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True,
                            text=True).stdout.strip()
        if hp == ".githooks" and (root / ".githooks/pre-commit").is_file():
            ok("hooks do git ativos (pre-commit, commit-msg, pre-push)")
        else:
            warn("hooks do git desligados neste clone: rode `alicerce githooks`")
    last = load_json(root / ".alicerce/cache/ultimo-check.json", {})
    if last:
        (ok if last.get("ok") else warn)(f"último check em {last.get('quando')}: {'ok' if last.get('ok') else 'falhou ' + ', '.join(last.get('falhas', []))}")
    if cfg.get("modo") == "kit":
        for folder in feature_dirs(root, cfg):
            arts = {p.name for p in folder.glob("*.md")}
            log_txt = read(root / "memory/log.md") if (root / "memory/log.md").is_file() else ""
            worked = re.search(rf"· {re.escape(folder.name)} · (implement|quick)", log_txt)
            items = arts & {cfg["arquivos"]["tasks"], cfg["arquivos"]["quick"], cfg["arquivos"]["mudancas"]}
            if worked and not items:
                warn(f"{folder.name}: há implementação no log, mas nenhum tasks/quick/mudancas — trabalho fora do fluxo")
            if items and not any(n.startswith("review") for n in arts) and worked:
                warn(f"{folder.name}: implementado sem nenhum review-*.md (rode sdd-review)")
    const = root / "memory/constitution.md"
    if const.is_file() and "_(uma ou duas frases" in read(const):
        warn("constituição sem Propósito: rode sdd-constitution (novo) ou sdd-onboard (existente)")
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        idx = render_skill_index(root)
        (ok if idx in read(agents_md) else warn)("índice de skills no AGENTS.md" +
                                                ("" if idx in read(agents_md) else " desatualizado: rode sync"))
    if "claude" in manifest.get("platforms", []):
        if not (root / ".claude/rules/alicerce.md").is_file():
            err("faltando .claude/rules/alicerce.md: o Claude Code não vê o kit (rode sync)")
        else:
            ok("Claude Code carrega o kit por .claude/rules/alicerce.md")
        cmd = root / "CLAUDE.md"
        if cmd.is_file() and any(ln.strip() in OLD_CLAUDE_IMPORTS for ln in read(cmd).splitlines()):
            warn("CLAUDE.md ainda importa AGENTS.md/regras do kit: conteúdo carregado em dobro (rode sync)")
        elif not cmd.is_file():
            warn("sem CLAUDE.md: o Claude Code vai ler o AGENTS.md inteiro além das regras (crie um CLAUDE.md curto)")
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

    s = sub.add_parser("mudanca", help="ajuste pequeno numa feature já especificada")
    s.add_argument("feature")
    s.add_argument("titulo", nargs="?")
    s.add_argument("--rf", help="RF afetado (ex.: RF-009, ou 'novo')")
    s.add_argument("--criterio", help="Dado … Quando … Então …")
    s.add_argument("--quem", help="quem pediu")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--fechar", metavar="M-NNN")
    g.add_argument("--descartar", metavar="M-NNN")
    s.set_defaults(fn=cmd_mudanca)

    s = sub.add_parser("check", help="verificação única antes de declarar pronto")
    s.add_argument("--completo", action="store_true", help="usa o comando de teste completo do projeto")
    s.add_argument("--feature")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("ci", help="check no CI + portão do PR")
    s.add_argument("--base", help="ref base do PR (padrão: origin/$GITHUB_BASE_REF)")
    s.set_defaults(fn=cmd_ci)

    s = sub.add_parser("mapa", help="gera/atualiza docs/CODEBASE_MAP.md")
    s.set_defaults(fn=cmd_mapa)

    s = sub.add_parser("githooks", help="instala os hooks do git deste projeto")
    s.add_argument("--remover", action="store_true")
    s.set_defaults(fn=cmd_githooks)

    s = sub.add_parser("githook", help=argparse.SUPPRESS)
    s.add_argument("nome")
    s.add_argument("resto", nargs="*")
    s.set_defaults(fn=cmd_githook)

    s = sub.add_parser("adaptar", help="ajusta o kit a um SDD próprio já existente no projeto")
    s.add_argument("--salvar", action="store_true")
    s.set_defaults(fn=cmd_adaptar)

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
