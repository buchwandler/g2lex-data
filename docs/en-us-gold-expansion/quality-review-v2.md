# Candidate quality and listening packet, v2

The current review packet is `quality-sample-v2.json`, bound to the canonical `task-0027-v2` candidate. It is review material, not proof of quality or release approval. Its sample was selected with the deterministic SHA-256 stratification policy because no licensed pinned frequency source is available.

## Candidate binding

- Asset SHA-256: `6693522bc11beb0054e8ed417987397a2e46ccda1a798597d1f7de72bc4ccbda`
- Manifest SHA-256: `e149bff49f6c1c3578f1b348e9adf03f599855476257cb51cba1645696812754`
- Provenance sidecar SHA-256: `a3261a11f536e012646b3b8035330a32eb1f92c993bd181f0c885f41db6517fc`
- Quality packet SHA-256: `4e78e91afa4e93449a73088e805b3bdb9fe0f3f81879a1e49c5c9c2608b1bd5e`
- Dataset audit SHA-256: `50b5cc2268e1d7afdc5d3753acda2c1cc17fe9f8c659a67474bf1a23eb9001d5`

## Review contents

- 200 distinct generated entries, with 50 selected in each short, medium, long, and orthographic/phonetic-risk stratum.
- 50 sentence contexts plus 3 regression sentence prompts.
- 50 required regression and challenge cases, including baseline morphology, heteronyms, irregular forms, names, compounds, short tokens, and the `unlived` exception in standalone and sentence contexts.
- Raw eSpeak IPA, generated-layer values, expected runtime values and sources, selection digest, reviewer fields, audio fields, evidence, and disposition fields.

## Corrected audio and reviewer requirements

The corrected audio manifest is SHA-256 `a84ce7a90c6e1db60fa85492e567fd817277bb17a239dfde920d7729a09dc98e`; the per-item worksheet `audio-review.csv` is SHA-256 `5c0d060d802432a5f95b3b351285266d65675e28e3c41a363de8bb71cc1cf9f5`. The 253 clips were rendered with PyKokoro 0.10.16, KokoroG2P 0.9.22, Lexphon 0.2.6, voice `af_heart`, model v1.0 fp32, CPU, speed 1.0, and random seed 0. All 253 model-facing phoneme strings match the exact prepared-G2P outputs, and every WAV hash was verified.

The preceding 253-item packet had 11 synthesis-output mismatches against exact prepared-G2P expectations. All 253 corrected WAV hashes differ from the previously reviewed audio, so the prior listening decision did not transfer. The owner, `holgern`, then approved all 253 corrected clips (listening) and approved pronunciation quality for the full packet including the 50 text-only regression cases. Both decisions are recorded in `listening-dispositions-task-0027-corrected-audio.json` and `release-approvals-v2.json`. The quality packet is `reviewed`.

Pronunciation-quality and listening are separate approvals and both are recorded in `release-approvals-v2.json` against the exact final hashes. No approval was copied from `quality-sample-v1.json`; that file was only a sampling seed.

## Audit and release status

The full dataset audit is diagnostic evidence. It records complete accounting across 577,732 decoded entries, 567,904 valid final realizations, 9,828 unreachable entries accepted as non-blocking by the owner, and zero invalid reachable records. It proves accounting and bindings, not pronunciation quality, listening quality, licensing, or release approval.

All four exact-artifact gates pass and are recorded in `release-approvals-v2.json`, bound to the current candidate. The release gate verifies the final hashes. Licensing has a separate owner-reviewed runtime disposition, bound in `licensing-attribution-review-v2.md`, retaining the source-revision limitation. The release is ready to merge; publication of the public ID and its clean-install and v1-upgrade verification remain the final release step.
