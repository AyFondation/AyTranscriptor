---
paths:
  - "app/ui/**"
  - "tests/ui/**"
---
<!-- version: 3 | path: .claude/rules/ui.md | project: AyFondation/AyTranscriptor -->

# Web UI — project conventions

- Plain ES modules, no framework, no bundler, no build step; `tsc --checkJs` is a checker only.
- HTTP only through `app/ui/js/api.js`; routes and types from the generated
  `app/ui/js/contracts.js` (never edited by hand). One client function per route, named after
  its camelCase `operation_id`; requests in the route form `call(ROUTES.<id>, {path, query,
  body})`, literal URL only for `new EventSource`; URLs loaded by elements (`<audio src>`)
  returned literally by a client function (`TR-TEC-750`).
- `tsc` runs in `strict` mode: every parameter has a JSDoc type, every possibly `null` value
  is checked before use; one JSDoc block per function holding `@requirements` and the types.
- Pure logic (bubbles, merge, reassign, undo, formatting) in logic modules without DOM access,
  so it can be unit-tested in the browser.
- No external resources at runtime (no CDN, no web fonts from the internet): everything is
  served locally (`TR-TEC-430`).
- UI texts only in the tables `app/ui/js/texts-fr.js` (reference) and `texts-en.js` (same keys),
  read through `t()` / `plural()` of `i18n.js`; fixed texts of `index.html` carry `data-t…`;
  never a literal text in the code (`TR-FUN-960`). Short, friendly: «tu» in French, a friendly
  "you" in English; target user is a 10-year-old (`TR-FUN-900`). Keep every behaviour of the
  validated prototype unless a requirement says otherwise.
- Accessibility: every control reachable and usable with the keyboard, ARIA labels, visible
  focus, `prefers-reduced-motion` respected.
