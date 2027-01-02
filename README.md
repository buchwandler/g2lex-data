# g2lex-data

`g2lex-data` is the reproducible producer and publisher for generic [G2Lex](https://github.com/buchwandler/g2lex) pronunciation and membership assets. The runtime consumer is [Lexphon](https://github.com/buchwandler/lexphon).

## Ownership boundary

This repository is the authoritative source, build, and release repository for externally distributed G2Lex datasets, including reviewed application-specific encodings such as the legacy Kokoro `kokoro-v1` English and French pronunciation assets. It owns source inventories, immutable source pins, acquisition checks, source-specific transforms, deterministic compilation, lossless verification, manifests, licenses, immutable data releases, and catalog publication. It does not own tokenization, sentence phonemization, or runtime fallback behavior.



## Pronunciation-resolution capability

Every pronunciation asset advertises both `capabilities.pronunciation_resolution` and `capabilities.pronunciation_binding` in its manifest and catalog. `pronresolve` discovers semantic reading classes and emits schema-v3 rules; a locale build reuses one canonical rules artifact across compatible assets. The manifest's `shared_rules` reference contains its `rules_id` and checksum. `resolver_index` remains a compatibility alias.

Resolution status is `available` when shared rules exist, `unnecessary` when canonical discovery found no resolvable ambiguity, and `unavailable` when no validated rules source exists. Binding status is `complete`, `partial`, or `unbound` according to the number of readings safely attached to target-native values; `unavailable` means there were no shared rules to bind. Binding preserves native values and existing selectors, scopes identity to normalized `(word, POS)`, and abstains for unsupported encodings or uncertain equivalence. IPA is the only built-in comparator; other encodings need an explicit reviewed adapter.

Each binding attempt has a deterministic `.binding-report.json` sidecar with per-reading outcomes and status totals. Manifests and catalogs carry its hash and size. Validation checks report coverage and totals against selectors in the packed asset. Release assembly deduplicates rule files by `rules_id` and includes their referenced binding reports. Consumers should use catalog capabilities rather than infer support from transform names or filenames; cue policy and semantic identity remain owned by `pronresolve`.

## Configured production assets

The production tranche contains `de-de:gold`, `de-de:crane`, `de-de:espeak`, `de-de:olaph`, `en-us:cmudict`, `en-us:gold`, `en-gb:gold`, `fr-fr:gold`, `en-us:lexhint`, `en-gb:lexhint`, `de-de:lexhint`, `cs:lexhint`, `el:lexhint`, `es:lexhint`, `fr:lexhint`, `id:lexhint`, `it:lexhint`, `ja:lexhint`, `ko:lexhint`, `ku:lexhint`, `ms:lexhint`, `pl:lexhint`, `pt:lexhint`, `pt-br:lexhint`, `pt-pt:lexhint`, `ru:lexhint`, `th:lexhint`, `tr:lexhint`, `vi:lexhint`, `zh:lexhint`, and `sv-se:nst`. The demo fixtures remain for fast contract tests.
Pronunciation encodings are `ipa`, `arpabet`, and the reviewed legacy `kokoro-v1`; membership assets use `none`. The old Kokoro tiers are consolidated as `en-us:gold` from `en-us:gold` plus `en-us:silver`, `en-gb:gold` from `en-gb:gold` plus `en-gb:silver`, and `fr-fr:gold` from `fr-fr:gold`. No English silver ID is published.

## Paired eSpeak assets

The LexHint-backed locale inventory generates exactly two pronunciation assets when a pinned eSpeak-NG voice is available:

| Asset            | Generator           | Encoding      | Intended use                    |
| ---------------- | ------------------- | ------------- | ------------------------------- |
| `*:espeak`       | eSpeak-NG `--ipa`   | `ipa`         | General eSpeak IPA dictionaries |
| `*:espeak-piper` | eSpeak-NG `--ipa=3` | `espeak-ipa3` | Piper raw `[[ ... ]]` phonemes  |

Both variants use the same eSpeak build and voice. Their source union is the complete `lexhint` plus `lexhint-native` key set, while each generated pair contains the same deterministic subset for which both pinned modes return non-empty output. Every omitted source key is recorded in `skipped_keys`; generated values are never empty. Manifests include both union and generated inventory hashes, generator fingerprints, and pair provenance. Unsupported voices are retained in the coverage report and never fall back to English.

The historical German CSTR asset is now `de-de:cstr`. New releases use `de-de:espeak` for generated normal IPA and `de-de:espeak-piper` for Piper IPA3; historical releases retain their original IDs and files.

LexHint currently exposes 55 physical language/source pairs from the source-qualified v2 catalog: 36 English-Wiktionary-derived pairs and 19 native-Wiktionary-derived pairs. g2lex-data publishes 58 direct LexHint assets: `pt:lexhint` is the locale-neutral/all-retained-evidence Portuguese asset, while `pt-br:lexhint` and `pt-pt:lexhint` are Brazilian and European Portuguese projections. All three preferred Portuguese assets use the same English-Wiktionary-derived physical `pt` dictionary; `lexhint-native` remains a separate source-variant choice. English likewise derives the locale-filtered `en-US` and `en-GB` outputs from one physical source. The producer resolves the newest compatible installed dictionary without a dated selector and records exact release and SQLite provenance in each manifest. These remain generic IPA pronunciation lexicons, not Kokoro lexicons.
Source provenance and redistribution status are documented in [DATA_SOURCES.md](DATA_SOURCES.md).

## Build and validate

```bash
python -m pip install -e ".[dev,espeak,expansion,phonetic]"
# Preferred English-Wiktionary sources
for lang in ar az bg ca ceb cs de el en es fr ga he hi hu hy it ja ko la lt lv mr nl pl pt ro ru sv ta te tl tr uk ur vi zh; do
  lexhint dataset download "$lang" --variant dictionary --source-variant english
done

# Native-Wiktionary alternatives
for lang in cs de es fr id it ja ko ku ms pl pt ru th tr vi zh; do
  lexhint dataset download "$lang" --variant dictionary --source-variant native
done
python -m g2lex_data sources
python -m g2lex_data build
python scripts/check_espeak_coverage.py
python scripts/check_espeak_coverage.py --json
python -m g2lex_data build-espeak --locale en-us
python -m g2lex_data validate --catalog
python -m g2lex_data parity --baseline-dir /path/to/kokorog2p
pytest
ruff check .
```



Python 3.10 and 3.13 are tested. A wheel provides the importable CLI, but does not include `datasets.toml`, source inventories, or production build outputs. Commands that load the repository registry or source/build files (`build`, `build-candidate`, `build-espeak`, `build-static`, `sources`, `download-source`, `validate`, `catalog`, and `release`) require a source checkout. Their default root is the parent of the installed `g2lex_data` package, so run them from a checkout with the project installed there; changing the current directory does not relocate the root. `g2lex-data --help` and `--version` do not require a checkout. For a controlled coverage check, use `g2lex-data espeak-coverage --config /path/to/datasets.toml`; the default coverage config is the checkout's `datasets.toml`. `python scripts/check_espeak_coverage.py` remains a compatibility entry point.
### eSpeak runtime and KittenTTS 2 pilot

The optional `espeak` and `expansion` extras pin `espeakng-runtime[bundled]==0.1.6` and `espeakng-loader==0.2.4`. `EspeakBackend` requests native mode, records the selected library, data, package versions, platform, and output capabilities, and never falls back to the eSpeak CLI.

Explicit backend paths take precedence over the legacy `ESPEAK_NG_LIBRARY` and `ESPEAK_NG_DATA` variables. When those are unset, `espeakng-runtime` can use its `ESPEAKNG_RUNTIME_LIBRARY`, `ESPEAKNG_RUNTIME_DATA`, and discovery settings. The legacy variables remain supported for existing build scripts.

The canonical `en-us:gold-expanded` transform still requires the pinned library hash `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815` and data hash `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`. Engine version strings `1.52.0` and `1.52.0.1` are accepted as compatible representations, but matching version strings do not replace either checksum. The loader's bundled data must pass the same data hash check; otherwise configure a verified data directory explicitly.

An isolated runtime experiment can be built with:

```bash
ESPEAK_NG_DATA=/path/to/verified/espeak-ng-data \
  python -m g2lex_data build-candidate \
  --id en-us:gold-expanded \
  --output-dir build/candidates/runtime-check
```

This path permits a different library only for the noncanonical candidate, still checks the pinned data hash, records actual runtime provenance, and refuses to write into canonical build directories. Candidate output is not used by normal validation or release commands. Do not change the canonical checksum or treat a candidate as approved without complete dataset comparison and explicit approval.

KittenTTS 2 generation does not use eSpeak for pronunciations. The Nushell preparation command first verifies the canonical source without loading the frontend or eSpeak. Only after source verification passes does it fetch and verify pinned KittenTTS assets and generate the pilot. Neither step installs or initializes eSpeak:

```bash
nu scripts/prepare_kitten2_pilot.nu
# or
python -m generators.kitten2.generate --verify-source-only
python -m generators.kitten2.fetch_assets
python -m generators.kitten2.generate
```

The registered source asset, manifest, and transform report must all verify before the pilot runs. If one is missing, restore the verified release asset and manifest plus the matching transform report from an authenticated CI build artifact, or run an explicit canonical source build with a runtime that passes the pinned identity checks.

### Sharded release builds

Build producers can generate the static partition or one or more locale pairs with the final release version:

```bash
python -m g2lex_data build-espeak \
  --locale en-us \
  --locale en-gb \
  --data-version 2026.09.12
python -m g2lex_data build-static --data-version 2026.09.12
python scripts/download_lexhint_sources.py --locale en-us --locale en-gb
```

The release workflow uploads each producer's complete `build/` tree—including assets, manifests, and binding reports—as an Actions artifact. The assembler merges those trees and runs no source download, transform, or eSpeak generation. To assemble an already-built tree locally, use `--from-build`; missing or stale files fail rather than being repaired:

```bash
python -m g2lex_data release --data-version 2026.09.12 --from-build
```

The parity command accepts either a KokoroG2P checkout root or its
`kokorog2p/lexicons/data` directory. Normal builds never import KokoroG2P.

## Candidate and publication lifecycle

Candidate generation and publication are separate workflows:

- `.github/workflows/candidate.yml` builds the static and sharded eSpeak partitions, merges the complete `build/` directory, runs the exact-candidate audit without overwriting reviewed documents, and uploads a deterministic SHA-256 `candidate-inventory.json` with the complete build tree and required review artifacts (30-day retention). The inventory binds source commit, data version, pinned consumer commit and workflow run ID.
- `.github/workflows/release.yml` accepts an explicit candidate run ID and data version, downloads artifacts from that exact run, verifies the inventory, manifests, sidecars and approvals, and runs `g2lex-data release --data-version VERSION --from-build`. It never rebuilds datasets or regenerates the reviewed audit. The immutable GitHub release is created only after all checks pass, and the catalog is refreshed only after the release succeeds.

Useful commands:

```bash
g2lex-data candidate-inventory --data-version VERSION --source-commit SHA --consumer-commit SHA --workflow-run-id ID --output candidate-inventory.json
g2lex-data verify-candidate --inventory candidate-inventory.json --data-version VERSION
g2lex-data migrate-approvals --root . --manifest build/manifests/g2lex-en-us-gold-expanded.manifest.json --asset build/assets/g2lex-en-us-gold-expanded.g2lex
```

## Immutable releases

Data versions are independent from the Python package version. A release such as
`data-2026.09.0` stages all configured assets, manifests, `catalog.json`, and
`release.json` under `dist/data-2026.09.0/`. Existing release directories are never
replaced. Catalog entries contain the stable ID, language, encoding, release tag, asset and manifest URLs, hashes, sizes, logical hash, shared-rules references, binding-report references, and license summary needed by Lexphon. Shared rules are staged once per `rules_id`.

```bash
python -m g2lex_data release --data-version data-2026.09.0
```

For a CI artifact assembly, use:

```bash
python -m g2lex_data release --data-version 2026.09.12 --from-build
```

`--from-build` verifies every expected asset and manifest, including data-version and hashes. It never regenerates or silently repairs missing outputs.
