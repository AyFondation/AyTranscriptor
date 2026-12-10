<!-- version: 14 | path: requirements/functional/FUN-900-usability.md | project: AyFondation/AyTranscriptor -->
# FUN-900 — Usable by a child

### TR-FUN-900 — Usable by a child
- **Status**: approved
- **Priority**: must
- **Statement**: A non-technical user (target: a 10-year-old) SHALL be able to transcribe a
  recording, name the speakers and export the result without help.
- **Acceptance criteria**:
  1. `TR-FUN-900.1` Usability check: a child of about 10, with only the first-use tips, completes
     import → naming → one reassignment → one correction → Word export. Recorded as an
     analysis report before each release.
- **Verification**: analysis
- **Source**: CLAUDE.md v4 (target user, goal "ease of use")

### TR-FUN-910 — Plain, friendly language
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: All UI texts SHALL be short, without technical jargon, in French addressing the
  user with «tu», and in English with a friendly "you" (`TR-FUN-960`).
- **Acceptance criteria**:
  1. `TR-FUN-910.1` No technical term (job, API, diarisation, upload, token, CUDA…) in any UI text
     or error message, in either language; checked against a word list in tests.
- **Verification**: test
- **Source**: prototype; both languages: owner approval 2026-12-09 (`TR-FUN-960`)

### TR-FUN-920 — Nothing can break
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: Every destructive action SHALL be either undoable or confirmed.
- **Acceptance criteria**:
  1. `TR-FUN-920.1` Edits are undoable (`TR-FUN-540`); deleting a job (`TR-FUN-830`) and merging
     speakers (`TR-FUN-430`) ask for confirmation.
- **Verification**: inspection
- **Source**: prototype

### TR-FUN-930 — Keyboard and accessibility
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-900
- **Statement**: Every function SHALL be usable with the keyboard and announced correctly by
  screen readers.
- **Acceptance criteria**:
  1. `TR-FUN-930.1` Every control is reachable with Tab and has a visible focus and an accessible name.
  2. `TR-FUN-930.2` Shortcuts: 1–9 assign in the picker, Space play/pause, Escape closes dialogs
     and the picker, Ctrl/Cmd+Z undo.
  3. `TR-FUN-930.3` No critical issue reported by an automated accessibility check (axe-core,
     bundled locally) on the three screens.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4 (shortcuts)

### TR-FUN-940 — Large targets and calm motion
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-900
- **Statement**: Interactive elements SHALL be large enough for a child's hand and animations
  SHALL respect the reduced-motion preference.
- **Acceptance criteria**:
  1. `TR-FUN-940.1` Buttons and chips are at least 44 × 44 CSS pixels.
  2. `TR-FUN-940.2` With `prefers-reduced-motion: reduce`, no animation or smooth scrolling.
- **Verification**: test
- **Source**: prototype design notes

### TR-FUN-950 — What is inside the application
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-900
- **Statement**: The user SHALL be able to see the versions and licences of everything the
  application uses (`TR-TEC-690`).
- **Acceptance criteria**:
  1. `TR-FUN-950.1` An «À propos» screen, reached by a discreet button, shows the application
     version, the models (name, revision, licence) and the libraries and technical components
     (name, version, licence), with a search field.
  2. `TR-FUN-950.2` «Télécharger la liste» downloads the CycloneDX file.
  3. `TR-FUN-950.3` The screen works without network access (`TR-TEC-430`).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)
- **Notes**: Placed in FUN-900 because the identifier scheme allows no tenth functional area; the
  screen is meant for adults and stays out of the child's path (discreet entry). UI texts to
  confirm.

### TR-FUN-960 — Language of the interface
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: The user SHALL be able to use the interface in French or in English, at their
  choice; the choice is independent of the language of the recordings (`TR-FUN-180`).
- **Acceptance criteria**:
  1. `TR-FUN-960.1` On first use, the interface is in English when the browser's preferred
     language is English, in French otherwise.
  2. `TR-FUN-960.2` A «Français / English» switch, reachable from every screen (top bar), changes
     every text of the interface at once, without reloading and without losing the work in
     progress; the choice is kept in the browser.
  3. `TR-FUN-960.3` Every text of the interface exists in both languages (checked by a test that
     compares the two text tables), with the same plain, friendly tone (`TR-FUN-910`; «tu» in
     French, a friendly "you" in English).
  4. `TR-FUN-960.4` The default speaker names follow the interface language for new recordings
     («Voix 1» / "Voice 1"); exports keep the names as they are in the transcript, and their
     fixed words («(en même temps)» / "(at the same time)") follow the interface language.
- **Verification**: test
- **Source**: owner decision 2026-12-09 («l'interface en français ou en anglais au choix de
  l'utilisateur»)
- **Notes**: requirements quoting French UI texts stay the reference for French; the English
  texts are written once in the text table and reviewed by the owner. Speaker names given by
  the server («Voix n», `TR-TEC-150`): the UI sends its language with the upload and the server
  names the voices in that language (proposal approved with the requirement, owner 2026-12-09).
  Owner decisions 2026-12-09 (plan): model labels in both languages in `models.toml`
  (`TR-TEC-370`); the example recording has an English text in the English interface; the
  application keeps the name «Transcripteur» in both languages for now.

### TR-FUN-970 — Interface up to date after an update
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: After the application is updated or restarted, the interface SHALL work with its
  new version at the next page load, without the user having to force a reload or clear the
  browser's cache.
- **Acceptance criteria**:
  1. `TR-FUN-970.1` Every file of the interface (page, scripts, styles) is served with
     `Cache-Control: no-cache`: the browser checks with the server before reusing its copy.
  2. `TR-FUN-970.2` A page loaded in a browser that holds an older copy of a script gets the new
     version of every script at the next load (functional test: a script changed between two
     loads of the same browser page).
- **Verification**: test
- **Source**: owner report 2026-12-09 («le bouton réglage n'affiche rien quand je clique
  dessus») after an update of several scripts; the server sent no caching rule, so the browser
  may mix old and new scripts and the page stops responding.
- **Notes**: `no-cache` still lets the browser reuse an unchanged file (answer 304, no
  download); the cost is one local request per file and per load.

### TR-FUN-980 — Close a screen from its top corner
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: The «Réglages» and «À propos» screens SHALL have a close button in their top
  right corner, where a child expects it, that closes them.
- **Acceptance criteria**:
  1. `TR-FUN-980.1` A «×» button is shown in the top right corner of «Réglages» and of
     «À propos»; it is named «Fermer» («Close» in English) for screen readers and on hover, and
     is reachable and usable with the keyboard (`TR-FUN-930`) with a large target (`TR-FUN-940`).
  2. `TR-FUN-980.2` It closes everything: from «Réglages» and from «À propos», it leads to the
     import screen. The «Retour» button stays at the bottom and keeps its behaviour (from
     «À propos», back to «Réglages»).
  3. `TR-FUN-980.3` Escape on «Réglages» or «À propos» does what «×» does, unless a dialog is
     open (Escape then closes the dialog only, `TR-FUN-930.2`).
- **Verification**: test
- **Source**: owner report 2026-12-09 («il manque le bouton pour fermer les préférences, en haut
  à droite»).
- **Notes**: Owner decisions 2026-12-09: «×» of «À propos» closes everything (import screen);
  Escape closes these screens too.

### TR-FUN-990 — Navigation
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-900
- **Statement**: The user SHALL move between the screens of the application in one consistent,
  always visible way: they always know where they are, how to go home and how to leave a screen,
  and nothing they did is lost by leaving.
- **Acceptance criteria**:
  1. `TR-FUN-990.1` Every screen shows the same top bar: the logo and the name «Transcripteur»,
     a button that leads to the import screen («Accueil», "Home"); next to it the name of the
     current place («Réglages», «À propos», «Je travaille sur « <fichier> »», the file name in
     the editor, nothing on the import screen); the interface language switch; the «Réglages»
     button, visible on every screen.
  2. `TR-FUN-990.2` Every screen except the import screen shows one «×» button, always at the
     same place in the top right corner, named «Fermer» ("Close") for screen readers and on
     hover; it leads to the import screen (`TR-FUN-980`, `TR-FUN-840.1`).
  3. `TR-FUN-990.3` Escape does what «×» does on every screen except the import screen, unless a
     dialog, the speaker picker or a text field being typed in is active (Escape then acts on
     that only, `TR-FUN-930.2`).
  4. `TR-FUN-990.4` Leaving the progress screen («×», home link, Escape) does not stop the
     processing: the import screen offers the running recording, marked «En cours», and opening
     it shows its progress again; only «Arrêter» stops it (`TR-FUN-240`).
  5. `TR-FUN-990.5` Each screen has its own address in the browser: the browser's Back and
     Forward buttons move between the screens visited, and reloading the page shows the same
     screen (the same recording in the editor or on the progress screen, the example restarted
     from its beginning). An address naming a recording that no longer exists shows the import
     screen with «Cet enregistrement n'existe plus.».
  6. `TR-FUN-990.6` The import screen gathers every way in: drop or choose a file, «Essayer avec
     un exemple», «Reprendre» and the list «Tes enregistrements», each with its state and its
     «Supprimer» button (`TR-FUN-810`, `TR-FUN-830`).
  7. `TR-FUN-990.7` When the screen changes, the keyboard focus moves to the title of the new
     screen and its name is announced to screen readers; nothing the user did is lost by moving
     (edits are saved, `TR-FUN-550`).
- **Verification**: test
- **Source**: owner request 2026-12-09 («revois la navigation afin qu'elle soit facile et
  visible … fluide et ergonomique»); navigation plan validated 2026-12-09 (no «Nouveau»,
  addresses holding the recording id, Escape closes every screen).
- **Notes**: Addresses are local to the page (part after `#`, e.g. `#/settings`,
  `#/recording/<id>`): nothing is sent to the server and no server route changes. The recording
  id in the address stays on the computer (`TR-TEC-400`).
