<!-- version: 3 | path: requirements/functional/FUN-400-speakers.md | project: AyFondation/AyTranscriptor -->
# FUN-400 — Identify speakers

### TR-FUN-400 — Identify speakers
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL let the user name each voice, merge voices that belong to the
  same person, add people, and reassign whole bubbles or parts of bubbles to the right person.
- **Acceptance criteria**:
  1. `TR-FUN-400.1` Every speaker operation is reflected immediately in bubbles, people bar and
     timeline, saved (`TR-FUN-550`) and undoable (`TR-FUN-540`).
- **Verification**: test
- **Source**: prototype (screen 3)

### TR-FUN-410 — People bar
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: A people bar, always visible at the top of the editor, SHALL show one chip per
  speaker with avatar, editable name, number of passages and a listen button.
- **Acceptance criteria**:
  1. `TR-FUN-410.1` The passage count is the number of bubbles (including bubbles inside overlap
     zones) of that speaker: «1 passage», «n passages».
  2. `TR-FUN-410.2` A speaker whose name matches `^Voix \d+$` is flagged «À nommer».
  3. `TR-FUN-410.3` The bar stays visible while scrolling the transcript.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-420 — Rename a speaker
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: The user SHALL rename a speaker by typing in its chip.
- **Acceptance criteria**:
  1. `TR-FUN-420.1` Enter or leaving the field commits; Escape restores the previous name.
  2. `TR-FUN-420.2` Leading/trailing spaces are removed and inner spaces collapsed; an empty name
     restores the previous name.
  3. `TR-FUN-420.3` The new name appears on all of the speaker's bubbles and in the picker.
- **Verification**: test
- **Source**: prototype

### TR-FUN-430 — Merge by giving the same name
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: Renaming a speaker to the name of another speaker (case-insensitive) SHALL ask
  whether they are the same person and, if confirmed, merge them.
- **Acceptance criteria**:
  1. `TR-FUN-430.1` A dialog «« <nom> » existe déjà» asks «Est-ce que A et B sont la même
     personne ?» with «Non» and «Oui, c'est la même personne».
  2. `TR-FUN-430.2` «Oui»: all words of the renamed speaker go to the existing speaker; the
     renamed speaker disappears; no word is lost; «Réunis sous « <nom> »» is shown with «Annuler».
  3. `TR-FUN-430.3` «Non», Escape or clicking outside: nothing changes and the previous name is restored.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-440 — Listen to a voice
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: The listen button of a chip SHALL play that speaker's longest passage and stop
  at its end.
- **Acceptance criteria**:
  1. `TR-FUN-440.1` The longest passage (longest bubble, overlap zones included) is played from
     its start to its end.
  2. `TR-FUN-440.2` While playing, the chip is highlighted and its button shows «pause»; pressing
     it again stops playback.
  3. `TR-FUN-440.3` A speaker without passages has no listen button.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-450 — Add a person
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: «+ Ajouter une personne» SHALL create a new speaker named `Voix n` and put the
  cursor in its name.
- **Acceptance criteria**:
  1. `TR-FUN-450.1` `n` is the smallest positive integer such that `Voix n` is not used.
  2. `TR-FUN-450.2` The new speaker gets a palette colour not used yet, if any remains.
  3. `TR-FUN-450.3` The name field of the new chip has focus with its text selected.
- **Verification**: test
- **Source**: prototype

### TR-FUN-460 — Remove an empty person
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: A speaker without any passage SHALL show «×» to remove it; a speaker with
  passages SHALL NOT be removable.
- **Acceptance criteria**:
  1. `TR-FUN-460.1` «×» is shown only on chips with 0 passages; removing shows «Personne retirée»
     with «Annuler».
  2. `TR-FUN-460.2` No word can reference a removed speaker.
- **Verification**: test
- **Source**: prototype

### TR-FUN-470 — Reassign a whole bubble
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: Clicking the name of a bubble SHALL open the picker «Qui parle ici ?» and the
  chosen person SHALL get all the words of that bubble.
- **Acceptance criteria**:
  1. `TR-FUN-470.1` The picker lists all speakers, marks the current one «(maintenant)», shows the
     shortcut keys 1–9 for the first nine, and offers «Quelqu'un d'autre».
  2. `TR-FUN-470.2` Choosing a speaker (click or key 1–9) reassigns exactly the bubble's words.
  3. `TR-FUN-470.3` «Quelqu'un d'autre» creates a new person (`TR-FUN-450`), assigns the words to
     it and focuses its name.
  4. `TR-FUN-470.4` Escape, clicking outside or scrolling closes the picker without change.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-480 — Reassign part of a bubble
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-400
- **Statement**: When the user selects words (mouse, touch, or Shift + arrows), the picker SHALL
  open and the chosen person SHALL get only the selected words.
- **Acceptance criteria**:
  1. `TR-FUN-480.1` Only the selected words change speaker; all other words keep theirs.
  2. `TR-FUN-480.2` The bubble splits into two or three bubbles in chronological order.
  3. `TR-FUN-480.3` The picker title reads «Qui a dit ce mot ?» for one word, «Qui a dit ces n
     mots ?» otherwise, and offers «Corriger ces mots» (`TR-FUN-510`).
  4. `TR-FUN-480.4` A selection spanning several bubbles reassigns every selected word.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-490 — Confirm what changed
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-400
- **Statement**: After a reassignment, the system SHALL briefly confirm what happened with a way
  to undo it.
- **Acceptance criteria**:
  1. `TR-FUN-490.1` A message «1 mot pour <nom>» or «n mots pour <nom>» appears with «Annuler»
     for 5 seconds.
  2. `TR-FUN-490.2` «Annuler» in the message undoes the reassignment.
- **Verification**: test
- **Source**: prototype

### TR-FUN-495 — Voice profiles
- **Status**: approved
- **Priority**: could
- **Parent**: TR-FUN-400
- **Statement**: The system MAY remember the voice of each named person (speaker embedding, stored
  locally) and suggest the name on later recordings; a suggestion SHALL always be confirmed by
  the user.
- **Acceptance criteria**:
  1. `TR-FUN-495.1` A speaker whose voice matches a stored profile is shown with the suggested
     name and a confirmation control; nothing is renamed without the user's confirmation.
  2. `TR-FUN-495.2` The user can delete any stored profile; profiles never leave the machine.
- **Verification**: test
- **Source**: CLAUDE.md v4 (open decision 2)
- **Notes**: open decision — implement or not. Voice embeddings are biometric personal data:
  consent and deletion must be designed in.
