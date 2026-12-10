<!-- version: 9 | path: requirements/functional/FUN-200-processing.md | project: AyFondation/AyTranscriptor -->
# FUN-200 — Follow the processing

### TR-FUN-200 — Follow the processing
- **Status**: approved
- **Priority**: must
- **Statement**: While a recording is processed, the system SHALL show what it is doing, how far
  it has got, which hardware it uses, and SHALL let the user stop it.
- **Acceptance criteria**:
  1. `TR-FUN-200.1` From upload to editor, the user always sees either progress, an error or the
     result — never a frozen screen without information.
- **Verification**: test
- **Source**: prototype (screen 2)

### TR-FUN-210 — Progress steps
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: The progress screen SHALL show «Je travaille sur « <fichier> »», the five steps
  below with their state (done ✓, current, to do) and an overall progress bar.
- **Acceptance criteria**:
  1. `TR-FUN-210.1` Steps, in order: «Je prépare le fichier», «J'écoute et j'écris ce qui est dit»,
     «Je reconnais les différentes voix», «Je repère quand plusieurs personnes parlent en même
     temps», «Je mets tout en forme».
  2. `TR-FUN-210.2` Each step maps to pipeline stages (`TR-TEC-180`): decode → 1; ASR + alignment
     → 2; diarization → 3; overlap detection → 4; merge + persist → 5.
  3. `TR-FUN-210.3` The progress bar never goes backwards and reaches 100 % only when the
     transcript is saved.
  4. `TR-FUN-210.4` The text «Tu peux faire autre chose : la page affichera le texte dès que c'est
     prêt.» is shown.
- **Verification**: test
- **Source**: prototype

### TR-FUN-220 — Live updates
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: Progress SHALL be pushed by the server in real time (`TR-TEC-230`) and the editor
  SHALL open automatically when the transcript is ready.
- **Acceptance criteria**:
  1. `TR-FUN-220.1` A stage change on the server is visible in the UI within 1 second.
  2. `TR-FUN-220.2` When the job completes, the editor opens on its transcript without user action.
  3. `TR-FUN-220.3` If the connection drops, the UI reconnects and resumes from the current state.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (SSE)

### TR-FUN-230 — Hardware message
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: The progress screen SHALL tell the user which hardware is used, as reported by
  the server.
- **Acceptance criteria**:
  1. `TR-FUN-230.1` Device `cuda`: «Carte graphique NVIDIA trouvée : ce sera rapide.»
  2. `TR-FUN-230.2` Device `cpu`: «Pas de carte graphique NVIDIA : ça marche quand même, en un peu
     plus long (environ 1 à 3 fois la durée de l'enregistrement).»
  3. `TR-FUN-230.3` The message comes from the device actually selected by the server
     (`TR-TEC-170`), not from the browser.
- **Verification**: test
- **Source**: prototype; CLAUDE.md (device)

### TR-FUN-240 — Stop the processing
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: «Arrêter» SHALL cancel the job on the server and return to the import screen.
- **Acceptance criteria**:
  1. `TR-FUN-240.1` The job stops within 5 seconds of the request (`TR-TEC-180`) and its status
     becomes `cancelled`.
  2. `TR-FUN-240.2` Intermediate files of a cancelled job are deleted; no transcript is produced.
  3. `TR-FUN-240.3` The import screen is shown again, ready for a new file.
- **Verification**: test
- **Source**: prototype

### TR-FUN-250 — Processing errors
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: If processing fails, the system SHALL show a plain-language message and a way
  back to the import screen; technical details SHALL go to the local server log only.
- **Acceptance criteria**:
  1. `TR-FUN-250.1` A failure at any stage shows a message naming the step that failed, without
     stack trace or technical jargon.
  2. `TR-FUN-250.2` The job status becomes `failed` with a machine-readable error code.
  3. `TR-FUN-250.3` Known causes have dedicated messages: model not available, out of memory,
     undecodable file, processing interrupted by a stop of the server (owner decision 2026-12-09: models are never downloaded while the application runs).
- **Verification**: test
- **Source**: proposal (ease of use)

### TR-FUN-260 — Leave and come back
- **Status**: approved
- **Priority**: should
- **Parent**: TR-FUN-200
- **Statement**: Closing or reloading the page SHALL NOT stop the processing; reopening the
  application SHALL lead back to the running job.
- **Acceptance criteria**:
  1. `TR-FUN-260.1` A job keeps running when no browser is connected.
  2. `TR-FUN-260.2` On reload, a running job is offered on the import screen and reopens its
     progress screen (`TR-FUN-810`).
- **Verification**: test
- **Source**: prototype text; proposal

### TR-FUN-270 — Choose the transcription model
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: The user SHALL be able to choose, among the models embedded in the application,
  the one that transcribes the next recordings, without internet access and without waiting for a
  download.
- **Acceptance criteria**:
  1. `TR-FUN-270.1` A «Réglages» screen, reached by a discreet button, lists the speech-recognition
     models of the catalogue with their French label and description (e.g. «Le plus précis, mais
     plus lent»); the current choice is marked.
  2. `TR-FUN-270.2` A new choice applies to the next started recording, with no restart and no
     network access; a recording already in progress keeps its model.
  3. `TR-FUN-270.3` The choice is kept after a restart of the application.
  4. `TR-FUN-270.4` A model that is not present (direct run, not downloaded yet, offline) is shown
     greyed out with «Pas disponible sans internet».
  5. `TR-FUN-270.5` The transcript records the model used (`TR-TEC-560`).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)
- **Notes**: "Instantaneous" is read as: no download, no restart, effective for the next recording;
  loading the model into memory still takes from a few seconds to a minute on CPU at the start of
  that recording. Owner decisions 2026-12-08: no preload when a model is chosen; no choice per
  recording on the import screen; the choice is kept in `<data_dir>/preferences.json`. The user's
  choice wins over the `whisper_model` setting, which wins over the catalogue default
  (`TR-TEC-370.3`); a model that is not available cannot be chosen.

### TR-FUN-280 — Interrupted processing resumes by itself
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-200
- **Statement**: When the application stops while a recording is being processed (restart,
  update, computer turned off), it SHALL start that processing again by itself at its next
  start, from the first step, with nothing for the user to do.
- **Acceptance criteria**:
  1. `TR-FUN-280.1` A job `running` when the server stopped is, at the next start, put back first
     in the queue (before the jobs that were waiting) and processed again from step 1, with the
     same file, the same number of voices, and the speech model and forced language of the first
     try (recorded with the job when it first starts).
  2. `TR-FUN-280.2` The list and «Reprendre» show it «En attente» then «En cours», never «Pas
     réussi»; its progress screen shows «L’application a été arrêtée : je recommence ce travail
     depuis le début.» until it ends.
  3. `TR-FUN-280.3` It is started again only once: if the server stops again during this second
     try, the job is marked failed with the message of `TR-FUN-250.3` («L’application a été
     arrêtée pendant le travail. Recommence avec le même fichier.»), so that a recording that
     makes the server stop (e.g. out of memory) cannot loop forever.
  4. `TR-FUN-280.4` A job the user stopped or deleted is never started again.
- **Verification**: test
- **Source**: owner request 2026-12-09 («rédige l'exigence de relance automatique»), after a job
  of a 16 min recording was lost to a server restart.
- **Notes**: replaces `TR-TEC-180.4` («marked `failed` (code `interrupted`) at the next start»)
  for the first interruption (`TR-TEC-180.4` reworded accordingly). Model and language of the
  first try, so the result does not depend on the restart: owner decision 2026-12-09.
