<!-- version: 1 | path: tools/ay-integrity/claude/skills/requirements/template.md | project: AyFondation/ay-integrity -->
# Templates

## Area file

```markdown
<!-- version: 1 | path: requirements/<functional|technical>/<TYPE>-<area>-<topic>.md | project: <project> -->
# <TYPE>-<area> — <Area title>

### <PREFIX>-<TYPE>-<area> — <Area title>
- **Status**: draft
- **Priority**: must
- **Statement**: The system SHALL … (what the whole area delivers)
- **Acceptance criteria**:
  1. `<PREFIX>-<TYPE>-<area>.1` <end-to-end observable outcome>
- **Verification**: test
- **Source**: <origin>
```

## Requirement block

```markdown
### <PREFIX>-<TYPE>-<NNN> — <Short title>
- **Status**: draft
- **Priority**: must | should | could
- **Parent**: <PREFIX>-<TYPE>-<area>
- **Statement**: When <trigger>, the system SHALL <behaviour>.
- **Rationale**: <why, optional>
- **Acceptance criteria**:
  1. `<PREFIX>-<TYPE>-<NNN>.1` <observable outcome>
  2. `<PREFIX>-<TYPE>-<NNN>.2` <observable outcome>
- **Verification**: test | inspection | analysis
- **Source**: <conversation YYYY-MM-DD | prototype | decision>
- **Notes**: <open question for the owner, optional>
```
