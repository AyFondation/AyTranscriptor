<!-- version: 2 | path: tools/ay-integrity/README.md | project: AyFondation/ay-integrity -->
# ay-integrity

Keeps a project **coherent from the requirement to the test**:

- **Traceability** — every requirement has a unique id; code and tests reference it; the tool
  proves each requirement is implemented *and* verified, and that no code exists without a
  requirement.
- **Contract coherence** — UI calls, HTTP routes, server functions and data models agree, end to
  end (OpenAPI as the pivot contract, generated client contracts, type checking of the UI).
- **Workflow graph** — one graph of the whole system (UI handlers → API client → routes →
  services → pipeline → models), viewable per requirement: the end-to-end workflow of a feature.
- **Relevant tests** — coverage counts only when the test that executes the code is a test *of
  that requirement*; incidental coverage is reported, not rewarded.

It is generic: a project adopts it with one configuration section and a few conventions.
Status: **specification** — the documents below describe the target behaviour; the
implementation follows them (the tool applies its own method to itself).

## Documents

| Document | Read it to… |
|---|---|
| [docs/approach.md](docs/approach.md) | understand the principles and how the pieces fit |
| [docs/requirements-format.md](docs/requirements-format.md) | write requirements and reference them in code and tests |
| [docs/contracts-and-graph.md](docs/contracts-and-graph.md) | understand call coherence checks and the workflow graph |
| [docs/testing-strategy.md](docs/testing-strategy.md) | design tests that prove requirements |
| [docs/rules.md](docs/rules.md) | look up a rule code (`R…`, `T…`) and how to fix it |
| [docs/configuration.md](docs/configuration.md) | configure `[tool.ayintegrity]` |
| [docs/adopting.md](docs/adopting.md) | add ay-integrity to a project |

## Quick start

```bash
pip install -e tools/ay-integrity          # or from its git repository once extracted
ayintegrity init                           # config section, Claude skills/rules, Makefile targets
ayintegrity contracts                      # regenerate openapi.json + JS contracts
ayintegrity check                          # static checks: contracts, layers, types, traceability refs
pytest                                     # tests (plugin records per-test coverage + req markers)
ayintegrity trace                          # requirement coverage + TRACEABILITY.md
ayintegrity trace --req TR-FUN-400         # a requirement subtree with its code and tests
ayintegrity trace --diff main              # requirements touched since a git ref, tests to run
ayintegrity mutation                       # surviving mutants per requirement (non-blocking)
ayintegrity report                         # per-requirement relevance report, gates
ayintegrity graph [--req TR-FUN-400]       # workflow graphs (Mermaid, SVG, JSON)
ayintegrity docs <topic>                   # print a document below (shipped inside the package)
```

## Claude Code integration

`ayintegrity init` installs, in the project's `.claude/` folder:

| File | Loaded | Purpose |
|---|---|---|
| `skills/requirements/` | on demand | write or change requirements |
| `skills/traceable-dev/` | on demand | implement a requirement end to end (code → contracts → tests → gates) |
| `rules/requirements.md` | when editing `requirements/**` | format rules |
| `rules/traceability.md` | when editing code or tests | reference conventions |

Sources live in [`claude/`](claude/); edit them there, never the installed copies.
