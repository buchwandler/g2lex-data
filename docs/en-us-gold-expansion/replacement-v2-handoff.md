# Task-0025 replacement v2 handoff

**Status: candidate only, not release-ready.** The exact-artifact gate rejects publication because pronunciation quality, listening, licensing and owner-publication approvals are all pending.

## Repositories and pins

- Producer worktree: `g2lex-data-task-0025`, branch `task-0025-gold-expanded-v2`, HEAD `1b5b4a1232cbd8e3de20af9fdf27ea490bc12c2e`.
- Consumer worktree: `kokorog2p-task-0025`, branch `task-0025-gold-expanded-v2`, HEAD `4b0a579ee981adfcbfb337468727ef8556f75daa`.
- The original checkouts and task-0024 lock were not changed.
- Candidate data version: `task-0025-v2`. LexHint is pinned to 0.4.8 and dataset `2026.09.09`. The generation record pins eSpeak-NG 1.52.0.1, voice `en-us`, and KokoroG2P 0.9.17 converter wheel SHA-256 `8f0352a3df400b32a83c63ffcc0e204fdb406195c785667f162907a26bc75189`. Platform library and data hashes are provenance, not cross-platform equality gates.
- The layered contract requires consumer version `0.9.20`. The current consumer worktree identifies as `v0.9.19-dirty`; the paired consumer release must reach at least 0.9.20.

## Reproducibility and audit

The producer build was run twice with the same command and pins. Both runs completed successfully (`check-0081`, `check-0083`). `check-0100` verifies the second build and audit outputs against the first-run fingerprints.

```text
.venv/bin/python -m g2lex_data.cli build --id en-us:gold-expanded --data-version task-0025-v2
```

The audited predecessor is the immutable `data-2026.12.24` asset, SHA-256 `ab55d6f587f1dae6291ca20bdc2cf68aa6533d886651b67842d1f8982171ea62`, preserved locally at `build/previous/g2lex-en-us-gold-expanded-2026.12.24.g2lex`.

| Artifact | SHA-256 |
| --- | --- |
| Candidate asset | `40da7353bc4a8909558ea703a9c0f04b77ed5e1a8f4fdd9dffdeb670cba3a827` |
| Candidate logical contents | `270fb8a1d4aa447c8e9b9778664e290de23a1498c0b89106f9ba3f033bbefb31` |
| Provenance sidecar | `f8f2e9f40bf2666fb0ca005bd21599d0a5688a0ab6ee7fd03b7aed6130da7956` |
| Manifest | `e3d19a9e7cd2ceb3e287c2156522fff35aaf45e1dcf9e4d7151e4658b55a54c5` |
| Transform report | `c77c7ac55a09cd8ce8bb34765982c4204ad603f8d0d05b81e6ed9c47f7a3bbc0` |
| Dataset audit | `fdf46ed6aee773a1e0ad217d4d76b2c9a21e1f0e06be26cba8f655ab2855bafd` |
| Quality packet | `bde520c4660aa6a4112254bc1299b54e9860373c6fa20a4e9c901b799109ea44` |
| Candidate notice | `d44a6bba27b412e07aaef90e9c755a20a634f585412f8a3da923a52bcc701ed8` |
| Candidate licensing review record | `7a2bbb5ccc239102f565e409104c8237b2abaf7fb00fdb915b3da5aec0dbfda4` |
| Pending approvals record | `162fe34f8d20bc8147abbbf328c6e0ace5bcdf01e15246944946f8220b76c18f` |

The audit compared all 356,764 typed baseline entries with zero mismatches. It accounted for 1,491,927 source rows and 1,196,264 eligible new keys: 780,902 generated successes, 415,361 conversion failures and one review exclusion. Against the predecessor, it reports 534,694 additions, 149,069 removals, 99,652 changes and 324,967 unchanged keys. The gold baseline logical SHA-256 is `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`.

The packet contains 200 deterministic samples, 50 sentence contexts, three regression sentence prompts, and 50 challenge/regression cases. These are review targets, not quality evidence. The audit was rerun against the preserved predecessor (`check-0099`). Candidate build and prebuilt validation passed (`check-0101`, `check-0102`).

## Verification results

- Producer Ruff passed over the full worktree (`check-0104`).
- Producer full pytest has two failures because the optional `phonodist` package is absent (`check-0095`). All remaining tests passed when those two tests were deselected (`check-0105`).
- Consumer Ruff passed over the full worktree (`check-0087`).
- Consumer layered, release and external-runtime tests passed 10 tests with one skip when pointed at the real candidate (`check-0085`). The packed candidate lookup test passed; it stubs the consumer package version to 0.9.20 because the current source checkout is still v0.9.19. Historical installed v1 rejection also passed.
- The full consumer suite was run against the locally installed combined v1 asset (data version 2026.12.20) and failed (`check-0091`). The v2 consumer intentionally rejects that combined asset; the local environment also lacks optional spaCy, Goruut and Korean dependencies, and the reference-benchmark child process fails. The consumer workflow now runs focused contract and legacy-rejection tests, detects the installed contract, and reports the full suite as NOT RUN while only v1 is public. Full-suite and quick-reference jobs run once the paired v2 data is installed. Actionlint passed for both workflows (`check-0093`).
- The current exact candidate binding is fresh, and the publication gate blocks all four pending decisions (`check-0103`). No public catalog or release was changed.

## Gate-by-gate status

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Typed gold baseline preservation and candidate accounting | PASS | Audit report and exact hashes above. |
| Pinned two-build reproducibility | PASS | Candidate asset, sidecar, manifest, transform report, audit and packet fingerprints match. |
| Consumer contract and candidate lookup | PASS for source integration | Actual candidate lookup passed with the expected 0.9.20 test version. The current v0.9.19 checkout is not yet a releasable consumer for this asset. |
| Historical release preservation | PASS | `data-2026.12.24` is unchanged and rejected by the v2 consumer. |
| Pronunciation quality review | NOT RUN | Packet is `not_reviewed`; no reviewer dispositions exist. |
| Listening | NOT RUN | No candidate WAVs were rendered and no human listening evidence exists. Baseline WAVs remain documented in `replacement-v2-baseline.md` and `/tmp/task-0025-baseline/manifest.json`; they are not candidate approval. PyKokoro 0.10.16 and the v1.0 `af_heart` voice are locally available, but no compatible released 0.9.20 consumer runtime or reviewer is available. |
| Independent licensing review | NOT RUN | The candidate-specific review document is a pending record, not an independent approval. |
| Owner publication approval | NOT RUN | No owner decision is recorded. |
| Publication | BLOCKED | Exact-artifact gate returns `pronunciation_quality, listening, licensing, owner_publication`; no catalog mutation or release is permitted. |

## Next actions

1. Complete independent pronunciation and listening review against the final candidate packet and exact asset hashes. Record audio paths and hashes only after rendering with the paired supported consumer runtime.
2. Obtain an independent licensing review against the final asset, sidecar, notice, source attribution and provenance.
3. Set producer review statuses only after those approvals. Rebuild with the same data version, predecessor and consumer ref, rerun the audit, verify asset and sidecar hashes are unchanged, then update the final manifest, packet and approval bindings.
4. Release KokoroG2P 0.9.20 or newer with the layered consumer, install the paired v2 asset under the existing public ID, run the full consumer suite, and dispatch publication only after the separate owner approval is recorded.

The candidate is not release-ready until every pending gate is independently completed against the final exact artifact.
