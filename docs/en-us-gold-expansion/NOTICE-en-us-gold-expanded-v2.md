# Candidate notice for `en-us:gold-expanded` contract v2

This notice is bound to the task-0025 candidate only. It is not a publication notice or an approval to distribute the candidate.

- Generated-only asset: `g2lex-en-us-gold-expanded.g2lex`
- Asset SHA-256: `40da7353bc4a8909558ea703a9c0f04b77ed5e1a8f4fdd9dffdeb670cba3a827`
- Pronunciation provenance sidecar SHA-256: `f8f2e9f40bf2666fb0ca005bd21599d0a5688a0ab6ee7fd03b7aed6130da7956`
- Contract: layered asset contract v2, `kokoro-v1`, minimum KokoroG2P version `0.9.20`
- Baseline: `en-us:gold`, 356,764 typed entries, logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`

## Source and transformations

LexHint native English dictionary schema 10, dataset `2026.09.09`, supplies spelling inventory only. Its compressed source artifact SHA-256 is `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`; the extracted SQLite database SHA-256 is `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`. LexHint pronunciation values are not used to generate this candidate.

Eligible missing spellings are generated with eSpeak-NG `1.52.0.1`, revision `724808c`, voice `en-us`, then converted through the pinned KokoroG2P eSpeak converter. The converter package is KokoroG2P `0.9.17`, wheel SHA-256 `8f0352a3df400b32a83c63ffcc0e204fdb406195c785667f162907a26bc75189`. Runtime-library and data hashes are recorded as platform-specific provenance. They are not cross-platform equality gates.

The candidate contains a generated-only layer, not a flattened replacement for the gold baseline. Its exact build manifest, dataset audit, sampled review packet and bound provenance sidecar are shipped with a future approved release.

## Attribution and licensing scope

The spelling inventory derives from the LexHint native English dictionary, which extracts and transforms English Wiktionary material through Wiktextract/Kaikki. The upstream release attribution is copied in `ATTRIBUTION.md`. Existing project-owner direction identifies CC BY-SA 4.0 database rights for the Wiktionary-derived compilation, with English Wiktionary contributor attribution and a modification notice. The original gold baseline retains its separate KokoroG2P Apache-2.0 provenance. Program-code licensing and data licensing are distinct.

The earlier v1 owner direction is not an artifact-specific v2 license approval. Independent licensing review of this exact v2 candidate remains pending. Consult `licensing-attribution-review-v2.md` and `release-approvals-v2.json` for the current gate record.

## Quality and publication status

The `unlived` pronunciation is a separate reviewed exception for one standalone lexical token, with the tokenizer-defined punctuation scope. That exception does not approve any generated pronunciation or override an exact baseline entry.

For this candidate, pronunciation-quality review, listening review, licensing review and owner publication approval are separate gates. The review packet is `not_reviewed`; audio has not been rendered. All four approvals are pending. The published `data-2026.12.24` asset remains immutable. No release under the public ID is authorized by this notice.
