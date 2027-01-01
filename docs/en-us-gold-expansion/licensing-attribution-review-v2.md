# Candidate-specific licensing and attribution review, v2

## Exact artifact

- Data version: `task-0027-v2`
- Candidate asset SHA-256: `6693522bc11beb0054e8ed417987397a2e46ccda53c39bea6e58b2d519967cff`
- Candidate logical SHA-256: `625ac27624ec153ba98cf9a3d431e178c4d7738dc51e0b14b7030e04c321d5e1`
- Provenance sidecar SHA-256: `a3261a11f536e012646b3b8035330a32eb1f92c993bd181f0c885f41db6517fc`
- Candidate manifest SHA-256: `8a167e3077e35cdc1f1bcd7781ffa712da6b1a44eba50d506a496298a27a62ce`
- Candidate dataset audit SHA-256: `a86b1bd4ecf4c4c6c82669ca8343c908addb943e59c8644f2700c818cdc3a1ec`
- Corrected quality packet SHA-256: `6405af19287571b2b208d5332a228b1f4892da3207e421d37d1c8264460d34ee`

This review record is candidate-specific. Its hashes must be refreshed if any bound artifact changes. No approval from the v1 run or other release is inherited.

## Source scope reviewed

- LexHint native English dictionary schema 10, dataset `2026.09.09`, supplies spelling inventory only. Source release asset SHA-256: `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`. Extracted database SHA-256: `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`.
- The source is Wiktionary-derived through Wiktextract and Kaikki. The corresponding upstream `ATTRIBUTION.md` is included byte-for-byte in this repository.
- The candidate preserves the separate effective `en-us:gold` baseline, logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`. Generated eSpeak pronunciations and conversion output are not described as LexHint pronunciations.
- Proposed data-rights and attribution language is in `NOTICE-en-us-gold-expanded-v2.md`.

## eSpeak runtime disposition

The owner, identified by GitHub handle `holgern`, confirmed at `2026-12-30T20:03:31Z` that the generator runtime is eSpeak-NG 1.52, stated that they reviewed the Apache License 2.0 file `COPYING.APACHE` at the upstream `1.52.0` tag, and approved its use for the recorded runtime identity. The tag resolves to commit `4870adfa25b1a32b4361592f1be8a40337c58d6c`.

The bound runtime identity is engine version `1.52.0`, runtime package `0.1.6`, loader `0.2.4`, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, data SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`, and stable identity SHA-256 `f02c6b66ed97c68ee706c4dd2fd2269b4c91dc289458e0a64b7200df2db90f1b`. The rebuilt transform report has null `source_revision` and `upstream_revision`. The upstream tag reference is recorded as the owner's provenance attestation, not as an independently verified binary build mapping.

The notice retains the conditional output-license discussion and identifies the English rules source's GPL-3.0-or-later notice. It does not claim that the installed binary and data tree were proven to come from the upstream tag, that all generated output is covered by one license, or that the project controls all rights. This review is not an independent legal opinion.

## Independent gates

| Gate | Status | Reviewer | Evidence |
| --- | --- | --- | --- |
| Exact-artifact licensing and attribution review | `publication_review_approved` | `holgern` | Owner's eSpeak-NG 1.52.0 Apache license review, runtime identity above, and this final candidate binding |
| Candidate pronunciation-quality review | `quality_review_passed` | `holgern` | Owner approved pronunciation quality for the full packet including the 50 text-only regression cases in chat on 2026-12-31 |
| Exact-artifact listening review | `listening_review_passed` | `holgern` | Owner approved all 253 corrected clips in chat on 2026-12-31; bound to render manifest `14f8e2450a1dc09e5814c3c9e3afe123de5908aa847885eb7dbc5f2ddab70193` |
| Owner publication approval | `owner_publication_approved` | `holgern` | Owner requested finalization for release and directed publication under GitHub handle `holgern` |

All four exact-artifact gates are recorded in `release-approvals-v2.json` and match the final build hashes. The historical `data-2026.12.24` release remains immutable and unchanged. This record is not formal legal advice.
