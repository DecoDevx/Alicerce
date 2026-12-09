# Contribuindo

- Tudo que vai para os projetos fica em `kit/`. O CLI fica em `scripts/alicerce.py` (copiado para `.agents/bin/` no init).
- Antes de abrir PR: `python -m unittest discover -s tests` e `ruff check scripts tests kit/.agents/hooks`.
- Skill nova ou alterada: siga [docs/MANUTENCAO.md](docs/MANUTENCAO.md) (frontmatter, < 200 linhas, regra no `rules.json` se gerar artefato).
- Texto para pessoas (README, docs): passe pelo humanizer.
- Registre a mudança em `CHANGELOG.md` na seção "Não lançado".
