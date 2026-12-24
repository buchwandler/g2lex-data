# English gold expansion licensing and attribution review

## Owner direction

For task `task-0019`, the project owner approved retaining and attributing Wiktionary-derived material under CC BY-SA 4.0, while keeping software-code licensing distinct from data licensing. In the run 29 review, the owner confirmed CC BY-SA 4.0 for Wiktionary-derived database rights with the stated attribution and modification notice, and approved keeping the legacy Apache-2.0 attribution separate.

## Candidate notice and source evidence

The candidate-specific release notice is `docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded.md`. It is bound to the run 29 asset SHA-256 `7772be51b3ed68831e427f82defde78c19da332cc21201f8d48288d9f32d913a` and provenance sidecar SHA-256 `da1b39ad1ca0b375e947b18d2a448de8f95756f1752c09a330f20fd8f6be3240`.

The notice identifies English Wiktionary, Wiktextract/Kaikki, the LexHint native English dictionary schema 10 dataset `2026.09.09`, and both the compressed source artifact SHA-256 `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43` and extracted SQLite SHA-256 `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`. It describes transformations, generated eSpeak-NG pronunciation runtime hashes, and the retained KokoroG2P 0.9.17 Apache-2.0 source. The upstream release's `ATTRIBUTION.md` was fetched byte-for-byte; its SHA-256 is `f33bd7f9e6efdd2c957280981da09146f7abde528b57ced594c9d403ed23625f`. The exact copy is `docs/en-us-gold-expansion/ATTRIBUTION.md`.

The owner-directed database-rights scope is CC BY-SA 4.0 for the Wiktionary-derived compilation. The repository code license and legacy KokoroG2P source notice remain distinct.
## Owner decision and publication status

The project owner has approved the recorded license disposition: CC BY-SA 4.0 for the Wiktionary-derived database rights, with the stated attribution and modification notice, and separate Apache-2.0 attribution for retained legacy contents. `datasets.toml` now records `license_review_status = "publication_review_approved"`.

This records the project owner's decision, not an independent legal opinion. Run 29's existing manifest remains bound to the earlier pending status and must not be edited manually. A fresh build with the approved settings is required before release.
## References

- Exact LexHint release notice: <https://github.com/buchwandler/lexhint-datasets/releases/download/data-en-native-2026.09.09/ATTRIBUTION.md>
- LexHint source artifact: <https://github.com/buchwandler/lexhint-datasets/releases/download/data-en-native-2026.09.09/lexhint-en-native-dictionary-s10-2026.09.09.sqlite3.gz>
- Wiktionary copyrights: <https://en.wiktionary.org/wiki/Wiktionary:Copyrights>
- CC BY-SA 4.0 legal code: <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en>
- CC license compatibility guidance: <https://creativecommons.org/compatible-licenses/>
- Legacy KokoroG2P source: <https://github.com/buchwandler/kokorog2p/blob/6ebdc3a89d608964e4b1b1b9958fb43b4574f04b/lexicons/sources/en/us_gold.json>
