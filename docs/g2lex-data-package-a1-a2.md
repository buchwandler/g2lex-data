# Work package A1/A2 checkpoint

Task: task-0022, plan-v1
Status: done for A1 and A2; work package A remains partial until the stable eSpeak identity audit (A3).

## Decisions and changes

- Retained Python `>=3.10`. The 3.10 interpreter is available, all declared extras resolved, and a clean Python 3.10 wheel install works. Changing the supported minimum would require maintainer review and was not needed.
- Kept Ruff target `py310`. Added conditional core dependencies `typing-extensions>=4.6` and `tomli>=2` for Python below 3.11. The TOML parser is a runtime dependency on 3.10, not only a development extra. `BuildSession` and `EspeakBackend` use `Self` from `typing` when available and `typing_extensions` on Python 3.10.
- Added Python 3.10 and 3.13 to the unit-test workflow matrix.
- Moved eSpeak coverage logic into `g2lex_data.espeak_coverage`; the existing `scripts/check_espeak_coverage.py` is a compatibility wrapper. Added explicit `--config` support to coverage and CLI, and added a useful source-checkout/data explanation when `datasets.toml` is missing.
- Documented which registry/build commands require a source checkout, how the default root is chosen, and that wheels do not carry production sources or configuration.
- Replaced destructive repository-wide test cleanup with temporary output paths in `test_mvp`, `test_prebuilt_release`, and `test_swedish_nst`. This was a justified safety deviation after the baseline showed those tests could remove the tracked catalog and ignored build outputs.

## Evidence

- Python 3.10 dependency dry-run for `[dev,espeak,expansion,phonetic]`: check-0012 passed.
- Full-extra Python 3.10 wheel install, CLI import/help/version, and explicit controlled coverage config from `/tmp`: checks 0022 and 0023 passed. `pip check` passed in check-0039.
- The wheel's `build` command outside a checkout reports that the source checkout and production data are required instead of failing on an import from `scripts`: check-0024 has the expected nonzero status and actionable message.
- The legacy script help works from outside the checkout: checks 0018 and 0025 passed.
- A fresh Python 3.10 base-wheel install, without dev or optional extras, installed conditional TOML/type dependencies and ran `g2lex-data --help` and `--version`: check-0046 passed.
- The first post-install smoke probe in check-0045 accessed nonexistent `typing_extensions.__version__`; installation had succeeded. The corrected metadata-based probe and CLI smoke passed in check-0046.
- Focused coverage, eSpeak, and build-session tests: check-0019, 16 passed. Output-isolation tests: check-0038, 17 passed.
- Final Python 3.13 suite: check-0041, 205 passed in 514.13 seconds. `ruff check .` passed in checks 0017 and 0042. `git diff --check` and workflow matrix YAML parsing passed in check-0047.
- After isolated test runs, `catalog/catalog.json` stayed at SHA-256 `b14d9ccd9a33f2931a17d40f116b6171aea07d4fc17ba4dddbc0ffdceb11c581`. The existing NST asset and manifest stayed at `96444233e201401bc46a8e8963f5ccb0d13e2c8f2c667734fcddec55ce37e9cf` and `3f717a1b95cf6a76993dc3bdbda1b636ab86723021d07306f14d60e5d238623d` respectively.

## Risks and remaining work

The new workflow matrix has not yet run on GitHub Actions. Local Python 3.10 wheel and CLI checks pass, but the complete suite was run locally on Python 3.13 only. A3 still needs the complete eSpeak identity/provenance compatibility audit and relocation/changed-byte tests. The baseline report documents the likely loss of task-0021's local canonical expansion build output during the original destructive baseline suite; the catalog was restored from clean HEAD, but the build artifact and matching transform report have not been recovered or rebuilt.
