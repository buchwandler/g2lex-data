# Candidate, approval and publication gates for contract v2

## Staged operation

A candidate build is not a public release. Build all configured artifacts from pinned inputs, assemble all shard outputs, verify canonical manifests, and run the complete v2 dataset audit. Candidate artifacts are retained for review; a candidate command must not update the public catalog or create an immutable release.

Run the workflow with `publish: false` to create the full candidate audit and review artifact without publishing. After quality, listening and licensing review, set the corresponding producer review statuses, rerun with the same data version, predecessor tag and consumer ref, and confirm the generated asset and sidecar hashes are unchanged. Update the final review packet, licensing record and hash bindings to that final manifest. Dispatch `publish: true` only with those same inputs and four complete approvals. Any changed data, voice output or dependency requires a new review cycle.
The release workflow's publication stage is gated before catalog creation and before any GitHub release or catalog push. With `from_build=True`, `validate_prebuilt_set` requires every configured asset, manifest and bound sidecar, validates data-version consistency and hashes, and rejects unexpected/missing shard outputs. Canonical identity is checked before packaging.

## Exact-build binding

`release-approvals-v2.json` binds all four decisions to one exact build. Its `artifact_binding` includes:

- generated asset SHA-256 and logical SHA-256;
- baseline logical SHA-256;
- manifest SHA-256;
- provenance sidecar SHA-256;
- full dataset audit report SHA-256;
- candidate notice SHA-256;
- candidate-specific licensing review SHA-256;
- deterministic quality packet SHA-256.

The release gate recomputes these hashes and verifies the packet, report, sidecar and notice refer to the same candidate. A rebuild, edited notice, changed sample packet, sidecar tampering or stale approval file fails closed. Refreshing a binding does not grant approval.

## Independent gates

These four records must be completed separately. A reviewer must supply a name, timestamp and evidence reference for each entry, and each entry is specific to the exact hashes above.

| Gate | Required status | Minimum evidence |
| --- | --- | --- |
| Candidate pronunciation quality | `quality_review_passed` | Dispositions for every sampled word, context and required regression case; review of listed exclusions and high-risk examples |
| Exact-artifact listening | `listening_review_passed` | The pinned review voice rendered; hash-bound audio and completed listening outcomes for 200 words, 50 sentence contexts and 3 regression sentences |
| Licensing and attribution | `publication_review_approved` | Independent review of the exact source inventory, attribution and notice, with the prior v1 decision treated only as context |
| Owner publication | `owner_publication_approved` | A separate owner decision after the other gates pass, for the exact build to be published |

`datasets.toml` and the manifest's quality/license statuses must also reflect their own review results. They are not substitutes for the hash-bound records. The owner-confirmed lexical-token `unlived` exception is separate and does not approve any generated entry. Generation success, a passing automated audit, or a historical approval is not a quality, listening, licensing or publication approval.

## Current task-0026 status

The task-0026-v1 candidate is `36d0f8eec05bde6e14f45d3d3ec963b6802d134f48883a52911de3ac6d6f2099`. Its review packet is `not_reviewed`; all 253 selected audio records rendered, but human listening remains `NOT RUN`. A separate `CD52` runtime rejection is unresolved. All four approval records are `NOT RUN`. Do not publish, update the public catalog, or describe the candidate as release-ready.
