---
name: requirements
description: Write, change, split, deprecate or review project requirements (files under requirements/, ids like XX-FUN-480 with acceptance criteria XX-FUN-480.1). Use when the user asks for a new feature or a behaviour change, when drafting requirements from a discussion, or when editing anything in requirements/.
argument-hint: "[topic or requirement id]"
---
<!-- version: 1 | path: tools/ay-integrity/claude/skills/requirements/SKILL.md | project: AyFondation/ay-integrity
     Installed by `ayintegrity init` into .claude/skills/requirements/ — edit the source, not the copy. -->

# Requirements

Full specification: `ayintegrity docs requirements-format` (or `docs/requirements-format.md` of
ay-integrity). Block template: [template.md](template.md).

## Steps

1. **Context** — read `requirements/README.md` (prefix, areas, glossary) and the area file(s)
   concerned. Search existing ids for the topic: never duplicate a requirement.
2. **Place** — choose the area (`FUN` = what the user can do, `TEC` = how it is built). New
   requirement id = next free multiple of 10 in the area; a new area = next free hundred with
   its top requirement `…00` and a new file `<TYPE>-<area>-<topic>.md`. Never reuse an id.
3. **Write** each block from the template:
   - one behaviour per requirement; statement with SHALL / SHOULD / MAY;
   - acceptance criteria observable (input → expected result), each with its `.n` id;
   - UI texts quoted verbatim in the UI language; cross-references as `` `ID` ``;
   - `Source` says where it comes from (conversation date, prototype, decision);
   - `Status: draft`. Only the owner approves.
4. **Open points** go in `Notes`, phrased as a question for the owner — do not decide silently.
5. **Changing an approved requirement** — keep the id for clarifications; for a different
   behaviour, set the old one `deprecated` and create a new id. List the impacted code and
   tests: `ayintegrity trace --req <ID>`.
6. **Validate** — `ayintegrity trace --format-only` must report no `T003`.
7. **Report** to the owner: ids created / changed / deprecated with a one-line summary each,
   and the open questions.

## Quality checklist

- [ ] Testable: someone else could write the test from the criteria alone.
- [ ] No implementation detail in `FUN` requirements unless the user can observe it.
- [ ] No duplicate with another requirement; parent set; priority set.
- [ ] Every `must` has at least one acceptance criterion.
- [ ] `requirements/TRACEABILITY.md` not edited by hand (generated).
