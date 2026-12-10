<!-- version: 6 | path: requirements/functional/FUN-800-jobs.md | project: AyFondation/AyTranscriptor -->
# FUN-800 — Manage previous recordings

### TR-FUN-800 — Manage previous recordings
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL keep each processed recording with its transcript so the user
  can come back to it, start another one, or delete it.
- **Acceptance criteria**:
  1. `TR-FUN-800.1` A transcript edited, then reopened after a server restart, is identical.
- **Verification**: test
- **Source**: prototype («Reprendre»); CLAUDE.md v4 (`GET /api/jobs`)

### TR-FUN-810 — Resume
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-800
- **Statement**: The import screen SHALL offer «Reprendre « <fichier> »» for the most recent job
  and a list of previous jobs (file name, date, status), most recent first.
- **Acceptance criteria**:
  1. `TR-FUN-810.1` «Reprendre» opens the most recent job: the editor if it is done, the progress
     screen if it is running.
  2. `TR-FUN-810.2` The list shows every job; failed or cancelled jobs are shown as such and
     cannot be opened in the editor.
  3. `TR-FUN-810.3` No «Reprendre» and no list when there is no job.
- **Verification**: test
- **Source**: prototype; CLAUDE.md v4

### TR-FUN-820 — Start another recording
- **Status**: deprecated
- **Priority**: must
- **Parent**: TR-FUN-800
- **Statement**: «Nouveau» in the editor SHALL return to the import screen with no file chosen;
  the current job stays saved.
- **Acceptance criteria**:
  1. `TR-FUN-820.1` The import screen is reset (no file, «C'est parti» disabled).
  2. `TR-FUN-820.2` The job left is offered by «Reprendre».
- **Verification**: test
- **Source**: prototype
- **Notes**: Deprecated by owner decision 2026-12-09: «Nouveau» is removed from the editor;
  closing the editor is `TR-FUN-840.1` (and the home link of `TR-FUN-990`).

### TR-FUN-830 — Delete a recording
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-800
- **Statement**: The user SHALL be able to delete a job, after confirmation; deletion removes the
  recording, the transcripts and the exports from the disk.
- **Rationale**: recordings are personal data; the user must be able to erase them
  (confidentiality, `TR-TEC-400`).
- **Acceptance criteria**:
  1. `TR-FUN-830.1` A confirmation names the file and says that it cannot be undone.
  2. `TR-FUN-830.2` After deletion, the job's directory no longer exists and the job is no longer listed.
  3. `TR-FUN-830.3` A running job is cancelled before deletion.
- **Verification**: test
- **Source**: proposal (confidentiality)

### TR-FUN-840 — Close or delete the open recording
- **Status**: approved
- **Priority**: must
- **Parent**: TR-FUN-800
- **Statement**: The editor SHALL let the user close the open recording from the top right corner
  and delete it, without going back to the list.
- **Acceptance criteria**:
  1. `TR-FUN-840.1` The «×» «Fermer» button of `TR-FUN-990.2` closes the editor: the import screen
     is shown reset (no file, «C'est parti» disabled); the job stays saved, is offered by
     «Reprendre» and reopens identical. The editor has no «Nouveau» button any more.
  2. `TR-FUN-840.2` A discreet bin button next to the file name at the top, named «Supprimer
     « <fichier> »» for screen readers and on hover, asks the confirmation of `TR-FUN-830.1`;
     «Oui» deletes the job (`TR-FUN-830.2`) and shows the import screen, where the job is neither
     offered by «Reprendre» nor listed; «Non» leaves the editor unchanged.
- **Verification**: test
- **Source**: owner request 2026-12-09 («je veux aussi un bouton fermer quand j'ouvre un audio
  et je veux pouvoir supprimer un audio»); navigation plan validated 2026-12-09.
- **Notes**: Owner decisions 2026-12-09: «Nouveau» removed (replaced by «×» and the home link);
  bin next to the file name, away from «Télécharger»; Escape closes the editor (`TR-FUN-990.3`).
