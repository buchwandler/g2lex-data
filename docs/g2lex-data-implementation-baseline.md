# Implementation brief baseline

Date: 2026-12-25
Task: task-0022, plan-v1
HEAD: `dab0ece30e6605dcfcfc1f2ea78889f36f460dc4` (`main`)

## Workspace and existing work

At task entry the worktree had no tracked changes. The pre-existing untracked files were `docs/task-0021-continuation-handout.md`, `g2lex-data-implementation-brief.md`, and its Windows `Zone.Identifier` companion. No repository-local `AGENTS.md` was found. The brief itself is untracked user input and has not been edited.

Taskledger already has overlapping work. Task-0021 is implementing the KittenTTS 2 pilot, has two of nine todos complete, and has an expired lock. Its existing continuation handout says the canonical `en-us:gold-expanded` asset and manifest were in `build/`, but its matching transform report was already missing. Task-0020 has eight of nine todos complete and covers the expanded asset's quality/licensing review gates. No task-0021 or task-0020 ledger state was changed.

## Environment and configured inputs

- Python: 3.13.17, GCC 15.3.0. Python 3.10, 3.11 and 3.12 executables are present, but were not exercised in this baseline.
- Installed relevant packages: g2lex-data 0.1.0, g2lex 0.1.10, lexhint 0.4.8, pronresolve 0.1.3, pytest 9.2.0, Ruff 0.17.6, build 1.6.1, espeakng-runtime 0.1.6, espeakng-loader 0.2.4 and kokorog2p 0.9.17.
- `datasets.toml`: 155 configured assets, catalog version 1, contract version 1 and runtime contract `g2lex-data.catalog.v1`. The registered English expansion is `en-us:gold-expanded`; there is no `gold-extended` identity.
- All 12 configured `file`-provider source files exist. This does not establish availability of generated G2Lex parent assets or installed LexHint sources.
- The current `build/` inventory after baseline testing contains only `g2lex-sv-se-nst.g2lex` (SHA-256 `96444233e201401bc46a8e8963f5ccb0d13e2c8f2c667734fcddec55ce37e9cf`) and its manifest (SHA-256 `3f717a1b95cf6a76993dc3bdbda1b636ab86723021d07306f14d60e5d238623d`). The source-only status command fails at `ar:espeak` with `FileNotFoundError: missing source for ar:espeak: /home/nahrstaedt/src/wandler/g2lex-data`.
- `catalog/catalog.json` was present and clean at task entry. The test suite deleted it; it has been restored byte-for-byte from HEAD. No tracked changes remain from the baseline.

## Native eSpeak identity

A read-only native runtime probe found engine version `1.52.0`, provider `espeakng-loader`, runtime 0.1.6, loader 0.2.4 and platform `linux-x86_64`.

- Library path: `/home/nahrstaedt/src/wandler/.venv/lib/python3.13/site-packages/espeakng_loader/libespeak-ng.so`
- Actual library SHA-256: `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`
- Actual data SHA-256: `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`
- `en-us:gold-expanded` expects library SHA-256 `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815` and data SHA-256 `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`.

Both runtime byte identities differ from the canonical configured pins. Version strings and the documented 1.52.0 / 1.52.0.1 aliases do not establish equivalence. This runtime must not be used for a canonical expansion rebuild.

## Baseline checks

Commands were recorded through Taskledger implementation checks unless noted.

| Check | Command / operation | Result |
| --- | --- | --- |
| check-0001 | `ruff check .` | Exit 0, all checks passed. |
| check-0002 | `pytest` | Exit 0, 201 passed in 414.14 seconds. See workspace impact below. |
| check-0003 | Inventory current build outputs | Exit 0; only the Swedish NST asset and manifest were present after tests. |
| check-0004 | Read-only native eSpeak identity probe | Exit 0; identities and mismatches recorded above. |
| check-0005 | Configured file source existence and expansion selector probe | Exit 0; 155 assets, 12 file sources, zero missing file sources. |
| check-0006 | First isolated fixture hash probe | Exit 1 due to the probe assuming the manifest had a top-level `logical_sha256`; this was a probe error, not a product test failure. |
| check-0007 | Corrected isolated fixture probe | Exit 0. Two separate temporary output roots produced identical packed bytes, full canonical manifest fields and logical hash. Asset SHA-256 `7431ebf89ecfc9c8035f238b1a9c75a871763ba801f526726cdbaeb829628416`; logical SHA-256 `e2263f3aebeb27d289767f9d7ca2a90f26a0251967fd400c3f56f0d3848140a5`; manifest SHA-256 `58cbd4d6bd9286c63075055d003c130c2ccdfc0cf187d675d98c687495742121`. |
| check-0008 | Python and selected dependency inventory | Exit 0; versions listed above. |
| check-0009 | `python -m g2lex_data sources` | Exit 1 with the missing `ar:espeak` path error above. |
| check-0010 | One-off inventory probe | Exit 1 because the probe contained invalid Python syntax; no product behavior was evaluated. |

## Workspace impact and blocker

`tests/test_mvp.py::setup_function` removes the repository-wide `build/`, `dist/` and `catalog/catalog.json` paths. The full baseline suite therefore has destructive cleanup side effects. The tracked catalog was restored because it was clean at task entry. Task-0021's pre-existing handout reported the canonical expanded asset and manifest in `build/` before this baseline, while the post-suite inventory no longer contains them. The full test run likely removed those ignored build outputs. The transform report was already reported missing before the run. No noncanonical substitute or rebuild was attempted, because the current native runtime does not match the canonical hashes.

The pilot is blocked until the exact canonical asset, manifest and matching transform report are recovered from an authenticated build/release artifact with the pinned hashes, or a runtime satisfying both canonical checksum pins is available. Preserve this distinction in subsequent acceptance evidence. Future full-suite runs must account for the cleanup behavior and restore any verified local build artifacts; do not treat a green test result as proof those artifacts survived.

## Baseline conclusion

Lint and the full test suite pass, and the controlled fixture is byte-reproducible across isolated output roots. Canonical expansion reproducibility and KittenTTS pilot source verification are not established. The current native eSpeak runtime is noncanonical; the source-status CLI fails for an absent generated parent; the canonical expansion transform report is missing; and the local canonical build outputs may have been removed by test cleanup. No production release or catalog publication was performed.
