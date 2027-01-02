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

## Approval schema 2: semantic content and packaging separated

The existing schema-1 record was migrated explicitly to schema-2 without changing any review, reviewer, timestamp or evidence text. Legacy schema-1 records remain supported only under their original exact-build semantics; they are never silently reinterpreted as semantic approvals.

Schema-2 records (`schema_version: 2`, `schema_id: g2lex-data.en-us-gold-expanded.release-approval.v2`) separate:

- **Semantic content approval** in `semantic_binding`: logical pronunciation content, exact baseline logical identity, pinned transformation configuration, canonical provenance sidecar content, normalized source/licensing evidence, reviewed pronunciation evidence, reviewed listening/audio evidence and canonical audit accounting.
- **Exact release packaging integrity** verified by candidate inventories, manifests, sidecars, binary hashes and release staging.

A release-version or packaging-only rebuild with identical semantic content keeps the human review evidence valid. Any changed pronunciation, baseline, transformation input, provenance record, license/attribution evidence, reviewed audio hash or audit accounting invalidates the matching semantic binding and requires explicit review. Migration is available through `g2lex-data migrate-approvals`; it preserves the original review records and records the legacy binding for auditability.

## Candidate inventory and publication separation

Candidate generation uploads the complete merged `build/` tree, required audit/review artifacts, `LICENSE` and documentation together with a deterministic `candidate-inventory.json`. The inventory binds every file SHA-256 and size to the source commit, data version, pinned consumer commit and workflow run ID, and candidate artifacts are retained for 30 days. Publication accepts an explicit candidate run ID and data version, downloads that exact run's artifact, verifies inventory, manifests, sidecars and approvals, and invokes `g2lex-data release --data-version VERSION --from-build`. Publication never reruns eSpeak generation and never regenerates or overwrites the reviewed audit report. The immutable GitHub release is created only after all checks pass, and the catalog is committed only after the release succeeds.
