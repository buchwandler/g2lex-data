# Candidate notice for `en-us:gold-expanded` contract v2

This notice records the intended licensing and attribution terms for the final candidate. It is not a legal opinion, a publication approval, or permission to distribute a candidate whose release gates have not passed.

## Candidate binding

- Data version: pending final deterministic build
- Generated-only asset: `g2lex-en-us-gold-expanded.g2lex`
- Asset SHA-256: pending final build
- Pronunciation provenance sidecar SHA-256: pending final build
- Manifest SHA-256: pending final build
- Contract: layered asset contract v2, `kokoro-v1`, minimum KokoroG2P version `0.9.21`
- Baseline: separate `en-us:gold`, 356,764 typed entries, logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`

## Source and transformations

The spelling inventory derives from the LexHint native English dictionary, schema 10, dataset `2026.09.09`. The source release asset SHA-256 is `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`; the extracted SQLite database SHA-256 is `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`. LexHint pronunciation values were not used to generate the candidate. The original LexHint `ATTRIBUTION.md` is retained unchanged.

Eligible missing spellings are generated with eSpeak-NG `1.52.0.1`, voice `en-us`, then converted with the pinned KokoroG2P US eSpeak converter. The converter package is KokoroG2P `0.9.17`, wheel SHA-256 `8f0352a3df400b32a83c63ffcc0e204fdb406195c785667f162907a26bc75189`. The host package is `espeak-ng-1.52.0.1-unstable-2025-09-09`. The runtime provenance records the engine and data-tree hashes. Its upstream source revision is not exposed by the runtime, so this notice does not claim a particular eSpeak source commit for the downstream package.

The candidate is generated-only. It does not contain a flattened copy of the gold baseline. The `en-us:gold` baseline remains unchanged and separately licensed under Apache-2.0.

## Attribution and licensing scope

At the project owner's direction, the generated dataset and applicable pronunciation provenance sidecar are offered under CC BY-SA 4.0 only to the extent rights subsist and the project is authorized to license them. Attribute English Wiktionary contributors, identify the LexHint release and the transformations above, and retain the upstream attribution file. This statement does not change upstream source rights or any software license. It does not warrant that every pronunciation string is independently copyrightable or that the project controls every right.

The LexHint source describes its English Wiktionary material as available under CC BY-SA 4.0 and GFDL terms. The eSpeak-NG project identifies its software as GPL-3.0-or-later, and the pinned upstream `dictsource/en_rules` file carries a GPL-3.0-or-later notice. The current build records the exact runtime data-tree SHA-256 in its manifest, but does not expose the upstream source revision or establish a distinct file-level license for every compiled English dictionary datum. No eSpeak-NG program, source dictionary, compiled dictionary data, or audio is included in the candidate. The eSpeak-NG output question is conditional: GPLv3 applies to output only when the output, given its content, constitutes a covered work. This notice makes no legal determination about that condition. The licensing review remains conditional and is not formal legal advice.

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
- eSpeak-NG English rules source at 1.52.0: https://github.com/espeak-ng/espeak-ng/blob/1.52.0/dictsource/en_rules
- eSpeak-NG license: https://github.com/espeak-ng/espeak-ng/blob/1.52.0/COPYING
- KokoroG2P converter source at the pinned commit: https://github.com/buchwandler/kokorog2p/tree/6ebdc3a89d608964e4b1b1b9958fb43b4574f04b
- KokoroG2P Apache-2.0 license at the pinned commit: https://github.com/buchwandler/kokorog2p/blob/6ebdc3a89d608964e4b1b1b9958fb43b4574f04b/LICENSE
- CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/
- GNU Free Documentation License 1.3: https://www.gnu.org/licenses/fdl-1.3.html
- GNU GPL version 3: https://www.gnu.org/licenses/gpl-3.0.html
- Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0

## Quality and publication status

The `unlived` exception remains an owner-confirmed lexical-token exception for standalone and sentence contexts. It does not override an exact baseline entry.

The owner reports that the 253 selected clips in audio manifest SHA-256 `69442e010ea3978f10d494c0c588e47f62674b10966176ee366d0f8e37d54f1f` were listened to and accepted by `@holgern`. This is a whole-packet statement, not a set of invented per-item listening dispositions or a dated review record. It applies only to that exact audio manifest. If regenerated audio differs, the changed material must be reviewed.

The user-supplied AI-assisted review by ChatGPT (GPT-6.2) is conditional pending the listed pronunciation investigations, complete model-facing validation, and corrected licensing attribution. It is not final exact-artifact approval or formal legal advice. Quality, listening, licensing, and owner-publication gates remain separate. The historical `data-2026.12.24` release remains immutable. No publication under the public ID is authorized until every final exact-artifact gate passes and the owner separately approves publication.
