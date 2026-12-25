# KittenTTS 2 reference data notices

This notice records the third-party terms found for the pinned frontend and G2P inputs. It does not approve publication of generated lexicons.

## KittenML and model repositories

The reference frontend is pinned to KittenML/KittenTTS commit `7dbd28f8d5183a2c1657675977813c91fb6d2c0c`. The Pico, Nano, and Mini model cards at the revisions in `upstream.lock.json` declare Apache-2.0 for the models, voice packs, and bundled G2P files. The pinned upstream `LICENSE` is Apache-2.0, SHA-256 `787aa312b93eee80b636f35652469df29efdb7582239d6a9c088467555a3c7fd`. A release that includes covered material must carry the applicable license text and notices.

## CMUdict-derived pronunciation data

The pinned English frontend describes `g2p/cmu_misaki_us.json` as converted from CMUdict. Preserve this CMUdict notice with any distribution of that data or covered derivatives:

Copyright (C) 1993-2015 Carnegie Mellon University. All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer. The contents of this file are deemed to be source code.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

This work was supported in part by funding from the Defense Advanced Research Projects Agency, the Office of Naval Research and the National Science Foundation of the United States of America, and by member companies of the Carnegie Mellon Sphinx Speech Consortium. We acknowledge the contributions of many volunteers to the expansion and improvement of this dictionary.

THIS SOFTWARE IS PROVIDED BY CARNEGIE MELLON UNIVERSITY ``AS IS'' AND ANY EXPRESSED OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL CARNEGIE MELLON UNIVERSITY NOR ITS EMPLOYEES BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

The source notice is `cmusphinx/cmudict` commit `74790861f652b15e4ac49015a90074ad62a27690`, file `LICENSE`, SHA-256 `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a`.

## Generated lexicon publication gate

The pinned model cards do not separately state terms for generated phoneme lexicons. Review the source inventory, model and frontend terms, the CMUdict notice, and generated-output terms before distributing generated lexicons. The current lock marks publication as unauthorized pending that review.


## Registered gold-expanded spelling inventory

The supplied specification calls the inventory `en-us:gold-extended`, but the registry contains `en-us:gold-expanded`. Generation reads the canonical built G2Lex keys from `en-us:gold-expanded` and ignores the existing pronunciation values. Its transform combines the existing `en-us:gold` inventory with the pinned LexHint source.

The registered LexHint input is the English native dictionary, schema 10, dataset `2026.09.09`, release `data-en-native-2026.09.09`. The source asset SHA-256 is `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`; the extracted SQLite SHA-256 is `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`. Attribution: English Wiktionary contributors; LexHint native English dictionary; Wiktextract/Kaikki extraction and transformation; normalized keys, selected source variants, Kokoro IPA conversion, partial-word variant exclusion, retained conversion failures, and generated eSpeak-NG supplements. The registry records CC-BY-SA-4.0 for the Wiktionary-derived compilation: <https://creativecommons.org/licenses/by-sa/4.0/>.

The source registry also attributes retained KokoroG2P 0.9.17 source at commit `6ebdc3a89d608964e4b1b1b9958fb43b4574f04b` under Apache-2.0 and generated pronunciations to eSpeak-NG 1.52.0.1. The native KittenTTS lexicons remain unpublished until the source, frontend, model, and generated-output terms have been reviewed together.
