# Candidate-specific licensing and attribution review, v2

## Exact artifact

- Candidate asset SHA-256: `40da7353bc4a8909558ea703a9c0f04b77ed5e1a8f4fdd9dffdeb670cba3a827`
- Provenance sidecar SHA-256: `f8f2e9f40bf2666fb0ca005bd21599d0a5688a0ab6ee7fd03b7aed6130da7956`
- Candidate manifest SHA-256: `e3d19a9e7cd2ceb3e287c2156522fff35aaf45e1dcf9e4d7151e4658b55a54c5`
- Candidate review packet SHA-256: `bde520c4660aa6a4112254bc1299b54e9860373c6fa20a4e9c901b799109ea44`

This review record is candidate-specific. Its hashes must be refreshed if any bound artifact changes. No approval from the v1 run or other release is inherited.

## Source scope to review

- LexHint native English dictionary schema 10, dataset `2026.09.09`, supplies spelling inventory only. Compressed source SHA-256: `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`. Extracted database SHA-256: `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`.
- The source is Wiktionary-derived through Wiktextract/Kaikki. The corresponding upstream `ATTRIBUTION.md` is included byte-for-byte in this repository.
- The candidate preserves the separate effective `en-us:gold` baseline, whose legacy source attribution is Apache-2.0. Generated eSpeak pronunciations and conversion output must not be described as LexHint pronunciations.
- Proposed data-rights and attribution language is in `NOTICE-en-us-gold-expanded-v2.md`. The previous owner direction for v1 is context only, not a v2 review decision.

## Independent gates

| Gate | Status | Reviewer | Evidence |
| --- | --- | --- | --- |
| Exact-artifact licensing and attribution review | `NOT RUN` | None | None |
| Candidate quality review | `NOT RUN` | None | None |
| Exact-artifact listening review | `NOT RUN` | None | None |
| Owner publication approval | `NOT RUN` | None | None |

Do not change a gate to approved until the reviewer has inspected the exact bound artifact and recorded evidence in `release-approvals-v2.json`. Licensing review is not an independent legal opinion. Publication remains blocked until all four gates pass and the approval record matches the final build hashes.
