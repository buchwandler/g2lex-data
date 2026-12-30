# Candidate quality and listening packet, v2

The packet is `quality-sample-v2.json`. It is bound to the current task-0026 candidate hash recorded in the packet and the manifest and provenance hashes recorded in the packet. Its stable sampling policy is SHA-256 stratification because no licensed pinned frequency source is available. The sentence-context `unlived` correction is included, but the packet remains review material, not proof of quality.

## Review contents

- 200 distinct generated entries, with 50 selected in each short, medium, long, and orthographic/phonetic-risk stratum.
- 50 sentence contexts plus 3 required regression sentence prompts.
- 50 required regression and challenge cases, including baseline morphology, heteronyms, irregular forms, names, compounds, short tokens, and the `unlived` exception in standalone and sentence contexts.
- Raw eSpeak IPA, generated-layer values, expected runtime values and sources, selection digest, reviewer fields, audio fields, evidence and disposition for each sample.
- The dataset audit report carries 20 representative generated entries with raw IPA and the full unresolved conversion-failure counts.

## Audio and reviewer requirements

The intended profile is voice `af_heart`, model target `v1.0`, PyKokoro `0.10.16`, speed `1.0`. All 253 clips were rendered against the exact task-0026-v2 asset with KokoroG2P `0.9.21` and Lexphon `0.2.6`. Current bindings: asset `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`; provenance sidecar `e6a4811c5ac51b85ac869e79dd5ebfcbf52b15b3a04f532f515f39bb961c45b6`; packet `0178d52c45d506381ba80a4153ffcf066c8de02c302e28c709fa68fffdd7848d`; audio manifest `b3d0fb3a59c57952d30086fcf0df514bbfecef0428a4a55572c8c88e1112f597`; review CSV `1c4127ed52ab147b71e2f92130223d98e192ae45dad07344978f7b69d43852d1`.

## Model-facing audit findings

The full diagnostic report is `build/reports/en-us-gold-expanded-v2-model-facing-audit.json` (SHA-256 `ea0de288cce8393a174369c826e49885b8d9591aba8c1185e225a51c92b10129`). It binds the same asset and sidecar and covers all 577,732 generated spellings with KokoroG2P `0.9.21`, `phonemize_prepared(target_model="1.0", use_spacy=False)`, and the recorded source spelling. It reports 105,890 full outputs differing from the stored finalized value, 20,591 differing generated-entry hits, 164 model-invalid lexical-token outputs, 1 empty lexical token, 755 multi-token inputs, 10 empty full outputs, and 71 empty model-token-ID sequences. These are diagnostic counts, not quality dispositions.

In the 200-word audio sample, 40 outputs differ from normalized-key lookup. Two further comparisons (`Fluvia`, `Iain`) differ between the audit's expected output and the exact PyKokoro-rendered output. These discrepancies remain unresolved and require triage. Neither rendered audio nor this audit is an independent quality review. All quality and listening dispositions remain `not_reviewed`.

A human reviewer must listen to the exact rendered audio, compare model-facing and heard output, and complete dispositions and evidence for the 200 words, 50 sentence contexts and 3 regression sentences. Bind the listening decision to the candidate and audio-manifest hashes. Keep pronunciation-quality and listening outcomes as separate approvals. Do not copy approval state from `quality-sample-v1.json`; that file was only a sampling seed and its approval was not reused.

The full dataset audit is diagnostic evidence. It proves accounting, bindings and resolver reachability, not pronunciation quality, listening quality, licensing or release approval.
