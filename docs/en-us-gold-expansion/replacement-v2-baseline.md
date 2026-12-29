# Replacement v2 pre-change baseline

Captured before producer or consumer source edits for Taskledger task-0025 on 2026-12-28.
This is a diagnostic baseline, not pronunciation, licensing, or publication approval.

## Repository state

| Repository | Original checkout HEAD | Original branch/status | Isolated worktree branch |
| --- | --- | --- | --- |
| `g2lex-data` | `1b5b4a1232cbd8e3de20af9fdf27ea490bc12c2e` | `main`; six pre-existing untracked files, preserved | `task-0025-gold-expanded-v2`, clean at the same HEAD |
| `kokorog2p` | `4b0a579ee981adfcbfb337468727ef8556f75daa` | `main`; clean | `task-0025-gold-expanded-v2`, clean at the same HEAD |

The original checkouts were not switched or edited. Separate worktrees were created so the pre-existing task-0024 lock and untracked producer files would not be disturbed.

## Release and installed data

The repository catalog and public GitHub releases page identify `data-2026.12.24` as the latest release, commit `dab0ece30e6605dcfcfc1f2ea78889f36f460dc4`. `gh release list` could not authenticate in this environment (HTTP 401); release metadata below is from the checked-in catalog.

| Asset | Latest release `data-2026.12.24` | Locally installed and used by baseline |
| --- | --- | --- |
| `en-us:gold` | asset SHA-256 `a54ddb44053ef1af243111c39dcd66392bd3c5fff6ece1c71e9b57d435b6b066`; logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7`; manifest SHA-256 `c00e37a8a436de87b73a823b35658ae618bb674e10b41b555532f43fae7b930a` | version `2026.09.12`; asset SHA-256 `8f6ee4af0874d03353eb1d0be64b91448b3f8185fadd7ef79b1b72deacf01836`; logical SHA-256 `8ebc79ccc23ea26eb93761073ec4d2e6120161cb43b63ca45ad3e62e824f45b7` |
| `en-us:gold-expanded` | asset SHA-256 `ab55d6f587f1dae6291ca20bdc2cf68aa6533d886651b67842d1f8982171ea62`; logical SHA-256 `86ac2ee336443df40d59b3bfbc26fc80e2686bf32ef3b9bca0b0c9e15e27a4f0`; manifest SHA-256 `9ba23c01391b1c0166ab19f2c3ad37da40c08d318fa03410147b8242d0f156b6`; provenance sidecar SHA-256 `3389bdc9f3f30a53fb71af357049effd262f9ee6cfe2bbfc439c05ae8f9a99fd` | version `2026.12.20`; asset SHA-256 `044648fb11751b4a80b91831746d545ebf5e89bf76ad0cfa59bc53464b646592`; logical SHA-256 `aa77edd5b2f81eb130a89cd16c1c2f417d3c2e74769857a066621da2f02b39dd`; manifest SHA-256 `bc7782c2d8e851f6ac1b51cd19f239e249886ea8a844f26dc56b19d624f89422` |

The installed expanded directory contains its packed asset and manifest but not the manifest-referenced provenance sidecar (expected sidecar SHA-256 `744e432c218e438be1ade1decb65a2eb7642959c210e57293f1fbed3d615d980`). `lexphon data verify en-us:gold` passed; `lexphon data verify en-us:gold-expanded` returned `FAIL` (exit 1). The expanded lexicon did load for the G2P runs below. The verify failure's precise cause remains undiagnosed. The installed expanded release is older than the latest published release, so its hashes are not the current release hashes.

## Runtime and assets

- Producer venv: Python 3.13.17, `g2lex-data` 0.1.0, `g2lex` 0.1.10, `lexhint` 0.4.8, `kokorog2p` 0.9.17, `espeakng-loader` 0.2.4, `espeakng-runtime` 0.1.6.
- Active consumer runtime: Python 3.13.17, `kokorog2p` 0.9.19, `lexphon` 0.2.6, PyKokoro 0.10.16. KokoroG2P frontend profile: `hexgrad-misaki-v1`.
- Local eSpeak NG CLI reports 1.52.0.1 and voice data in `/nix/store/x10vak7vdhq4737mxwqvlplrg982mr56-espeak-ng-1.52.0.1-unstable-2025-09-09/share/espeak-ng-data`. This records the observed version, not a verification of the canonical library/data hashes.
- Audio profile used consistently for these three lookup configurations: Kokoro model target `v1.0`, voice `af_heart`, speed 1.0, language `en-us`, PyKokoro's normal synthesis path. Cached model SHA-256 `651ea8291843a92276a4a003581a215cb07d15e47dde6fcfb1b768f9a1682054`; voice SHA-256 `d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b`; config SHA-256 `5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f`.
- The supplied brief does not identify the user's earlier voice/model settings. This is a same-profile local comparison, not a claim that the earlier listening session was reproduced.

## G2P output before edits

All entries below are final model-facing phonemes after the current consumer frontend. The `gold` selection used only `en-us:gold`; `expanded` only `en-us:gold-expanded`; `fallback-only` selected no lexicon and enabled eSpeak fallback. All used KokoroG2P 0.9.19 and the same frontend profile. The sentence was processed as one context.

| Input | Gold only | Old expanded | Fallback only |
| --- | --- | --- | --- |
| `interfered` | `ˌɪntəɹfˈɪɹd` | `ˌɪntəɹˈfɪɹd` | `ˌɪntəfˈɪɹd` |
| `decisions` | `dəsˈɪʒᵊnz` | `dɪˈsɪʒənz` | `dᵻsˈɪʒənz` |
| `unlived` | `ʌnlˈIvd` | `ʌnlˈɪvd` | `ʌnlˈɪvd` |
| `I see interfered decisions.` | `I: ˈI; see: sˈi; interfered: ˌɪntəɹfˈɪɹd; decisions: dəsˈɪʒᵊnz` | `I: ˈI; see: sˈi; interfered: ˌɪntəɹˈfɪɹd; decisions: dɪˈsɪʒənz` | `I: ˈI; see: sˈi; interfered: ˌɪntəfˈɪɹd; decisions: dᵻsˈɪʒənz` |

For fallback-only direct token metadata records provider `espeak`; the raw source IPA for `interfered` contains an eSpeak zero-width joiner before `ɹ` and finalizes to `ˌɪntəfˈɪɹd`. Gold-only output is from the gold-only resolution path; expanded output uses the currently loaded combined public asset. These observations confirm the specified output differences in the current local consumer, but do not establish pronunciation quality.

## WAV artifacts

Each file contains its corresponding isolated word or the full sentence from the table, generated with the same model, voice and speed. Files are in `/tmp/task-0025-baseline/`; they are not added to the repository. Hashes are recorded for exact identification. No human listening review has been recorded.

| Profile | Text | WAV SHA-256 |
| --- | --- | --- |
| gold | `interfered` | `51f94ae5ffdb5859fa676257804f17dc41d9924986bab1c113294f9861bc7919` |
| gold | `decisions` | `81b20d8ddd46dfb3a5a79535493f693f965a29ce6d348612ea7808634468eab5` |
| gold | `unlived` | `b1de26a026faeb53e443fa612df79bd5dc8801d32fefcc98dcfc598c058fd214` |
| gold | `I see interfered decisions.` | `1e2b0f4e6022bf83332593d4557e79612deb26b199a200476a845704057b33e7` |
| expanded | `interfered` | `ca18276ac615525629810716dc91dace4a6bdfeb3fe6d4b6c851f1469cc86c8b` |
| expanded | `decisions` | `1ac1b08e80e7130ebf8449c9af1fa993f360a07e94c5f11a29854ca1cf26f4c2` |
| expanded | `unlived` | `9008e00d7954acc2944480213fa1f99d39122fc86262555a34450436a4eac9f0` |
| expanded | `I see interfered decisions.` | `853f7980e87b4abed8be7294a10e5f9ee35bcbfb61a170ebf72f5b6e0e3306d3` |
| fallback-only | `interfered` | `efbd8e49372c015e0429c2e61862910dbc7923270fb83af7c1c414c164e79486` |
| fallback-only | `decisions` | `b6a36dd6763b8bb542f5789eba0b51f75f562c0e3bdf9d06e641e9dc94b2ac82` |
| fallback-only | `unlived` | `0468ae0f08a9cc67ddfa9df695a4893a1b64b8d6fd1b3ca5baa0d39f7248c4d2` |
| fallback-only | `I see interfered decisions.` | `0fe204085f720258c88c3f43f67d5d77a574f51609b7d1b6d5ecd5c764aa0bda` |

The full WAV path, byte count and hash manifest is `/tmp/task-0025-baseline/manifest.json`.
