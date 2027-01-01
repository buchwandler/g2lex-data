# Candidate notice for `en-us:gold-expanded` contract v2

This notice records the intended licensing and attribution terms for the canonical review candidate. It is not a legal opinion, a publication approval, or permission to distribute a candidate whose release gates have not passed.

## Candidate binding

- Data version: `task-0027-v2`
- Generated-only asset: `g2lex-en-us-gold-expanded.g2lex`
- Asset SHA-256: `6693522bc11beb0054e8ed417987397a2e46ccda53c39bea6e58b2d519967cff`
- Provenance sidecar SHA-256: `a3261a11f536e012646b3b8035330a32eb1f92c993bd181f0c885f41db6517fc`
- Manifest SHA-256: `8a167e3077e35cdc1f1bcd7781ffa712da6b1a44eba50d506a496298a27a62ce`
- Contract: layered asset contract v2, `kokoro-v1`, minimum KokoroG2P version `0.9.22`
- Baseline: separate `en-us:gold`, 356,764 typed entries, logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`
- Candidate logical asset SHA-256: `625ac27624ec153ba98cf9a3d431e178c4d7738dc51e0b14b7030e04c321d5e1`

## Source and transformations

The spelling inventory derives from the LexHint native English dictionary, schema 10, dataset `2026.09.09`. The source release asset SHA-256 is `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`; the extracted SQLite database SHA-256 is `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`. LexHint pronunciation values were not used to generate the candidate. The original LexHint `ATTRIBUTION.md` is retained unchanged.

Eligible missing spellings are generated with eSpeak-NG `1.52.0.1`, voice `en-us`, then converted with the pinned KokoroG2P US eSpeak converter. The converter package is KokoroG2P `0.9.17`, wheel SHA-256 `8f0352a3df400b32a83c63ffcc0e204fdb406195c785667f162907a26bc75189`. The host package is `espeak-ng-1.52.0.1-unstable-2025-09-09`. The runtime provenance records engine version `1.52.0`, runtime package `0.1.6`, loader `0.2.4`, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, and data-tree SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`. The runtime report has null `source_revision` and `upstream_revision`; no binary-to-source-tag mapping is claimed.

The candidate is generated-only. It does not contain a flattened copy of the gold baseline. The `en-us:gold` baseline remains unchanged and separately licensed under Apache-2.0.

## Attribution and licensing scope

The project intends to offer the generated dataset and applicable pronunciation provenance sidecar under CC BY-SA 4.0 only to the extent rights subsist and the project is authorized to license them. Attribute English Wiktionary contributors, identify the LexHint release and the transformations above, and retain the upstream attribution file. This statement does not change upstream source rights or any software license. It does not warrant that every pronunciation string is independently copyrightable or that the project controls every right.

The user reviewed the Apache License 2.0 file `COPYING.APACHE` at the eSpeak-NG `1.52.0` tag and approved its use for the recorded runtime identity. The tag resolves to commit `4870adfa25b1a32b4361592f1be8a40337c58d6c`. The eSpeak-NG source also contains an English rules file with a GPL-3.0-or-later notice. The installed library and data hashes are recorded exactly, but the available records do not prove that the installed binary and data tree were built from that tag. No eSpeak-NG program, source dictionary, compiled dictionary data, or audio is included in the candidate. The output-license question remains conditional on whether particular output constitutes a covered work. This notice makes no legal determination about that condition and is not formal legal advice.

No endorsement by English Wiktionary contributors, Wikimedia, Kaikki, Wiktextract, LexHint, eSpeak-NG, or KokoroG2P is stated or implied.

## Direct source, contributor, and license references

- English Wiktionary contributors and copyright terms: https://en.wiktionary.org/wiki/Wiktionary:Copyrights
- Wiktionary: https://www.wiktionary.org/
- Kaikki English dictionary source: https://kaikki.org/dictionary/English/
- Kaikki raw Wiktextract data: https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz
- Wiktextract source and contributors: https://github.com/tatuylonen/wiktextract
- Exact LexHint release: https://github.com/buchwandler/lexhint-datasets/releases/tag/data-en-native-2026.09.09
- LexHint release attribution file: https://github.com/buchwandler/lexhint-datasets/releases/download/data-en-native-2026.09.09/ATTRIBUTION.md
- eSpeak-NG upstream release 1.52.0: https://github.com/espeak-ng/espeak-ng/releases/tag/1.52.0
- eSpeak-NG upstream contributors: https://github.com/espeak-ng/espeak-ng/graphs/contributors
- eSpeak-NG Apache license file reviewed by the user: https://github.com/espeak-ng/espeak-ng/blob/1.52.0/COPYING.APACHE
- eSpeak-NG English rules source: https://github.com/espeak-ng/espeak-ng/blob/1.52.0/dictsource/en_rules
- KokoroG2P converter source at the pinned commit: https://github.com/buchwandler/kokorog2p/tree/6ebdc3a89d608964e4b1b1b9958fb43b4574f04b
- KokoroG2P Apache-2.0 license at the pinned commit: https://github.com/buchwandler/kokorog2p/blob/6ebdc3a89d608964e4b1b1b9958fb43b4574f04b/LICENSE
- CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/
- GNU Free Documentation License 1.3: https://www.gnu.org/licenses/fdl-1.3.html
- GNU GPL version 3: https://www.gnu.org/licenses/gpl-3.0.html
- Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0

## Quality and publication status

The corrected exact-stack quality packet is SHA-256 `6405af19287571b2b208d5332a228b1f4892da3207e421d37d1c8264460d34ee`. Its audio manifest is SHA-256 `14f8e2450a1dc09e5814c3c9e3afe123de5908aa847885eb7dbc5f2ddab70193`; all 253 rendered phoneme strings match the exact prepared-G2P outputs, and every corrected WAV hash was verified. The owner, `holgern`, approved all 253 corrected clips (listening) and approved pronunciation quality for the full packet including the 50 text-only regression cases. The prior listening decision on different audio did not transfer and was superseded by the corrected review. All four exact-artifact gates are recorded in `release-approvals-v2.json`.

The `unlived` exception remains an owner-confirmed lexical-token exception for standalone and sentence contexts. It does not override an exact baseline entry. The historical `data-2026.12.24` release remains immutable. No publication under the public ID is authorized until every final exact-artifact gate passes and the owner separately approves publication.
