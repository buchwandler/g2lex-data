# Candidate quality and listening packet, v2

The packet is `quality-sample-v2.json`. It is bound to the task-0025 generated asset SHA-256 `40da7353bc4a8909558ea703a9c0f04b77ed5e1a8f4fdd9dffdeb670cba3a827` and the manifest and provenance hashes recorded in the packet. Its stable sampling policy is SHA-256 stratification because no licensed pinned frequency source is available.

## Review contents

- 200 distinct generated entries, with 50 selected in each short, medium, long, and orthographic/phonetic-risk stratum.
- 50 sentence contexts plus 3 required regression sentence prompts.
- 50 required regression and challenge cases, including baseline morphology, heteronyms, irregular forms, names, compounds, short tokens and the standalone-only `unlived` exception.
- Raw eSpeak IPA, generated-layer values, expected runtime values and sources, selection digest, reviewer fields, audio fields, evidence and disposition for each sample.
- The dataset audit report carries 20 representative generated entries with raw IPA and the full unresolved conversion-failure counts.

## Audio and reviewer requirements

The intended profile is voice `af_heart`, model target `v1.0`, PyKokoro `0.10.16`, speed `1.0`. It was not rendered for this packet. The current review and approval states are `not_reviewed`, `planned_not_rendered` and `NOT RUN`.

A future reviewer must render the exact candidate's 200 word samples, 50 sentence contexts and 3 regression sentences, record every audio path and SHA-256, compare model-facing output and listening output, and complete dispositions and evidence. Keep candidate pronunciation quality and listening outcomes as separate approvals. Do not copy approval state from `quality-sample-v1.json`; that file was only a sampling seed and its approval was not reused.

The full dataset audit is diagnostic evidence. It proves accounting, bindings and resolver reachability, not pronunciation quality, listening quality, licensing or release approval.
