# Candidate-specific licensing and attribution review, v2

## Exact artifact

- Candidate data version: `task-0026-v1`
- Candidate asset SHA-256: `36d0f8eec05bde6e14f45d3d3ec963b6802d134f48883a52911de3ac6d6f2099`
- Provenance sidecar SHA-256: `bcf414f1d4c59b4816d779d221b8c1a56622551680aecb0363c3a4bf5b696a40`
- Candidate manifest SHA-256: `11240113ff7fd6597593cef677f4de70b6e2d3137fedba57644b3c82e1a988cf`
- Candidate dataset audit SHA-256: `a7c79950b265ed73c85a062af5b037313da646fbc72a9cd8d735f90684faa8de`
- Candidate review packet SHA-256: `ca0caca4d98ed7d4a1fba19b66153ebd815ba65c344f2c5224c7da2ccfaf2b74`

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
