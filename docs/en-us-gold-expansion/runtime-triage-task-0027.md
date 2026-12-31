# Runtime triage for task-0027

Captured on 2026-12-30 against candidate asset SHA-256 `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`. Diagnostic evidence only. No pronunciation, listening, licensing or publication gate is approved by this report.

## Compared paths

- Released consumer: Python 3.13.17, KokoroG2P 0.9.21, Lexphon 0.2.6 and PyKokoro 0.10.16.
- Compared baseline: exact `en-us:gold` from the 2026.12.24 public release.
- Compared candidate: task-0026-v2 installed in `/tmp/g2lex-review/lexphon-data-store`.
- Compared 236 unique spellings flagged for invalid or empty model-facing results, plus the 40 rows whose previous packet synthesis differed from normalized-key lookup.
- Prepared-text calls recorded resolved phonemes, final model validity, token phonemes and IDs. Exact PyKokoro synthesis was additionally checked for `CD52`, `Fluvia`, `Iain`, and `An'gaafaru` under the same voice, model, speed and CPU profile.

The original issue report partitions the 236 rows by direct candidate resolution as 150 generated-entry, 78 unresolved, 4 baseline-derivation and 4 runtime-special-case records. Issue-type counts overlap and are not counts of independent defects.

## Results

- Baseline and candidate prepared-text outputs are identical for 211 of 236 rows and differ for 25.
- Full-output model validity is true for both in 11 rows, false for both in 224, and changes from true on baseline to false on candidate for one row.
- Both sides have 10 empty full outputs and 71 empty model-ID sequences in this 236-row set. These are primarily punctuation or unusual orthographic inputs, not evidence that 81 ordinary words fail synthesis.
- The 40 prior sample outputs match the current released consumer's candidate prepared-text output against each packet's expected runtime phonemes. The two previous exact-audio disagreements are `Fluvia` and `Iain`; current exact PyKokoro synthesis with released KokoroG2P 0.9.21 produces `flˈuviə` and `ˈiən`, matching candidate expectations. Previous audio was rendered with local KokoroG2P `0.9.21.dev0`, so that audio is not bound to the released consumer stack and must be regenerated before final review.
- `CD52` synthesizes under both baseline and candidate to `sˌidˈi fˈɪfti tˈu` with no synthesis error in this profile. It remains a strict model-facing validity finding, but the prior label “runtime rejection” is not reproduced as a PyKokoro synthesis failure.
- `An'gaafaru` is the one confirmed valid-to-invalid regression: baseline produces `ˈæŋɡɑfˌɑɹɹu`; candidate produces `ɐnɡˈɑfɑɹɹˌu`, which fails the current model-validity check. Both synthesize, so this is not a hard renderer exception. It belongs to the apostrophe and orthography lookup cluster and needs a cause and disposition before release. Blindly excluding one generated key is not yet demonstrated to fix the runtime path.

## Required next work

1. Reconcile apostrophe and orthography cases as a shared runtime path. Identify whether the candidate entry is selected, blocked, or bypassed, then test a general fix or prove a candidate exclusion restores the baseline path. Do not patch the global converter for an individual spelling.
2. Separate nonlexical empty outputs and intentional multi-token inputs from genuine lexical failures. Obtain evidence for each remaining generated-entry disposition; do not infer quality from validator counts.
3. Rebuild the audit and candidate only after changes. Re-render the complete review set with released KokoroG2P 0.9.21 and bind new audio hashes. Prior audio outcomes do not transfer.

Detailed per-input phonemes, token metadata and IDs are in `/tmp/g2lex-review/task-0027-runtime-comparison.json`. Exact command results are Taskledger checks `check-0003` through `check-0007`.

## Follow-up: case-normalized generated lookup

The case cluster traced to generated-layer lookup using original-case spellings after stress was computed. The asset stores normalized lowercase keys. For `An'gaafaru`, the original candidate lookup missed `an'gaafaru`, fell through to a model-invalid provider output, and differed from baseline. A general consumer fix now lowercases only the generated lookup key after case-derived stress is retained. Baseline, exception and special-case precedence are unchanged.

- Before the fix, the regression test failed (`check-0009`). After the fix, `test_en_gold_expanded_layers.py` passed: 5 passed, 1 skipped (`check-0010`).
- Against the same 236-row set after the fix, 12 rows are model-valid on both sides, 208 remain invalid on both, and 16 change from baseline-invalid to candidate-valid. No row changes from baseline-valid to candidate-invalid. Ten empty full outputs and 71 empty model-ID sequences remain in the original flagged set (`check-0013`).
- Exact candidate synthesis now returns `An'gaafaru` `ˈæŋɡɑfˌɑɹɹu`, `Fluvia` `flˈuviə`, and `Iain` `ˈiən`, with baseline precedence for `walked` and the existing `unlived` exception preserved (`check-0011`, `check-0012`). `CD52` remains a successful multi-token synthesis, not a renderer exception.

The fix is currently only in the local KokoroG2P source checkout. Released KokoroG2P 0.9.21 still exhibits the old case behavior, so the final public v2 is not yet usable with an unmodified released consumer. A compatible consumer release is required before the new data can be called ready. The 236-row comparison uses the pre-fix audit issue set; the full post-fix model-facing audit timed out at ten minutes and was not refreshed. Run a bounded or optimized full audit before candidate freeze.

Exact PyKokoro synthesis was then run on all 236 flagged spellings under baseline and candidate profiles (`check-0014`). Both profiles rendered 165 inputs and failed on 71 with “frontend produced no model tokens”; all 71 are nonlexical punctuation, symbol, Braille or emoji inputs. There were no status transitions between baseline and candidate. Of the 165 rendered inputs, 116 phoneme outputs match and 49 differ. Those 49 differences need fresh pronunciation review. These results classify the empty-model-ID records as nonlexical no-token behavior, not missing pronunciations for ordinary words.

The 577,732-entry post-fix audit was subsequently run under the PyPI KokoroG2P 0.9.22 wheel; see the verification section below for reachability results and remaining disposition.


### Verification with the PyPI KokoroG2P 0.9.22 wheel

The published wheel downloaded from PyPI has SHA-256 `1cfc17e455b84cfb5afd1ee20a2c1c64705f88f9e900f5b283a673914a956fbe`. Under that installed wheel, all 236 flagged spellings were synthesized with both `gold` and `gold-expanded`: each rendered 165 and errored on 71 nonlexical no-token inputs. There were no status transitions and 49 phoneme differences between the two profiles. The 472 wheel outputs matched the prior development-consumer comparison exactly.

The full candidate audit under 0.9.22 examined 577,732 entries. All 577,732 decoded; 567,904 reached a valid final realization and 9,828 were unreachable, with zero decoder or final-realization invalid records. A second pass found that all 9,828 unreachable keys contain at least one code point outside the consumer's `LEXICON_ORDS`; 9,735 contain alphabetic characters. Common unsupported characters include period (2,281 keys), `é` (1,421), `æ` (1,282), `ș` (497), and `ö` (410). The zero-invalid count does not mean every asset key is reachable. These records are classified as consumer-inaccessible, but their inclusion still needs an explicit disposition before candidate freeze.


### Provenance classification of unreachable entries

The 9,828 consumer-inaccessible keys joined one-to-one with the candidate provenance sidecar (`e6a4811c5ac51b85ac869e79dd5ebfcbf52b15b3a04f532f515f39bb961c45b6`). Every row is `added_generated`, `eligible_generated`, `spelling_inventory_only`, and `lexhint` membership, with zero source pronunciations, no source-evidence categories, and `generated_not_attested` uncertainty. This identifies the rows as un-attested inventory-only generations, not existing lexical pronunciations. It does not decide whether to retain or filter them. The complete classification is in `/tmp/g2lex-review/task-0027-unreachable-provenance-pypi-0.9.22/unreachable.csv` (SHA-256 `532ef5ff52f712080d53f49a56297d6853b2be43cb98c48ea34fe220ecc750e1`), with summary `/tmp/g2lex-review/task-0027-unreachable-provenance-pypi-0.9.22/summary.json` (SHA-256 `b91786f2d665b27f0bde060c7a5e0afd0eab9c4c9bcfdebadc37b7bcdc8af165`).

### Fresh pronunciation review packet

Prepared 49 paired comparisons (98 WAV files) under the exact PyPI KokoroG2P 0.9.22 wheel, comparing `gold` first and `gold-expanded` second. Every rendered phoneme string matched the exact-wheel synthesis comparison. The manifest binds consumer wheel SHA-256 `1cfc17e455b84cfb5afd1ee20a2c1c64705f88f9e900f5b283a673914a956fbe`, candidate asset SHA-256 `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`, and the provenance sidecar above. Packet directory: `/tmp/g2lex-review/task-0027-pronunciation-review-pypi-0.9.22/`. `release-dispositions-task-0027.json` records the user's pronunciation approval for that older candidate. The historical manifest and CSV now present at that path hash to `93321d7e2fafbfe429183cc19f41b3a870aacc5d39a5f20d21c2be2dc68c558d` and `84fa03d37962f4b9be7b6bc5cbf9612ca8b081958863f709b32dc78825cb0ee5`, not the bound hashes `5661db1422acf31fcb4104ae1995713db9bdbd9e482923881d5dccee2471a490` and `cb002084df75abf4edfc8b32cc4aed2e76fad477651c945d4f6afb91d65f449d`; exact historical packet files are unavailable at their recorded hashes. The refreshed packet has identical phoneme outputs but different WAV hashes, so listening approval does not transfer.


### Final nonpublishing candidate built with KokoroG2P 0.9.22

The candidate was rebuilt with `minimum_consumer_version = 0.9.22` using `g2lex-data build-candidate`; its manifest keeps `canonical_publication: false` and `publication_authorized: false`. Exact artifacts: asset SHA-256 `812939ef6b3305cc33843c4353e15314c29627da1a798597d1f7de72bc4ccbda`, manifest `f0964a3e7546fa5b627ad8e35b1c4e66372d09eb5ff3c9374001f8ee8899f085`, and provenance sidecar `1af5d9c3154303df08fcb91fa71e404061fc73522e2bf002d4aa9a09b749b908`. The logical asset hash remains `625ac27624ec153ba98cf9a3d431e178c4d7738dc51e0b14b7030e04c321d5e1`; the `en-us:gold` baseline logical hash remains `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`.

The full dataset audit is `build/release-review/task-0027-final-0.9.22/candidate/reports/en-us-gold-expanded-v2-dataset-audit.json` (SHA-256 `5f94f00345af954a5d9fe0cffbc7238d7715ad70e5dc79ed54f26015a9a1fd58`). The exact-wheel model-facing audit is `build/release-review/task-0027-final-0.9.22/reports/model-validity.json` (SHA-256 `da3b13bec2738d24a8059cbce074b27ff99a3193e798712308639b51ef85f5f9`): 577,732 decoded, 567,904 valid final realizations, 9,828 unreachable entries, zero invalid records. The user accepted the unreachable entries as non-blocking.

The full quality packet is `build/release-review/task-0027-final-0.9.22/candidate/reports/quality-sample-v2.json` (SHA-256 `7814859d790f9f46dc2aaf193adf2e12d81e4deeece9e94316e20a85b7f2fd62`). Fresh exact-wheel audio covers 200 words, 50 contexts, and 3 regression prompts; all 253 rendered. Its audio manifest is `build/release-review/task-0027-final-0.9.22/full-quality-review/audio-manifest-task-0026-v2.json` (SHA-256 `714d1d36eed27d5ad84e963301281bf5c2dcb79232d84cbde84affef70f7e44b`) and review CSV is alongside it (SHA-256 `1067fce35b62ac32044f10992ac31cf076ee26dc02b2cfe6454da01797a242ed`). Review fields remain pending. A fresh 49-change pair packet is also bound to this asset: manifest SHA-256 `878ec7697d53de75da6c3b6d64026fd133b3ae4beb873f556ef95c78a264fd92`, CSV SHA-256 `f3cbf167c5d55d3d6be055d7735104aea7292bff9500eb2aab21860b80d06897`.


### Consumer integration verification

The full `g2lex-data` producer suite passes after installing its declared optional `phonetic` test dependency. Against the exact PyPI KokoroG2P 0.9.22 wheel and the isolated final candidate store, the release-specific consumer tests pass: 6 passed, 1 skipped. The exact-wheel exhaustive model-facing audit and all 253 synthesis renders also pass as recorded above.

A broad all-language KokoroG2P suite attempt was not a valid exact-wheel run: pytest's source-root configuration loaded the checkout's `0.9.18.dev0` package rather than the 0.9.22 wheel, and the isolated store lacked unrelated German lexicons and optional spaCy/backend assets. That attempt reported 101 failures and 41 errors. No claim is made that the all-language suite passed. The isolated release-specific tests and full candidate-facing audit are the applicable evidence for this data release.

## Corrected exact-stack audio review

The prior 253-item audio manifest (`714d1d36eed27d5ad84e963301281bf5c2dcb79232d84cbde84affef70f7e44b`) contained 11 synthesis phoneme outputs that did not match the exact prepared-G2P outputs. Re-rendered all 253 items with PyKokoro 0.10.16, KokoroG2P 0.9.22, Lexphon 0.2.6, the canonical candidate, and the pinned voice/model profile. All 253 corrected synthesis outputs match the expected prepared-G2P outputs, and every WAV hash was verified. All 253 corrected WAV hashes differ from the previously reviewed packet, so the prior listening disposition does not transfer. The corrected audio manifest is `a84ce7a90c6e1db60fa85492e567fd817277bb17a239dfde920d7729a09dc98e`; current quality and listening review are pending.
