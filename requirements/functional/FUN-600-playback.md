<!-- version: 5 | path: requirements/functional/FUN-600-playback.md | project: AyFondation/AyTranscriptor -->
# FUN-600 — Listen to the recording

### TR-FUN-600 — Listen to the recording
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL let the user listen to the original recording from any point,
  with the spoken word highlighted in the transcript.
- **Acceptance criteria**:
  1. `TR-FUN-600.1` The audio played is the uploaded recording (`TR-TEC-250`), in sync with the
     word timestamps (highlight within 0.2 s of the audio).
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4 (real `<audio>` replaces the simulated clock)

### TR-FUN-610 — Player
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-600
- **Statement**: A player, always visible at the bottom of the editor, SHALL offer play/pause,
  the position «m:ss / m:ss», and a timeline showing who speaks when.
- **Acceptance criteria**:
  1. `TR-FUN-610.1` The timeline shows one segment per bubble in the speaker's colour; overlap
     zones show their speakers' segments stacked.
  2. `TR-FUN-610.2` A play head shows the current position; the clock updates during playback.
  3. `TR-FUN-610.3` Playback stops at the end of the recording; play again restarts from 0.
- **Verification**: test
- **Source**: prototype

### TR-FUN-620 — Move in the recording
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-600
- **Statement**: The user SHALL move in the recording by clicking the timeline or with the arrow
  keys on it.
- **Acceptance criteria**:
  1. `TR-FUN-620.1` A click on the timeline plays from the corresponding time.
  2. `TR-FUN-620.2` Left/Right arrows on the focused timeline move 5 s back/forward.
  3. `TR-FUN-620.3` The timeline is an accessible slider (`role="slider"`, current and max values).
- **Verification**: test
- **Source**: prototype

### TR-FUN-630 — Playback speed
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-600
- **Statement**: A speed button SHALL cycle through 1×, 1,25×, 1,5× and 0,75×.
- **Acceptance criteria**:
  1. `TR-FUN-630.1` Each click selects the next speed in that order; the label uses a decimal comma.
  2. `TR-FUN-630.2` The selected speed applies to all playback (player, voices, passages).
- **Verification**: test
- **Source**: prototype

### TR-FUN-640 — Play from a word or a bubble
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-600
- **Statement**: Clicking a word (without selecting text) SHALL play from that word; the «play
  from here» button of a bubble or overlap zone SHALL play from its start.
- **Acceptance criteria**:
  1. `TR-FUN-640.1` A simple click on a word plays from the word's start time.
  2. `TR-FUN-640.2` A click that ends a text selection does not start playback.
  3. `TR-FUN-640.3` The bubble's ▶ plays from the bubble's start time.
- **Verification**: test
- **Source**: prototype
- **Notes**: open decision — keep "click on a word = play", or play only with ▶ buttons?

### TR-FUN-650 — Follow the spoken word
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-600
- **Statement**: During playback, the words being spoken SHALL be highlighted and kept visible.
- **Acceptance criteria**:
  1. `TR-FUN-650.1` A word is highlighted while the position is within its start and end
     (+0.05 s); other words are not.
  2. `TR-FUN-650.2` A highlighted word outside the visible area is scrolled into view, unless the
     user scrolled during the last 2.5 seconds.
  3. `TR-FUN-650.3` With `prefers-reduced-motion`, scrolling is instant instead of smooth.
- **Verification**: test
- **Source**: prototype

### TR-FUN-660 — Keyboard playback
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-600
- **Statement**: The space bar SHALL toggle play/pause in the editor.
- **Acceptance criteria**:
  1. `TR-FUN-660.1` Space toggles playback when focus is not in a text field, a button or the timeline.
  2. `TR-FUN-660.2` Space while a voice is being listened to (`TR-FUN-440`) stops that mode and
     toggles normal playback.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-670 — Stop a passage or go on
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-600
- **Statement**: The user SHALL stop the playback simply and visibly, and choose whether playing a
  passage goes on with the next passages or stops at its end.
- **Acceptance criteria**:
  1. `TR-FUN-670.1` While a bubble is being played, its ▶ button shows ⏸ and is named «Arrêter la
     lecture» ("Stop playing"); pressing it stops the playback. The bubble being played is
     highlighted.
  2. `TR-FUN-670.2` The play button of the player is large, shows ▶ or ⏸ with a visible word
     («Écouter» / «Pause»; "Listen" / "Pause") and stops the playback in one press.
  3. `TR-FUN-670.3` A switch in the player, «Enchaîner les passages» ("Keep playing the next
     passages"), with a visible on/off state: off, a playback started from a bubble, an overlap
     zone or a word stops at the end of that bubble or zone; on, it goes on until the end of the
     recording or a press on pause. Off by default.
  4. `TR-FUN-670.4` The switch is kept after the page is reloaded (in the browser).
- **Verification**: test
- **Source**: owner report 2026-12-09 («quand je clique sur play … ça enchaîne sur tous les audios
  et il n'est pas possible d'arrêter la lecture … je veux pouvoir arrêter la lecture simplement et
  enchaîner ou pas sur les audios suivants»).
- **Notes**: Owner decisions 2026-12-09: off by default; the switch applies to bubbles, overlap
  zones and words only; the player's own ▶ and a click on the timeline always play on. The voice
  samples of the chips (`TR-FUN-440`) already stop at the end of their passage and are not
  affected.
