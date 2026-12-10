<!-- version: 4 | path: requirements/functional/FUN-500-correction.md | project: AyFondation/AyTranscriptor -->
# FUN-500 — Correct the text

### TR-FUN-500 — Correct the text
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL let the user correct or delete words, undo any change, and
  SHALL never lose the user's work.
- **Acceptance criteria**:
  1. `TR-FUN-500.1` After any sequence of edits and a page reload, the editor shows exactly the
     last edited state.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-510 — Open the correction
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-500
- **Statement**: Double-clicking a word, or «Corriger ces mots» on a selection, SHALL open the
  dialog «Corriger le texte» with the words pre-filled and a button to listen to the passage.
- **Acceptance criteria**:
  1. `TR-FUN-510.1` The field contains the current words, selected, with focus; playback is paused.
  2. `TR-FUN-510.2` «Écouter ce passage» plays from 0.3 s before the first word to 0.3 s after the last.
  3. `TR-FUN-510.3` Enter or «Valider» applies; «Annuler», Escape or clicking outside discards.
- **Verification**: test
- **Source**: prototype

### TR-FUN-520 — One passage at a time
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-500
- **Statement**: A correction SHALL apply to contiguous words only.
- **Acceptance criteria**:
  1. `TR-FUN-520.1` A non-contiguous selection shows «Corrige un seul passage à la fois» and opens
     no dialog.
- **Verification**: test
- **Source**: prototype

### TR-FUN-530 — Apply a correction
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-500
- **Statement**: Validating SHALL replace the original words by the typed words, marked as
  corrected; an empty text SHALL delete the words.
- **Acceptance criteria**:
  1. `TR-FUN-530.1` The new words split the original time span evenly, in order, inside it.
  2. `TR-FUN-530.2` New words have `p = 1`, `fx = 1`, the speaker and `ov` of the first original
     word, and new unique ids.
  3. `TR-FUN-530.3` An empty text deletes the words («Mots supprimés»); an unchanged text changes
     nothing and adds no undo step.
  4. `TR-FUN-530.4` «Texte corrigé» is shown with «Annuler».
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4 (`fx`)
- **Notes**: forced re-alignment of corrected words on the audio could replace the even split
  later (`could`).

### TR-FUN-540 — Undo
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-500
- **Statement**: Every edit (rename, merge, add, remove, reassign, correct, delete) SHALL be
  undoable with Ctrl+Z / Cmd+Z, the «Annuler» button or the «Annuler» link of the confirmation.
- **Acceptance criteria**:
  1. `TR-FUN-540.1` Undo restores speakers and words exactly as before the edit.
  2. `TR-FUN-540.2` At least the last 200 edits can be undone, in reverse order.
  3. `TR-FUN-540.3` Ctrl+Z inside a text field undoes typing in the field, not an edit.
  4. `TR-FUN-540.4` «C'est annulé» is shown after an undo.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-550 — Automatic save
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-500
- **Statement**: Every change SHALL be saved to the server automatically (`TR-TEC-240`); the
  user SHALL see whether the work is saved.
- **Acceptance criteria**:
  1. `TR-FUN-550.1` A change is saved on the server within 2 seconds.
  2. `TR-FUN-550.2` The header shows «Enregistré automatiquement» when saved, and a visible
     warning while a save is pending or has failed.
  3. `TR-FUN-550.3` A failed save is retried; edits made meanwhile are kept in the browser and
     saved once the server answers again.
  4. `TR-FUN-550.4` A save never overwrites a newer version (revision check, HTTP 409 on conflict).
- **Verification**: test
- **Source**: CLAUDE.md v4 (PUT replaces localStorage)

### TR-FUN-560 — Keep the original
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-500
- **Statement**: The transcript produced by the pipeline SHALL be kept unchanged next to the
  edited one, so every user change can be traced back to the machine output.
- **Acceptance criteria**:
  1. `TR-FUN-560.1` The original transcript is written once and never modified (`TR-TEC-290`).
  2. `TR-FUN-560.2` The JSON export can include the original transcript (`TR-FUN-760`).
- **Verification**: test
- **Source**: owner goal "fidelity / rigour"
- **Notes**: owner decision 2026-12-10 — in the export dialog, «Données» shows a box «Ajouter la
  version d’origine (avant tes changements)»; ticked, the file holds `{transcript, original}`;
  not ticked, the export is unchanged (round trip of `TR-FUN-760.2`).
