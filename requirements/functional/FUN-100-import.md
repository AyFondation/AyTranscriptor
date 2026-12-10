<!-- version: 10 | path: requirements/functional/FUN-100-import.md | project: AyFondation/AyTranscriptor -->
# FUN-100 — Import a recording

### TR-FUN-100 — Import a recording
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL let the user provide one audio or video recording, state how
  many people speak in it, and start its processing, from a single screen.
- **Acceptance criteria**:
  1. `TR-FUN-100.1` From the import screen, a user can go from no file to a running job with
     at most three actions (choose file, optionally choose speaker count, «C'est parti»).
- **Verification**: test
- **Source**: prototype (screen 1)

### TR-FUN-110 — Choose a file
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: The user SHALL be able to choose the recording by dropping it anywhere on the
  import screen, or by clicking (or pressing Enter / Space on) the drop zone to open the file
  picker.
- **Acceptance criteria**:
  1. `TR-FUN-110.1` A file dropped anywhere on the page while the import screen is shown is
     taken into account; drops on other screens are ignored.
  2. `TR-FUN-110.2` Clicking the drop zone, or pressing Enter or Space when it has focus, opens
     the file picker (audio and video types offered).
  3. `TR-FUN-110.3` The drop zone shows a visual "drag over" state while a file is dragged over it.
- **Verification**: test
- **Source**: prototype

### TR-FUN-120 — Reject files that are not recordings
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: The system SHALL accept a file only if it is an audio or video recording, and
  SHALL explain a rejection in plain words naming the file.
- **Acceptance criteria**:
  1. `TR-FUN-120.1` The UI accepts a file whose MIME type starts with `audio/` or `video/`, or
     whose extension is one of mp3, wav, m4a, ogg, oga, opus, flac, aac, wma, mp4, mov, webm,
     mkv (case-insensitive).
  2. `TR-FUN-120.2` Any other file shows «« <nom> » n'est pas un enregistrement. Essaie un
     fichier mp3, wav ou m4a.» and leaves «C'est parti» disabled.
  3. `TR-FUN-120.3` The server rejects an upload that ffmpeg cannot decode as audio, with an
     error the UI shows in plain words; no job is left behind.
  4. `TR-FUN-120.4` Choosing a valid file after a rejection hides the error message.
- **Verification**: test
- **Source**: prototype; owner goal "fidelity" (server-side check)

### TR-FUN-130 — Show the chosen file
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: Once a valid file is chosen, the system SHALL show its name and size, enable
  «C'est parti», and offer «Changer» to pick another file.
- **Acceptance criteria**:
  1. `TR-FUN-130.1` The name is shown with the size in megabytes, one decimal, French decimal
     comma (e.g. «reunion.m4a (12,4 Mo)»).
  2. `TR-FUN-130.2` «C'est parti» is disabled until a valid file is chosen, then enabled and focused.
  3. `TR-FUN-130.3` «Changer» opens the file picker; the new file replaces the previous one.
- **Verification**: test
- **Source**: prototype

### TR-FUN-140 — State how many people speak
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: The system SHALL ask «Combien de personnes parlent ?» with the choices «Je ne
  sais pas» (default), 2, 3, 4 and «5 ou plus», and SHALL pass this hint to diarization.
- **Rationale**: a known speaker count markedly improves diarization accuracy.
- **Acceptance criteria**:
  1. `TR-FUN-140.1` Exactly one choice is selected at any time (`aria-pressed`); default «Je ne sais pas».
  2. `TR-FUN-140.2` The choice is sent with the upload as `num_speakers` ∈ {`?`, `2`, `3`, `4`, `5+`}.
  3. `TR-FUN-140.3` Mapping to diarization: `?` → no constraint; `2`–`4` → exact number of
     speakers; `5+` → minimum of 5 speakers.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (pipeline)

### TR-FUN-150 — Start the processing
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: «C'est parti» SHALL upload the file with the speaker-count hint, create a job on
  the server and switch to the progress screen.
- **Acceptance criteria**:
  1. `TR-FUN-150.1` A job is created and its identifier returned (`TR-TEC-220`).
  2. `TR-FUN-150.2` The progress screen is shown as soon as the upload is accepted.
  3. `TR-FUN-150.3` While the upload is running, its progress is visible; a failed upload shows a
     plain-language message and keeps the chosen file so the user can retry.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (API)
- **Notes**: accepted deviation (owner decision 2026-12-09): during the upload the UI shows
  «J'envoie le fichier…» without a percentage — `fetch` cannot report upload progress and the
  API client checks (R003) refuse `XMLHttpRequest`; the upload is local and short.

### TR-FUN-160 — Try with an example
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-100
- **Statement**: «Essayer avec un exemple» SHALL open a bundled, fictional example so a new user
  can discover the editor without a recording of their own.
- **Acceptance criteria**:
  1. `TR-FUN-160.1` The example opens in the editor with the note «Exemple fictif. Petit défi : …»
     describing the two deliberate mistakes to fix (a speaker split in two, a wrongly attributed
     passage end).
  2. `TR-FUN-160.2` The example contains at least one overlap zone and several low-confidence words.
  3. `TR-FUN-160.3` Opening the example makes no network call and does not run the ML pipeline.
  4. `TR-FUN-160.4` Playback works on the example (bundled audio).
- **Verification**: test
- **Source**: prototype
- **Notes**: open point — origin of the example audio (must be fictional and license-free, e.g.
  generated offline by speech synthesis). Until decided, `TR-FUN-160.4` stays unimplemented;
  proposed in `TR-FUN-190`.

### TR-FUN-170 — Limit the upload size
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-100
- **Statement**: The system SHALL refuse files above a configurable maximum size, with a plain
  message, before uploading them.
- **Acceptance criteria**:
  1. `TR-FUN-170.1` The maximum is a setting (`TR-TEC-310`), default 2 GB, exposed to the UI.
  2. `TR-FUN-170.2` A larger file is refused in the UI with its size and the limit in the message.
  3. `TR-FUN-170.3` The server enforces the same limit independently (HTTP 413).
- **Verification**: test
- **Source**: proposal (robustness, `TR-TEC-460`)
- **Notes**: default 2 GB confirmed by the owner (2026-12-09).

### TR-FUN-180 — Language found automatically
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-100
- **Statement**: The application SHALL find by itself whether French or English is spoken in the
  recording and transcribe it in that language; the user has nothing to choose. One language per
  recording.
- **Acceptance criteria**:
  1. `TR-FUN-180.1` The import screen asks no question about the language.
  2. `TR-FUN-180.2` A French recording gives a French transcript and an English recording an English
     transcript, with realigned words (acceptance test on reference recordings, `TR-TEC-500`).
  3. `TR-FUN-180.3` The language found is recorded in the transcript (`TR-TEC-560`) and shown in
     the editor header («Français» or «Anglais»).
  4. `TR-FUN-180.4` In «Réglages», «Langue des enregistrements» offers «Trouver toute seule» (default),
     «Français» and «Anglais»; the choice applies to the next recordings and is kept after a restart.
- **Verification**: test
- **Source**: owner requests and decisions 2026-12-09 (French and English; detected
  automatically; one language per recording; a discreet way to force it in «Réglages»)
- **Notes**: a recording mixing both languages is transcribed in its main language. The language
  of the interface is a separate choice (`TR-FUN-960`).

### TR-FUN-190 — The voices of the example
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-160
- **Statement**: The sound of the example SHALL be made by speech synthesis on the developer's
  machine from the example's text, one distinct voice per person, so the example stays fictional,
  free to distribute, and in step with its words.
- **Rationale**: a real recording would not be fictional; synthesis gives the exact text of the
  example and its two deliberate mistakes.
- **Acceptance criteria**:
  1. `TR-FUN-190.1` `make example-audio` builds the sound file of the example from its text, with a
     speech synthesis engine running locally; the file is committed with the UI and served by the
     application like its other files (`TR-TEC-430`).
  2. `TR-FUN-190.2` Each person of the example has a voice of its own: 3 people, as «Voix 1» and
     «Voix 4» are the same person (the speaker split in two of `TR-FUN-160.1`); in the overlap
     zone the two voices are heard at the same time.
  3. `TR-FUN-190.3` The word times of the example come from the sound built: each word starts
     within 0.2 s of its time, and the example lasts as long as the sound.
  4. `TR-FUN-190.4` The synthesis engine and every voice used have a licence compatible with
     GPL-3.0-or-later (`TR-TEC-800`); they are named with their licence in «À propos».
  5. `TR-FUN-190.5` Each sound file (one per language of the example) weighs less than 1 MB.
  6. `TR-FUN-190.6` The sound says its words: transcribed by the most accurate recognition model of
     the catalogue for its language, the example's sound outside the overlap zone gives its text
     with a word error rate of at most 10 % (punctuation and case ignored).
- **Verification**: test
- **Source**: proposal 2026-12-10 (open point of `TR-FUN-160`); approved by the owner 2026-12-10;
  190.5 made per language (the example exists in French and English), owner 2026-12-10;
  190.2 reworded (3 real people, «Voix 1» = «Voix 4»), owner 2026-12-10; 190.6 added after an
  unintelligible French voice passed every other criterion, owner 2026-12-10
- **Notes**: owner answers 2026-12-10 — (1) engine: Piper (each voice's licence checked one by
  one). (2) if 4 distinct French voices with a compatible licence do not exist, two people may
  share a voice with a different pitch or speed. (3) the uncertain words of the example stay as
  written (their doubt is part of the exercise), even though the synthesis pronounces them
  clearly.

