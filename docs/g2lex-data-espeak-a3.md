# eSpeak stable identity audit (A3)

## Identity contract

`EspeakIdentity.to_dict()` remains unchanged as the legacy serialization. Existing manifests and provenance can continue to read its flat fields, including absolute paths and expected checksum settings. New eSpeak generator records add `stable_identity`, `stable_identity_sha256`, and `execution_diagnostics` instead of changing that legacy mapping.

The stable identity schema is version 1. Its fingerprint is SHA-256 over UTF-8 JSON serialized with sorted keys, no insignificant whitespace, and `ensure_ascii=False`. It includes the actual library and data hashes, engine version, a revision only when the configured library hash matches the actual library hash, native/output API fields, and runtime/loader package versions. Expected checksum settings and paths are excluded because they are policy and location, not the bytes actually loaded.

Provider and platform remain in the stable identity because this checkout has no controlled cross-provider or cross-platform evidence proving they are behaviorally irrelevant. They are also repeated in execution diagnostics. This is intentionally conservative and can be revisited only with evidence.

`execution_diagnostics` includes resolved library/data paths and the expected checksum settings. The legacy `runtime_identity` and flat path fields remain present for compatibility. Consequently, legacy report and manifest hashes that cover those fields remain execution-location-sensitive. Consumers that need engine equivalence must use the new stable fingerprint, not a report hash.

The release-shard validator verifies the stable payload fingerprint and its legacy field aliases, then compares stable fingerprints across new-format shards. For pre-existing manifests without the additive fields it retains the prior version/revision/library/data tuple check. Mixing old and new identity forms across shards fails closed.

## Behavioral corpus evidence

`tests/data/espeak-observed-golden.json` records an eight-word IPA/IPA3 observation, with the corpus hash separate from the byte identity. Its runtime library SHA-256 is `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`; its data SHA-256 is `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`; the canonical JSON corpus SHA-256 is `bc1f0cf7d23d88f6c8ae059e93c0e2d3108098a70bb4964e99355854b179e762`.

This observation is explicitly noncanonical. The configured `en-us:gold-expanded` pins are library `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815` and data `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`. The observed bytes do not match those pins. The golden test runs only when the full stable identity matches the recorded observation; this corpus is not a canonical release oracle and does not replace either checksum gate.

## Verification

- Relocated identical fake library/data inputs produce the same stable identity and fingerprint while diagnostics differ.
- Independently changed library and data bytes each change the stable fingerprint.
- Existing `to_dict()` output remains available, and paired transform metadata contains both the additive stable identity and diagnostics.
- Shard consistency tests cover stable matching, mixed identity, and a tampered stable fingerprint; legacy tuple validation remains covered.
- The observed behavioral corpus is checked separately from engine byte checksums.

No production asset, catalog, release, or configured canonical checksum was changed by A3.
