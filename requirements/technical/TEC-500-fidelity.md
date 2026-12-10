<!-- version: 4 | path: requirements/technical/TEC-500-fidelity.md | project: AyFondation/AyTranscriptor -->
# TEC-500 — Fidelity

### TR-TEC-500 — Fidelity first
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL favour faithfulness to what was said over speed: nothing heard
  is silently dropped, nothing unheard is silently added, and every doubt is shown to the user.
- **Acceptance criteria**:
  1. `TR-TEC-500.1` On the reference French test recordings (`models` tests), word error rate and
     diarization error rate are measured and recorded per release (analysis report).
- **Verification**: analysis
- **Source**: CLAUDE.md v4 (goal 1 "fidelity / rigour")
- **Notes**: reference recordings to provide (consented, representative: 2–5 people, overlaps);
  proposed in `TR-TEC-570`.

### TR-TEC-510 — Low-confidence flag
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: Words with probability below the `low_confidence` setting (default 0.6) SHALL be
  reported as uncertain to the UI and in exports.
- **Acceptance criteria**:
  1. `TR-TEC-510.1` The threshold is a setting shared with the UI (`TR-TEC-280.2`).
  2. `TR-TEC-510.2` The comparison is strict (`p < threshold`); corrected words are never uncertain.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-520 — Corrections traceable
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: User corrections SHALL stay identifiable (`fx = 1`) and the machine output SHALL
  stay available (`TR-FUN-560`).
- **Acceptance criteria**:
  1. `TR-TEC-520.1` A save cannot clear `fx` on a word whose text differs from the original output.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-530 — Hallucination mitigation
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: The ASR SHALL be configured to limit invented text on silence and noise, and
  suspicious segments SHALL be flagged.
- **Acceptance criteria**:
  1. `TR-TEC-530.1` VAD filter on and `condition_on_previous_text=False` (`TR-TEC-120.2`).
  2. `TR-TEC-530.2` Words of segments with compression ratio > 2.4 or average log-probability
     < −1.0 get `p` capped at 0.3 (hence flagged uncertain).
  3. `TR-TEC-530.3` A silent recording gives an empty transcript, not invented words (`models` test).
- **Verification**: test
- **Source**: CLAUDE.md v4; thresholds from Whisper defaults (to confirm on real recordings)

### TR-TEC-540 — No silent loss
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: After ASR, no processing step SHALL drop, duplicate or reorder words.
- **Acceptance criteria**:
  1. `TR-TEC-540.1` Property test: for any ASR output and diarization, alignment + merge keep the
     same word sequence (text and count).
- **Verification**: test
- **Source**: proposal (rigour)

### TR-TEC-550 — Consistent timestamps
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: Word timestamps SHALL be ordered and within the recording.
- **Acceptance criteria**:
  1. `TR-TEC-550.1` Property test: `0 ≤ s ≤ e ≤ duration` and starts non-decreasing, after every
     stage and every edit.
- **Verification**: test
- **Source**: proposal (rigour)

### TR-TEC-560 — Reproducibility metadata
- **Status**: approved
- **Priority**: should
- **Parent**: TR-TEC-500
- **Statement**: The transcript SHALL record how it was produced.
- **Acceptance criteria**:
  1. `TR-TEC-560.1` `meta` contains: application version, model names and versions, language,
     device, compute type, settings used (no secret), processing start/end time.
- **Verification**: test
- **Source**: proposal (rigour)

### TR-TEC-570 — Reference test recordings
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-500
- **Statement**: The reference recordings of the real-model tests (`models`) SHALL be excerpts of
  openly licensed meeting corpora, fetched on demand, pinned, and never committed or packaged, so
  every run measures the same audio against the same human reference.
- **Rationale**: real conversations with several people and overlaps, recorded with consent by
  the corpus authors, instead of personal recordings; the same excerpts give comparable figures
  from one release to the next (`TR-TEC-500.1`, `TR-TEC-640.1`).
- **Acceptance criteria**:
  1. `TR-TEC-570.1` A committed list `recordings.toml` gives, for each excerpt: corpus, meeting id,
     language, start and end time, source (dataset id and pinned revision or URL), SHA-256 of the
     audio, licence and attribution text.
  2. `TR-TEC-570.2` It holds at least one French excerpt of SUMM-RE (CC BY-SA 4.0) and one English
     excerpt of the AMI Meeting Corpus (CC BY 4.0), each 2 to 3 minutes long, with at least 3
     speakers and one passage where two people speak at once.
  3. `TR-TEC-570.3` `make test-recordings` downloads the excerpts into `test-recordings/` and
     checks each hash; a file whose hash differs is refused and removed.
  4. `TR-TEC-570.4` `test-recordings/` is ignored by git and outside the Docker build context
     (`TR-TEC-450`); no excerpt is ever committed or put in an image.
  5. `TR-TEC-570.5` The human reference of each excerpt (words and speaker turns, from the corpus
     annotations) is fetched with it, so word and diarization error rates can be computed.
  6. `TR-TEC-570.6` A `models` test that needs an excerpt not yet downloaded is skipped with a
     message naming `make test-recordings`.
- **Verification**: test
- **Source**: owner decisions 2026-12-10 (SUMM-RE and AMI accepted as test recordings; approved)
- **Notes**: owner answers 2026-12-10 — (1) AMI's licence is confirmed from the licence file of the
  download (the official site says CC BY 4.0, OpenSLR an older NC-SA licence); if NC-SA, AMI is
  kept for tests only. (2) SUMM-RE may be fetched with the read token of `secrets/HF_TOKEN`, as
  the models. (3) Claude proposes the meetings and time ranges (lively, several voices,
  overlaps); the owner validates them by listening.

