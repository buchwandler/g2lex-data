# Task-0026 sentence-context exception handoff

**Status: candidate only, not release-ready.** The owner-authorized `unlived` exception now applies to one lexical token in standalone and sentence contexts, without overriding an exact `en-us:gold` baseline entry. Pronunciation-quality, listening, licensing, and owner-publication approvals remain pending. A separate `CD52` model-validity rejection also remains unresolved.

## Repositories and pins

- Producer worktree: `g2lex-data-task-0025`, branch `task-0025-gold-expanded-v2`, HEAD `be8e39f`, with task-0026 changes local and uncommitted.
- Consumer worktree: `kokorog2p-task-0025`, branch `task-0025-gold-expanded-v2`, HEAD `a5809a9`, with task-0026 changes local and uncommitted.
- Original checkouts and task-0024's expired lock were not changed. The public catalog was not changed.
- Candidate data version: `task-0026-v1`. LexHint is pinned to 0.4.8 and dataset `2026.09.09`; eSpeak-NG is pinned to 1.52.0.1, voice `en-us`; generation uses the KokoroG2P 0.9.17 converter wheel SHA-256 `8f0352a3df400b32a83c63ffcc0e204fdb406195c785667f162907a26bc75189`.
- The outer Lexphon release manifest remains contract v1; the packed G2Lex asset contains layered contract v2. The layered candidate requires released KokoroG2P `0.9.21+`. Runtime checks used the local consumer source checkout reporting `0.9.21.dev0`, paired with PyKokoro 0.10.16 and Lexphon 0.2.6. A released 0.9.21 consumer is still required for publication.

## Candidate and audit
Two candidate builds produced identical asset, sidecar, manifest, and transform-report hashes (`check-0072`). The full dataset audit and quality packet were regenerated twice and matched exactly (`check-0091`).
The audit compares 356,764 typed baseline entries with zero mismatches. Against the immutable `data-2026.12.24` predecessor, accounting is 534,694 additions, 149,069 removals, 99,652 changes, and 324,967 unchanged entries.

| Artifact | SHA-256 |
| --- | --- |
| Candidate asset | `36d0f8eec05bde6e14f45d3d3ec963b6802d134f48883a52911de3ac6d6f2099` |
| Candidate logical contents | `270fb8a1d4aa447c8e9b9778664e290de23a1498c0b89106f9ba3f033bbefb31` |
| Provenance sidecar | `bcf414f1d4c59b4816d779d221b8c1a56622551680aecb0363c3a4bf5b696a40` |
| Manifest | `11240113ff7fd6597593cef677f4de70b6e2d3137fedba57644b3c82e1a988cf` |
| Transform report | `34a286771ea7b9aa0734e232f9e684bda97fc6747aba5120fa4ea5cea8897b84` |
| Dataset audit | `a7c79950b265ed73c85a062af5b037313da646fbc72a9cd8d735f90684faa8de` |
| Quality packet | `ca0caca4d98ed7d4a1fba19b66153ebd815ba65c344f2c5224c7da2ccfaf2b74` |
| Candidate notice | `8c757753327b405a72a9b8035f70f7d60a2eab1fe15a17c278e8a1f676523919` |
| Candidate licensing review record | `b20f555da9b85f06adfdefb701ace3e85b7791d2781855b7a79dc30314c25b2d` |
| Pending approvals record | `5a99b08e9a491704f487416129dc1fbeaaff13d7dda79f6c66f3c10394cbe468` |
| Audio manifest | `69442e010ea3978f10d494c0c588e47f62674b10966176ee366d0f8e37d54f1f` |

## Verification results

- Producer full Ruff passed; producer pytest passed with only the two optional phonodist-dependent tests deselected (`check-0085`).
- Consumer full Ruff passed; six candidate-related modules ran under local KokoroG2P 0.9.21.dev0 with the actual candidate store: 46 passed, 3 skipped (`check-0090`).
- Candidate installation and consumer smoke checks passed in the isolated Lexphon store (`check-0070`, `check-0071`, `check-0079`). `walked` remained `baseline-exact`; standalone and both sentence-context `unlived` tokens resolve to `ʌnlˈɪvd` as `reviewed-exception`.
- Re-rendered 253 selected review records with no render failures. All WAV hashes matched the audio manifest (`check-0076`, `check-0081`). The two `unlived` sentence contexts render with short /ɪ/; this is review material, not listening approval.
- The exact-artifact gate validated all bound hashes and failed closed on the four pending approvals (`check-0093`). `git diff --check` passed in both worktrees (`check-0093`).
- A direct runtime check still rejects candidate pronunciation `sˌidˈi fˈɪfti tˈu` for `CD52`. `CD52` is absent from the current stratified quality packet. This remains a separate technical blocker and was not changed in this scope.

## Gate status and next actions

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Typed gold baseline preservation and candidate accounting | PASS | Exact audit and hashes above. |
| Pinned two-build reproducibility | PASS | Six candidate artifact fingerprints match. |
| Consumer contract and `unlived` sentence lookup | PASS in local 0.9.21.dev0 source checkout | Baseline precedence retained; both sentence contexts resolve to short /ɪ/. |
| Selected sample audio rendering | PASS | 253 of 253 records rendered and hash-verified; human listening remains pending. |
| `CD52` runtime validity | BLOCKED | Candidate output is not model-valid; resolve under a separate approved scope. |
| Independent pronunciation-quality review | NOT RUN | Packet remains `not_reviewed`; no reviewer dispositions exist. |
| Listening | NOT RUN | Audio is ready for human review; no listening evidence exists. |
| Independent licensing review | NOT RUN | Candidate-specific licensing record remains pending. |
| Owner publication approval | NOT RUN | No owner decision is recorded. |
| Publication | BLOCKED | Four exact-artifact approvals are pending and the separate `CD52` issue remains. |

Keep the public catalog unchanged. Continue only after independent exact-artifact quality, listening, and licensing decisions are recorded; resolve the separate `CD52` blocker under its own approved scope; then request owner-publication approval, rerun the fail-closed gate, and publish only if every required decision passes.
