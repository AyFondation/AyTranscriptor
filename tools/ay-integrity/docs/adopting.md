<!-- version: 4 | path: tools/ay-integrity/docs/adopting.md | project: AyFondation/ay-integrity -->
# Adopting ay-integrity in a project

## 1. Install

```bash
pip install -e path/to/ay-integrity          # or: pip install "ay-integrity @ git+<repo-url>@<tag>"
```

Optional system/dev tools: Node + `typescript` (UI type check, `R010`), Graphviz (SVG graphs),
Playwright browsers (functional tests, JS coverage).

## 2. Initialise

```bash
ayintegrity init --prefix XX [--code-path app] [--force]
```

Every file is listed: `created`, `updated`, `unchanged`, or `skipped` with the reason. Existing
files are kept unless `--force`, which saves the replaced file as `<file>.bak` first.

| Created | Content |
|---|---|
| `[tool.ayintegrity]` in `pyproject.toml` | commented template ([configuration.md](configuration.md)), appended; an existing section is never rewritten. Code paths: `--code-path` (repeatable), else `src`, `app` or `.` |
| `requirements/README.md` | project specifics (prefix, areas, glossary) linking to the generic format |
| `.claude/skills/requirements/`, `.claude/skills/traceable-dev/` | Claude Code skills |
| `.claude/rules/requirements.md`, `.claude/rules/traceability.md` | path-scoped Claude rules, paths filled from the configuration |
| `CLAUDE.md` block | between `<!-- ayintegrity:begin -->` and `<!-- ayintegrity:end -->`, replaced on every run |
| `Makefile` block | targets `contracts`, `check`, `trace`, `report`, `graph` between `# ayintegrity:begin` / `# ayintegrity:end`; a target already defined elsewhere in the Makefile is skipped |
| `.gitignore` entry | `.ayintegrity/` — test run written by the pytest plugin, report of `report` |
| `.claude/ayintegrity-assets.json` | manifest of the installed Claude files: tool version, source version, hash (commit it) |

After upgrading the tool, `ayintegrity init --update-claude` refreshes only the skills, rules and
CLAUDE.md block. A copy edited since it was installed (hash differs from the manifest) is saved
as `<file>.bak` with a warning before being replaced: move your edits to the tool's sources.

## 3. Write requirements first

Use the `requirements` skill (or [requirements-format.md](requirements-format.md)). Start with
top-level functional requirements, then technical ones; keep everything `draft` until the
owner approves.

## 4. Existing code

1. `ayintegrity trace` lists orphan code (`T020`) and requirements without code (`T010`) or
   tests (`T011`), and writes `TRACEABILITY.md`; its exit code can be ignored at this stage.
2. Add references file by file; write missing requirements for code that has none, or delete
   code nobody asked for.
3. Turn rules to `error` progressively (`[tool.ayintegrity.rules]`), ending with the defaults.

## 5. CI

Run, in order: `ayintegrity contracts --check`, `ayintegrity check`, `pytest`,
`ayintegrity trace --check` (fails if the committed matrix is stale), `ayintegrity report`. Mutation testing in a separate, non-blocking job.
