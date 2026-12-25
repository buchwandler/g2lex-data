# KittenTTS 2 native lexicon discovery

## Scope and repositories

Discovery for the KittenTTS 2 native lexicon implementation plan. No generator, runtime, registry, release, or upstream changes have been made in this discovery step.

| Repository | Checkout | Revision at discovery | Relevant boundary |
| --- | --- | --- | --- |
| g2lex-data | `/home/nahrstaedt/src/wandler/g2lex-data` | `194517f` | Source inventories, generation, validation, provenance, packaging, releases |
| g2lex | `/home/nahrstaedt/src/wandler/g2lex` | `e80952d` | Generic typed, lossless lexicon storage and lookup |
| kitteng2p | `/home/nahrstaedt/src/wandler/kitteng2p` | `a4ded3d` | Kitten model profiles, text-to-phoneme runtime, fallback and inference token IDs |

No repository-local `AGENTS.md` was found in these three checkouts. The g2lex checkout's configured Git remote currently names `lexcompact`; its checked-out package and documented API are `g2lex`. All three worktrees were clean at discovery except for the user-provided, untracked `kitten2-implementation-plan.md` and its Windows Zone.Identifier file in g2lex-data. Neither file was edited.

## g2lex-data source and release path

- Registry: `datasets.toml`. The current registry ID is `en-us:gold-expanded`; there is no `en-us:gold-extended` record. The expanded asset is configured as a LexHint English native dictionary source (`2026.09.09`, source hash `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`) and uses `en-us-gold-lexhint-expansion-v1`.
- Existing Kokoro source inventory: `sources/kokorog2p/en/us_gold.json` and `sources/kokorog2p/en/us_silver.json`; the gold JSON has configured SHA-256 `50a8a07a5d5054c25cac1f4e2f0efc31a0a104e0d92c6ddc599772c183e1a86d`. The transform in `g2lex_data/transforms/en_us_gold_expansion.py` incorporates LexHint, KokoroG2P, and pinned eSpeak-NG material. It is not a plain spelling-only source reader.
- Canonical parsing/build: `g2lex_data/config.py`, `g2lex_data/sources.py`, `g2lex_data/build.py`, and `g2lex_data/transforms/`. Existing build output currently contains only the Swedish NST asset; the English expanded artifact is not present in `build/assets/` in this checkout.
- Release flow: `g2lex_data/cli.py`; existing CLI surfaces include `build-static`, `build-espeak`, `validate`, `catalog`, and `release`. `.github/workflows/release.yml` builds producer shards and assembles immutable release output. Release staging refuses replacing an existing release directory.
- Project checks: `pytest` and `ruff check .` (also used in `.github/workflows/tests.yml`). Core project dependencies include `g2lex`, `lexhint`, and `pronresolve`; optional `expansion` includes `kokorog2p==0.9.17`.

**Source identity note:** The supplied specification's `en-us:gold-extended` is not a registered ID in this checkout. The closest current canonical project asset is `en-us:gold-expanded`, whose configured provenance includes an additional large LexHint source and which has an existing, separate licensing/review history. Use the actual registered source identity and record it in provenance rather than inventing the missing ID. Do not reuse or mutate task-0020's candidate or bypass its license/publication gate. If later discovery shows that `gold-extended` means a different source than current `gold-expanded`, stop before generating against that alternate inventory and resolve the source identity explicitly.

## g2lex storage and lookup

- `g2lex/io.py` provides strict typed JSON, JSONL, TSV and other source readers; `g2lex/operations.py` provides `pack_file` and deterministic export/verification.
- `g2lex/format.py` packs typed lexicon values. `g2lex/lexicon.py` exposes an immutable, mmap-backed mapping, exact lookup and ordered pronunciation variants. Existing values support strings, ordered string variants, tagged values and membership-only entries.
- Case aliasing is an explicit mapping utility in `g2lex/layers.py`, not implicit key normalization. Packing and opening test a lossless source-to-binary round trip.
- No Kitten-specific storage or discovery change is currently justified. Test exact v1/v2 output strings through the existing pack/open path first; only revisit g2lex if those tests demonstrate a concrete incompatibility.

## kitteng2p runtime and integration points

- `kitteng2p/data/tts2/profiles.json` maps Nano and Pico to v1 vocabularies and Mini to v2. `kitteng2p/profiles.py` loads immutable vocabulary mappings and model frame IDs.
- `kitteng2p/tts2.py` implements `KittenTTS2G2P`. It currently wraps the existing `KittenG2P` backend and applies profile-specific folding, vocabulary filtering, and ID framing. `kitteng2p/api.py` owns text token spans, source precedence, context rules, punctuation assembly, fallback and diagnostics.
- `kitteng2p/lexicons.py` supports pinned/local G2Lex sources but currently accepts only `ipa` encoding for Kitten compatibility. Its source wrapper selects values and selectors, and the main API routes misses to the existing eSpeak backend.
- Existing tests cover profiles, G2Lex loading and integrity pins, context, fallback, token IDs, and packaging. Project checks are `pytest`, `ruff check .`, with mypy configured in `pyproject.toml`.
- Native Kitten output must not enter the current IPA-only validation or get folded a second time. Add a profile-aware path with explicit source encoding and dictionary-only behavior; preserve existing consumers and runtime mode defaults.

## Upstream and licensing work still required

Pinned and inspected the official KittenTTS source at commit `7dbd28f8d5183a2c1657675977813c91fb6d2c0c` and the Pico, Nano, and Mini Hugging Face model repositories at immutable revisions recorded in `generators/kitten2/upstream.lock.json`. Each model config identifies `KITTEN2_TINY`; Pico and Nano declare English phonemizer v1, Mini declares v2. Parsed Pico and Nano vocabulary mappings match (119 entries); Mini has 120 entries, including the v2-only `ʉ` symbol. The upstream English frontend loads the BART fallback with `local_files_only=True`, and the lock contains hashes and sizes for every pinned config, vocabulary, CMU-derived lexicon, BART config/weights, and model card. The separate Python 3.13 frontend environment is pinned in `generators/kitten2/requirements.in` and `requirements.lock`.
The fetched asset cache passed the lock's full SHA-256/size verification and then passed offline verification. Installed frontend source files in this environment match the pinned commit's hashes. A local-only smoke call through that frontend produced the same English phoneme string for Pico, Nano, and Mini on one short sentence, used the pinned BART fallback for `Nahrstaedt`, and reported no skipped or dropped symbols. This is frontend/load evidence only, not a lexicon parity result or coverage measurement.

The pinned model cards declare Apache-2.0 for their models and bundled G2P files. The upstream frontend identifies the included English pronunciation lexicon as converted from CMUdict; its license notice is preserved in `generators/kitten2/NOTICES.md` and hash-pinned in the lock. The model cards do not separately state generated-lexicon output terms. `license_review.status` therefore remains `review_required_before_publication`; no redistribution or publication approval is implied. Preserve this gate while implementing generation and runtime work.

## Commands and checks

- g2lex-data: `pytest`, `ruff check .`, and the CLI documented in `README.md` and `.github/workflows/release.yml`.
- g2lex: `pytest`, `ruff check .`; `g2lex pack`, `g2lex verify`, or the Python `pack_file`/`open` APIs for source round-trip checks.
- kitteng2p: `pytest`, `ruff check .`, and configured `mypy` checks.
- No full build or release command was run during discovery because the official native asset pins and licensing review are not yet established, and the existing expanded dictionary asset is absent from the current `build/assets/` directory.
