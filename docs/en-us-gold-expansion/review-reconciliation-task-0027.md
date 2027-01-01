# Task-0027 final-candidate review reconciliation

## Canonical candidate

The status-bearing canonical candidate is `task-0027-v2`:

- Asset SHA-256: `6693522bc11beb0054e8ed417987397a2e46ccda53c39bea6e58b2d519967cff`
- Logical asset SHA-256: `625ac27624ec153ba98cf9a3d431e178c4d7738dc51e0b14b7030e04c321d5e1`
- Manifest SHA-256: `8a167e3077e35cdc1f1bcd7781ffa712da6b1a44eba50d506a496298a27a62ce`
- Provenance sidecar SHA-256: `a3261a11f536e012646b3b8035330a32eb1f92c993bd181f0c885f41db6517fc`
- Dataset audit SHA-256: `50b5cc2268e1d7afdc5d3753acda2c1cc17fe9f8c659a67474bf1a23eb9001d5`

The user's earlier review and finalization statement were recorded against the earlier noncanonical asset `812939ef6b3305cc33843c4353e15314c29627da1a798597d1f7de72bc4ccbda`, manifest `f0964a3e7546fa5b627ad8e35b1c4e66372d09eb5ff3c9374001f8ee8899f085`, and sidecar `1af5d9c3154303df08fcb91fa71e404061fc73522e2bf002d4aa9a09b749b908`. The canonical candidate has the same logical asset hash, but exact-hash release records must bind the canonical files.

## Corrected audio evidence

The prior 253-item audio manifest SHA-256 `714d1d36eed27d5ad84e963301281bf5c2dcb79232d84cbde84affef70f7e44b` was superseded after exact-stack validation found 11 synthesis phoneme outputs that differed from prepared-G2P expectations. The corrected render uses PyKokoro 0.10.16, KokoroG2P 0.9.22, Lexphon 0.2.6, the canonical candidate, and the pinned `af_heart` v1.0 fp32 CPU profile.

The corrected audio manifest is SHA-256 `a84ce7a90c6e1db60fa85492e567fd817277bb17a239dfde920d7729a09dc98e`; the corrected quality packet is SHA-256 `4e78e91afa4e93449a73088e805b3bdb9fe0f3f81879a1e49c5c9c2608b1bd5e`. All 253 model-facing phoneme outputs match the expected prepared-G2P outputs, and all 253 WAV hashes were verified. Every corrected WAV hash differs from the previously reviewed packet.

On 2026-12-31, the owner, `holgern`, explicitly approved all 253 corrected clips. The completed worksheet is SHA-256 `5c0d060d802432a5f95b3b351285266d65675e28e3c41a363de8bb71cc1cf9f5`; the bound listening disposition is in `listening-dispositions-task-0027-corrected-audio.json`. Listening is approved for the exact corrected audio. The quality packet remains `not_reviewed` because the 50 required text-only regression-case rows still need explicit quality disposition.

The earlier packet and rebind attempt are retained under `build/release-review/task-0027-final-0.9.22/canonical/reports/` as invalidated historical evidence, not release approvals.

## Separate gates and PR readiness

- Pronunciation quality: passed. Owner `holgern` approved the full packet including the 50 text-only regression cases, bound to packet SHA-256 `6405af19287571b2b208d5332a228b1f4892da3207e421d37d1c8264460d34ee`.
- Listening: passed for all 253 corrected clips, reviewed by `holgern` and bound to the exact render manifest and WAV hashes.
- Licensing: the owner reviewed the eSpeak-NG 1.52.0 Apache license file and approved use for the recorded runtime identity. `licensing-attribution-review-v2.md` binds that disposition to the current canonical candidate while retaining the source-revision limitation.
- Owner publication: passed. Owner `holgern` directed finalization for release under GitHub handle `holgern`. All four gates are bound to the current candidate in `release-approvals-v2.json`.

The release gate now passes against the current candidate with all four exact-artifact approvals bound to the final hashes. The release-specific producer tests (24 passed) and the full producer suite (all green) pass, and the exact-wheel KokoroG2P release-specific consumer tests pass (6 passed, 1 skipped). The release is ready to merge. `en-us:gold` remains unchanged, and the historical `data-2026.12.24` release remains immutable. The remaining step after merge is the public-catalog publication and its clean-install and v1-upgrade verification.

## eSpeak provenance limitation

The runtime identity remains engine 1.52.0, runtime package 0.1.6, loader 0.2.4, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, and data SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`. The final transform report has null `source_revision` and `upstream_revision`. The user's tag review is retained as an owner provenance attestation, not as proof that the installed binary and data tree were built from that tag.
