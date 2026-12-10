<!-- version: 2 | path: tools/ay-integrity/claude/claude-md-section.md | project: AyFondation/ay-integrity
     Block inserted into the project's CLAUDE.md by `ayintegrity init`. -->

## Requirements and integrity (ay-integrity)
- What to build is defined only in `{requirements_dir}/` (ids `{prefix}-FUN-…`, `{prefix}-TEC-…`); no code
  without an `approved` requirement. Writing/changing requirements: skill `requirements`.
- Implementing behaviour: skill `traceable-dev` (contracts → code with references → tests per
  acceptance criterion → `ayintegrity check`, `pytest`, `ayintegrity trace`, `ayintegrity report`).
- Reference conventions load automatically from `.claude/rules/` when editing code, tests or
  requirements. Rule codes: `ayintegrity docs rules`.
