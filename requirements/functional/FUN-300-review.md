<!-- version: 3 | path: requirements/functional/FUN-300-review.md | project: AyFondation/AyTranscriptor -->
# FUN-300 — Review the transcript

### TR-FUN-300 — Review the transcript
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL display the transcript as a chat-like conversation where each
  voice has its own colour, and SHALL make uncertain parts visible.
- **Acceptance criteria**:
  1. `TR-FUN-300.1` Every word of the transcript appears exactly once in the editor, in
     chronological order.
- **Verification**: test
- **Source**: prototype (screen 3)

### TR-FUN-310 — Bubbles
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-300
- **Statement**: Consecutive words of the same speaker SHALL be grouped into one bubble showing
  the speaker's avatar and name, the start time and a «play from here» button.
- **Acceptance criteria**:
  1. `TR-FUN-310.1` A new bubble starts when the speaker changes, when an overlap zone starts or
     ends, or when the gap between two words is ≥ 2.5 s.
  2. `TR-FUN-310.2` The bubble header shows the avatar (number of a `Voix n` speaker, otherwise
     the first letter of the name, upper-case), the name with «▾», and the start time `m:ss`.
  3. `TR-FUN-310.3` Bubbles are computed in the UI from the word list (`TR-TEC-210`); the server
     does not store bubbles.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (data model)

### TR-FUN-320 — Speaker colours
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-300
- **Statement**: Each speaker SHALL have a distinct colour, used consistently on its bubbles, its
  chip in the people bar and its segments on the timeline.
- **Acceptance criteria**:
  1. `TR-FUN-320.1` Colours come from a fixed palette of 8 colours; the first 8 speakers get 8
     different colours.
  2. `TR-FUN-320.2` A speaker's colour is stored in the transcript and does not change when other
     speakers are added, removed or merged.
- **Verification**: test
- **Source**: prototype

### TR-FUN-330 — Overlap zones
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-300
- **Statement**: Words spoken while several people talk at once SHALL be shown in a highlighted
  zone, one bubble per speaker side by side, with a warning and a replay button.
- **Acceptance criteria**:
  1. `TR-FUN-330.1` Words sharing the same `ov` id form one zone; inside it, words are grouped by
     speaker in order of first appearance.
  2. `TR-FUN-330.2` The zone shows «Ici, plusieurs personnes parlent en même temps. Écoute pour
     vérifier.» and a button replaying the zone from its start.
  3. `TR-FUN-330.3` The zone has a dashed orange border.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (overlap N1)

### TR-FUN-340 — Uncertain and corrected words
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-300
- **Statement**: Words recognised with low confidence SHALL be marked so the user can check them;
  words corrected by the user SHALL be marked differently.
- **Acceptance criteria**:
  1. `TR-FUN-340.1` A word with `p` < threshold (`TR-TEC-510`) and not corrected has a dotted
     orange underline and the tooltip «Mot pas sûr : double-clic pour corriger».
  2. `TR-FUN-340.2` A corrected word (`fx = 1`) is shown in green with the tooltip «Corrigé par toi».
  3. `TR-FUN-340.3` The threshold used by the UI is the server setting, not a hard-coded value.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (fidelity)

### TR-FUN-350 — First-use tips
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-300
- **Statement**: On first opening of the editor, the system SHALL show four short tips (listen
  and name voices, reassign, merge by same name, click/double-click words) until the user
  clicks «J'ai compris».
- **Acceptance criteria**:
  1. `TR-FUN-350.1` The tips are shown until «J'ai compris» is clicked.
  2. `TR-FUN-350.2` Once dismissed, they are not shown again in this browser.
- **Verification**: test
- **Source**: prototype

### TR-FUN-360 — Editor header
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-300
- **Statement**: The editor header SHALL show the file name, the save state, and the buttons
  «Annuler», «Nouveau» and «Télécharger».
- **Acceptance criteria**:
  1. `TR-FUN-360.1` The file name of the open job is displayed.
  2. `TR-FUN-360.2` The save state reflects `TR-FUN-550` («Enregistré automatiquement» when saved).
  3. `TR-FUN-360.3` «Annuler» is disabled when there is nothing to undo.
- **Verification**: test
- **Source**: prototype
