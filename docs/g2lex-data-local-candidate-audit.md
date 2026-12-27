# Local candidate workflow audit

Task-0023, todo-0001. This is a read-only audit; it did not build, fetch, publish, or modify candidate/release assets.

## Installed eSpeak runtime

The active native runtime is `espeak-ng` 1.52.0 through provider `espeakng-loader`, runtime package 0.1.6, loader 0.2.4, platform `linux-x86_64`, with `native-trace` output and reported exact phoneme parity. Its stable identity fingerprint is `f02c6b66ed97c68ee706c4dd2fd2269b4c91dc289458e0a64b7200df2db90f1b`.

- Actual library SHA-256: `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`
- Actual data SHA-256: `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`
- Configured canonical library pin: `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815`
- Configured canonical data pin: `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`

Both actual hashes differ from the canonical pins. The installed engine version is compatible with the configured version alias, but that does not establish byte or behavioral equivalence. The stable identity records `upstream_revision: null` because the configured library hash does not match.

## Existing candidate and release boundaries

`build_noncanonical_candidate()` accepts only `en-us:gold-expanded`, writes to an explicitly supplied root with separate `assets/`, `manifests/`, and `reports/` directories, rejects overlap with canonical build directories, and refuses a nonempty destination. Candidate assets and manifests receive `artifact_class: noncanonical-runtime-candidate`; manifests also carry `canonical_publication: false` and `candidate_for`.

The current `EspeakBackend` candidate flag bypasses a mismatched library check but does not bypass a mismatched data check. Existing tests confirm that candidate library mismatch is recorded as unpinned and data mismatch still raises. Therefore the currently installed runtime cannot build a candidate yet. The candidate path already passes the candidate flag; making the data exception explicit in candidate mode is required while canonical mode retains both strict checks.

The candidate marker is written, but the inspected catalog/release validation paths do not currently inspect `artifact_class` or `canonical_publication`. Their normal data-version and canonical build-directory checks are useful but do not by themselves enforce a candidate marker. Todo-0006 must add and test a fail-closed rejection without changing the existing canonical input path.

At audit time, no candidate directory was present under `build/`; the todo-0002 follow-up below records the first candidate.

## Source and KittenTTS inputs

The locked registered source is `en-us:gold-expanded`, version `2026.09.09`, source size `864923648`, extracted SQLite SHA-256 `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`, and release asset SHA-256 `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`. The local LexHint source resolves and matches the upstream lock. The `en-us:gold-extended` text in `source.py` is a requested specification label only; it is not a registered asset ID.

The current canonical G2Lex asset, manifest, and matching transform report remain absent. Canonical source-only verification fails before pilot generation. The local candidate route must construct a new isolated candidate from the verified LexHint source and then verify the candidate's asset, manifest, report hash, transform configuration, source identity, actual runtime hashes, and candidate marker as one unit.

The installed `kittenml` 0.9.9 frontend package and all five locked frontend source files were already checked against `upstream.lock.json`. The requirements lock and notices hashes also match. No model or vocabulary assets are cached. Offline verification fails on the missing `build/kitten2/assets/pico/README.md`. The three locked model sets require 19,372,679 bytes total, including their locked vocabulary mappings. The filesystem reported 342 GB available at audit time.

The current pilot path reads only canonical `ASSET_DIR`, `MANIFEST_DIR`, and `REPORT_DIR`. It does not initialize eSpeak during pronunciation generation. A future explicit candidate-root option must not alter the default canonical path and must propagate candidate root, asset/manifest/report hashes, runtime identity, and `publication_authorized: false` in pilot reports.

## Evidence

- `check-0001`: active native runtime identity and stable fingerprint recorded.
- `check-0002`: registered LexHint source identity resolved and matched the lock.
- `check-0003`: canonical source-only verification stopped because the canonical build asset/manifest are missing.
- `check-0004`: offline KittenTTS asset verification stopped at the first missing pinned model file.
- `check-0005`: existing candidate runtime and output-isolation tests passed, including the current data-mismatch rejection.
- `check-0006`: exact locked KittenTTS model size and vocabulary mapping inventory recorded.
- `check-0007`: the focused existing candidate tests passed.

At audit time, no candidate build had been attempted. Across the audit and todo-0002 follow-up, no canonical pin was changed, no artifact was published, and task-0022 state was not modified.


## Todo-0002 candidate build follow-up

The explicit candidate mode now permits both actual eSpeak checksum mismatches while canonical mode still rejects them. A candidate was built at `build/candidates/task-0023-installed-espeak-reviewed-2026-12-26/` from the verified LexHint source.

- Asset SHA-256: `35bc414fdd1d492c56cad9877f08707cc15b2c42ccf36fbdf30596e5b206864b`
- Asset logical SHA-256: `690df1a4a9327e98be9c5a9553979900858c6c6ee689d684f30dd4f9f1587418`
- Transform report SHA-256: `c35dff6b47d71e9eba2bbc871f1e1a8d6738d114c288ebb541a973edc04fb344`
- Source SQLite SHA-256: `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`
- Runtime stable identity fingerprint: `f02c6b66ed97c68ee706c4dd2fd2269b4c91dc289458e0a64b7200df2db90f1b`
- Manifest and report both identify `noncanonical-runtime-candidate`; manifest and report set publication authorization false. Candidate review status is explicitly required, not inherited from the canonical configuration.
- The asset contains 771,120 entries. The transform report hash in the manifest, actual asset hash/size, logical hash, actual/expected runtime hashes and source identity were checked together.

An earlier candidate at `build/candidates/task-0023-installed-espeak-2026-12-26/` predates the candidate-specific review status and explicit `publication_authorized: false` field. It is superseded, must not be consumed by the pilot, and was left untouched rather than overwritten or deleted. Checks `check-0014` and `check-0016` record the final build and binding verification.


## Todo-0003 candidate source verification follow-up

Candidate mode is opt-in with `--candidate-root`. It verifies candidate markers, locked LexHint source identity, transform inputs, report hash and runtime identity, candidate asset byte/logical hashes and entry count. Candidate-derived pilot report and execution report both retain source lineage and remain publication-unauthorized. The canonical default was not redirected; without `--candidate-root`, source-only verification still stops because the canonical build is absent.

The first candidate-source scan exposed mixed-case keys such as `'Merica` in the unchanged G2Lex asset. The previous pilot scanner rejected those keys before normalization. It now groups raw UTF-8-ordered keys by the existing `normalize_key` operation while preserving every literal spelling for KittenTTS generation. The asset itself and its variants were not changed. The verified candidate has 771,120 raw keys and 592,767 normalized keys, with 178,353 normalized-key collisions. The source inventory digest is `62c57f1beb538e224d50d9f9e8a83cc88d092bb304ce7209a3141877b31cc10d`.

Checks `check-0026` and `check-0032` verify fixture and real candidate source bindings. `check-0033` confirms canonical default behavior. `check-0038` covers source and pilot lineage, tampering and no-eSpeak tests; `check-0039` is the focused Ruff pass. No model files were acquired and no real KittenTTS pilot was run in this checkpoint.


## Todo-0004 preparation follow-up

Added `verify_frontend_source()` to check the pinned Python version, `kittenml` version and five locked source files before asset acquisition or frontend use. One-time acquisition completed for the exact Pico, Nano and Mini model revisions. Offline verification passed for all three model sets, including config and vocabulary mapping hashes. The lock declares 19,372,679 model-file bytes total. Checks `check-0043` and `check-0044` cover verifier/offline tests; `check-0045` shows the pre-fetch missing-input failure after frontend checks; `check-0046` records the successful fetch; `check-0047` records successful offline verification. A real KittenTTS pilot has not yet been run.


## Todo-0005 pilot follow-up

Ran three offline 1,000-key pilots for v1 and v2 from the reviewed candidate. First and fresh-cache runs each had 1,144 misses/profile; the warm run had 1,144 hits/profile. All v1/v2 JSONL outputs were byte-identical across cold, warm and fresh-cache runs. Both profiles accepted 966 keys, rejected 34 and reported zero dropped symbols. Native token sequences were checked against profile vocabularies, and a temporary typed G2Lex pack/read verification was lossless for 966 accepted entries/profile. A second isolated candidate build in the locked project environment reproduced the candidate asset, manifest and report byte-for-byte. Detailed metrics and limitations are in `docs/g2lex-data-kitten2-local-candidate.md`.


## Todo-0006 publication-isolation follow-up

Candidate pilot output now requires a fresh, isolated directory and refuses canonical asset/manifest/report/catalog/release paths, the default canonical pilot output, and any existing output path. Catalog, prebuilt validation and release reject noncanonical-candidate manifest markers before catalog or release output. Tests cover preserved pre-existing output and candidate rejection. Canonical and candidate regressions are included in the final required suite.
