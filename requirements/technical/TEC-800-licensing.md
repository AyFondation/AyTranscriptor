<!-- version: 4 | path: requirements/technical/TEC-800-licensing.md | project: AyFondation/AyTranscriptor -->
# TEC-800 — Licensing

### TR-TEC-800 — Free software licence
- **Status**: approved
- **Priority**: must
- **Statement**: The application SHALL be free software under the GNU General Public License
  version 3, declared in the repository, in the package metadata and in the UI; the licences of
  everything it bundles SHALL be compatible with it.
- **Acceptance criteria**:
  1. `TR-TEC-800.1` `LICENSE` at the repository root holds the unmodified text of the GNU GPL
     version 3, and `pyproject.toml` declares the SPDX licence expression `GPL-3.0-or-later`;
     a test fails otherwise.
  2. `TR-TEC-800.2` The inventory (`TR-TEC-690`) lists the application with its licence, and
     the «À propos» screen (`TR-FUN-950`) shows it.
  3. `TR-TEC-800.3` A test fails when a Python library of the inventory has a licence outside
     the list of licences compatible with GPLv3 kept in the repository (e.g. MIT, BSD, ISC,
     Apache-2.0, PSF, MPL-2.0, LGPL, GPL-3.0); a library declaring no licence is reported for
     review.
- **Verification**: test
- **Source**: owner decision 2026-12-08 ("ok pour GPLv3"; post-mortem J58: Apache-2.0
  dependencies — transformers, huggingface-hub, lightning… — rule out GPL-2.0-only)
- **Notes**: «GPL-3.0-or-later» chosen by the owner (2026-12-08). The `LICENSE` text comes
  from gnu.org (network access: owner step). Models are data, not code: their licences (MIT for Whisper, CC-BY-4.0 for pyannote community-1) are shown by the
  inventory (`TR-TEC-690.3`) but not checked by 800.3 — should a model licence be checked too?
  ffmpeg in the image is an LGPL or GPL build depending on its options, both compatible.
  Owner decisions 2026-12-09: `regex` (`Apache-2.0 AND CNRI-Python`) accepted as a named
  exception at its locked version; the NVIDIA GPU runtime wheels (`nvidia-*-cu12`, GPU image)
  accepted as system libraries (GPLv3 section 1); both in `licences.toml`, the check also runs
  on the inventory of each built image.
