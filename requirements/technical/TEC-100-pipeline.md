<!-- version: 11 | path: requirements/technical/TEC-100-pipeline.md | project: AyFondation/AyTranscriptor -->
# TEC-100 — Processing pipeline

### TR-TEC-100 — Processing pipeline
- **Status**: approved
- **Priority**: must
- **Statement**: The server SHALL turn one recording into a transcript of words with timestamps,
  confidence, speaker and overlap information, through the stages decode → ASR → alignment →
  diarization → merge → persist, run as a background job.
- **Acceptance criteria**:
  1. `TR-TEC-100.1` With fake ML components, a generated test recording goes through all stages
     and produces a transcript valid against `TR-TEC-210`.
- **Verification**: test
- **Source**: CLAUDE.md v4 (architecture, decided)

### TR-TEC-110 — Decode
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL decode the upload with ffmpeg into a mono 16 kHz WAV file kept
  in the job directory, and SHALL measure the recording duration.
- **Acceptance criteria**:
  1. `TR-TEC-110.1` The WAV is mono, 16 kHz, 16-bit PCM; its duration matches the source within 50 ms.
  2. `TR-TEC-110.2` ffmpeg is called with an argument list (no shell); a decoding failure raises
     a typed error mapped to `TR-FUN-120.3` / `TR-FUN-250`.
  3. `TR-TEC-110.3` Video files are accepted; only their first audio track is used.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-120 — Speech recognition (ASR)
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL transcribe with faster-whisper, with the speech-recognition
  model chosen by the user (`TR-FUN-270`) among the catalogue, `large-v3-turbo` by default (close
  to `large-v3` and several times faster on a CPU), in the language of the job (`TR-TEC-390`), with VAD filter, word timestamps,
  word probabilities and a short punctuated prompt in that language.
- **Acceptance criteria**:
  1. `TR-TEC-120.1` The model is the user's current choice when the job starts (`TR-FUN-270`),
     otherwise the catalogue default or the `whisper_model` setting (`TR-TEC-370`); the language
     is the job's (`TR-TEC-390`).
  2. `TR-TEC-120.2` The call enables `vad_filter`, `word_timestamps` and disables
     `condition_on_previous_text` (`TR-TEC-530`).
  3. `TR-TEC-120.3` Each word yields text, start, end and probability.
  4. `TR-TEC-120.4` The call passes, as `initial_prompt`, a fixed short sentence in the job's
     language, punctuated and capitalised, holding no name nor any word of a recording, so that
     the text keeps its punctuation and capitals.
- **Verification**: test
- **Source**: CLAUDE.md v4; default `large-v3-turbo`: owner decision 2026-12-09 (16 min recording ≈ 50 min on CPU with `large-v3`); language and prompt: owner decision 2026-12-09 (large-v3 without context dropped punctuation and capitals, J98); model choice: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)

### TR-TEC-130 — Word alignment
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL refine word timestamps with WhisperX forced alignment
  (the wav2vec2 model of the job's language, `TR-TEC-390`), using WhisperX only for this step.
- **Rationale**: faster-whisper and pyannote are called directly to avoid WhisperX pinning their
  versions (and torch's).
- **Acceptance criteria**:
  1. `TR-TEC-130.1` Only the alignment API of WhisperX is imported (checked by inspection and an
     import test).
  2. `TR-TEC-130.2` A word that cannot be aligned keeps its ASR timestamps and is not dropped.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-140 — Diarization
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL find who speaks when with pyannote.audio 4.x and the model
  `pyannote/speaker-diarization-community-1`, using the speaker-count hint, and SHALL use both its
  overlap-aware and exclusive outputs.
- **Acceptance criteria**:
  1. `TR-TEC-140.1` Speaker-count hint mapping as in `TR-FUN-140.3`.
  2. `TR-TEC-140.2` The overlap-aware output gives the overlap regions; the exclusive output gives
     one speaker per instant for word assignment (attribute names verified against the
     installed version and covered by a `models` test).
  3. `TR-TEC-140.3` The Hugging Face token is read from `secrets/HF_TOKEN` (`TR-TEC-330`) only
     to download the models beforehand (image build, `make models`); a missing or refused token
     stops that download with a clear message.
- **Verification**: test
- **Source**: CLAUDE.md v4; owner decision 2026-12-09: models are never downloaded while the application runs

### TR-TEC-150 — Merge words and speakers
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL assign each word to the speaker with the largest temporal
  overlap in the exclusive diarization, and SHALL give words inside overlap regions an `ov` id
  per contiguous region.
- **Acceptance criteria**:
  1. `TR-TEC-150.1` Every word gets exactly one speaker; a word overlapping no segment gets the
     nearest segment's speaker.
  2. `TR-TEC-150.2` A word is in an overlap region when at least half of its duration lies in it;
     contiguous overlapping words share one `ov` id; ids are 1, 2, 3… in time order.
  3. `TR-TEC-150.3` No word is added, removed or reordered by the merge (`TR-TEC-540`).
  4. `TR-TEC-150.4` Speakers are numbered `S0, S1…` by first appearance and named in the
     language of the interface that sent the recording (`TR-TEC-220`): `Voix 1, Voix 2…` in
     French, `Voice 1, Voice 2…` in English, with palette colours (`TR-FUN-320`).
- **Verification**: test
- **Source**: CLAUDE.md v4; names in the interface language: owner approval 2026-12-09 (`TR-FUN-960`)

### TR-TEC-160 — Multi-channel recordings
- **Status**: approved
- **Priority**: could
- **Parent**: TR-TEC-100
- **Statement**: When a recording has one channel per person, the server MAY transcribe each
  channel separately and use the channel as the speaker, instead of diarization.
- **Rationale**: one microphone per person is the real fix for overlapping speech (N3).
- **Acceptance criteria**:
  1. `TR-TEC-160.1` A 2-channel recording processed in this mode gives words of channel 1 to one
     speaker and words of channel 2 to the other.
- **Verification**: test
- **Source**: CLAUDE.md v4 (N3)
- **Notes**: open — offer this mode to the user (how?), or detect automatically?

### TR-TEC-170 — Device selection
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: The server SHALL work with and without an NVIDIA GPU: it SHALL detect CUDA
  (unless overridden by the `device` setting) and choose compute settings accordingly.
- **Acceptance criteria**:
  1. `TR-TEC-170.1` CUDA available and `device=auto` → faster-whisper `float16`, pyannote on `cuda`.
  2. `TR-TEC-170.2` Otherwise → faster-whisper `int8`, pyannote on `cpu`.
  3. `TR-TEC-170.3` `device=cuda` without CUDA fails at startup with a clear message.
  4. `TR-TEC-170.4` The selected device is sent in the progress events (`TR-FUN-230`) and stored
     in the transcript metadata (`TR-TEC-560`).
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-180 — Background jobs
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-100
- **Statement**: Jobs SHALL run in the background, one at a time in submission order, report
  progress per stage, and be cancellable.
- **Acceptance criteria**:
  1. `TR-TEC-180.1` Job states: `queued → running → done | failed | cancelled`; transitions persisted.
  2. `TR-TEC-180.2` Progress events give stage index (1–5, `TR-FUN-210.2`), overall percentage
     (non-decreasing), device, and error code on failure.
  3. `TR-TEC-180.3` Cancellation is checked between stages and between ASR segments; the job
     stops within 5 s.
  4. `TR-TEC-180.4` A job `running` when the server stopped is queued again at the next start
     (`TR-FUN-280`); one already started again once is marked `failed` (code `interrupted`).
- **Verification**: test
- **Source**: CLAUDE.md v4; proposal (single job: memory of large-v3 + pyannote)

### TR-TEC-190 — Overlap source separation (N2)
- **Status**: approved
- **Priority**: could
- **Parent**: TR-TEC-100
- **Statement**: The server MAY separate overlapping voices with PixIT
  (`pyannote/speech-separation-ami-1.0`) and transcribe each source; disabled by default
  (`overlap_separation` setting).
- **Rationale**: trained on English meetings; separated audio raises hallucination risk; needs
  pyannote.audio 3.3.2, hence an isolated environment called as a subprocess.
- **Acceptance criteria**:
  1. `TR-TEC-190.1` Disabled by default; when disabled, no PixIT code is loaded.
  2. `TR-TEC-190.2` Before enabling, an evaluation on real French recordings shows a word error
     rate in overlap zones lower than without separation (analysis report).
- **Verification**: analysis
- **Source**: CLAUDE.md v4 (N2, open decision 1)
- **Notes**: open decision — implement as an optional module or not.
