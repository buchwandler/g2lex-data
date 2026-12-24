# Attribution and license scope: `en-us:gold-expanded`

This notice applies to the English US expanded pronunciation database asset `g2lex-en-us-gold-expanded.g2lex` (SHA-256 `7772be51b3ed68831e427f82defde78c19da332cc21201f8d48288d9f32d913a`) and its bound pronunciation provenance sidecar (SHA-256 `da1b39ad1ca0b375e947b18d2a448de8f95756f1752c09a330f20fd8f6be3240`).

## Source and changes

The expanded asset includes pronunciation material derived from English Wiktionary, extracted and transformed by Wiktextract/Kaikki and distributed through the LexHint native English dictionary, schema 10, dataset version `2026.09.09`, release tag `data-en-native-2026.09.09`. The source artifact is `lexhint-en-native-dictionary-s10-2026.09.09.sqlite3.gz` (SHA-256 `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`); the extracted SQLite database SHA-256 is `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`.

The transformed database normalizes keys, selects source variants, converts eligible IPA into the Kokoro phoneme inventory, omits partial-word variants from complete-word outputs, retains conversion failures in provenance, and supplements missing pronunciations with generated eSpeak-NG outputs. The exact upstream LexHint `ATTRIBUTION.md` is included with the release as `ATTRIBUTION.md`.

## License scope and attribution

Database rights in the Wiktionary-derived compilation are designated CC BY-SA 4.0 under the project owner's direction. The license text and terms are at <https://creativecommons.org/licenses/by-sa/4.0/>. Attribute English Wiktionary contributors and identify the LexHint/Wiktextract/Kaikki extraction and the modifications described above.

The asset also preserves legacy English pronunciation values from KokoroG2P 0.9.17, source commit `6ebdc3a89d608964e4b1b1b9958fb43b4574f04b`, source path `lexicons/sources/en/us_gold.json`. The legacy source identifies Apache-2.0. Its license and attribution remain distinct from the Wiktionary-derived database rights. The release includes the Apache-2.0 license text as `LICENSE`.

The `g2lex-data` program source and the database asset have distinct license scopes. This database notice does not change the program's code license or relicense the legacy source contents as CC BY-SA.

## Generated pronunciation runtime

Generated pronunciations are labeled as generated in provenance. They were produced with eSpeak-NG 1.52.0.1, source revision `724808c`, voice `en-us`, runtime library SHA-256 `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815`, and data SHA-256 `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`.

The upstream LexHint attribution notice is copied byte-for-byte from release `data-en-native-2026.09.09`; its SHA-256 is `f33bd7f9e6efdd2c957280981da09146f7abde528b57ced594c9d403ed23625f`.
