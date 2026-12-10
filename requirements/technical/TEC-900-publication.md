<!-- version: 1 | path: requirements/technical/TEC-900-publication.md | project: AyFondation/AyTranscriptor -->
# TEC-900 — Publication

### TR-TEC-900 — State of the project visible
- **Status**: draft
- **Priority**: should
- **Statement**: The README SHALL show, as badges at its top, the state of the `main` branch as
  measured by the CI (`TR-TEC-700`), and the facts a visitor checks first, each badge linking to
  its source.
- **Acceptance criteria**:
  1. `TR-TEC-900.1` The README shows: CI gates (status of the CI workflow), server coverage, UI
     coverage, verified requirements, licence GPL-3.0-or-later, Python 3.13, published image
     (`TR-TEC-910`).
  2. `TR-TEC-900.2` The figures (coverages, requirements, gates) come from the last CI run on
     `main` (`AYI-FUN-660`), published on the `badges` branch; no third-party service receives
     code, test results or data — only shields.io reads the published figures.
  3. `TR-TEC-900.3` Every badge links to its source: workflow runs, `requirements/TRACEABILITY.md`,
     `LICENSE`, the image's package page.
- **Verification**: inspection
- **Source**: owner request 2026-12-10

### TR-TEC-910 — Published image
- **Status**: draft
- **Priority**: could
- **Parent**: TR-TEC-900
- **Statement**: The CI SHALL build the image (`TR-TEC-670`) and publish it on
  `ghcr.io/ayfondation/aytranscriptor`, so that anyone can run the application with one command.
- **Acceptance criteria**:
  1. `TR-TEC-910.1` On a version tag `vX.Y.Z`, the CI builds the CPU image and publishes it with
     the tags `X.Y.Z` and `latest`, only when the gates of `TR-TEC-700` pass on that commit.
  2. `TR-TEC-910.2` The published image carries its CycloneDX inventory (`TR-TEC-690`) and the
     OCI labels source, version and licence.
  3. `TR-TEC-910.3` The Hugging Face token is a secret of the repository, passed as a build
     secret; it is absent from every layer and from the build logs (`TR-TEC-670.3`).
- **Verification**: inspection
- **Source**: owner request 2026-12-10
- **Notes**: open questions for the owner — (1) the image embeds every catalogue model
  (`TR-TEC-670`); `pyannote/speaker-diarization-community-1` is gated on Hugging Face: may it be
  redistributed in a public image? If not, the public image leaves it out and fetches it on first
  run (an exception to `TR-TEC-410`), or is not public. (2) Size: more than 10 GB with every
  model, near the disk limit of GitHub's free runners — CPU image only? (3) Trigger: version tags
  (proposed) or every push on `main`?
