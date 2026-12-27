# Local noncanonical KittenTTS pilot workflow

This workflow is local-only. It uses an explicit eSpeak-built candidate and pinned KittenTTS inputs. It does not change canonical pins, publish an artifact, approve licensing, or resume task-0022.

## Verified local inputs

The candidate root verified for this checkpoint is `build/candidates/task-0023-installed-espeak-reviewed-2026-12-26/`.

- Registered source: `en-us:gold-expanded`, LexHint 2026.09.09, SQLite SHA-256 `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`.
- Candidate asset SHA-256: `35bc414fdd1d492c56cad9877f08707cc15b2c42ccf36fbdf30596e5b206864b`.
- Candidate logical SHA-256: `690df1a4a9327e98be9c5a9553979900858c6c6ee689d684f30dd4f9f1587418`.
- Candidate transform-report SHA-256: `c35dff6b47d71e9eba2bbc871f1e1a8d6738d114c288ebb541a973edc04fb344`.
- Actual eSpeak library SHA-256: `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`.
- Actual eSpeak data SHA-256: `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`.
- KittenTTS frontend source commit: `7dbd28f8d5183a2c1657675977813c91fb6d2c0c`; `requirements.lock` SHA-256: `88261a88530301fb4f3f03ad3a2571f6b7aa8516014d5def9b526f570a511929`.
- Locked model revisions: Pico `a5632deac7d92f6178db814d933eba746a97f2dc`, Nano `0843ae614780b04e4260c91b601e374c4b81250d`, Mini `8e89ae2a718ee4bb893c67d67657e520e6112faf`.
- The actual eSpeak hashes differ from both canonical pins. The candidate records actual and expected hashes and no upstream revision claim for the mismatched library.
- The candidate asset has 771,120 raw keys. The pilot scanner retains literal spellings and groups them into 592,767 normalized keys, accounting for 178,353 normalization collisions. The asset is not rewritten.

## Environment and one-time preparation

Candidate construction requires the repository's pinned expansion environment and registered local LexHint source. In this workspace, use `uv run --locked --extra expansion`; the existing workspace `uv.lock` is preserved. The active Python environment had KokoroG2P 0.9.19 and correctly rejected a build against the transform's 0.9.17 pin. The project environment has 0.9.17. KittenTTS generation uses the Python 3.13 environment with its separate lock in `generators/kitten2/requirements.lock`.

For a new KittenTTS environment, install the exact locked frontend dependencies into that environment:

```sh
python -m pip install --require-hashes -r generators/kitten2/requirements.lock
```

Build a candidate into a new, empty, task-specific directory. Existing candidate outputs are not overwritten:

```sh
uv run --locked --extra expansion python -m g2lex_data.cli build-candidate \
  --id en-us:gold-expanded \
  --output-dir build/candidates/task-0023-local-espeak-2026-12-26 \
  --data-version local-candidate-task-0023-2026-12-26
```

Verify the explicit candidate before generation:

```sh
python -m generators.kitten2.generate \
  --verify-source-only \
  --candidate-root build/candidates/task-0023-local-espeak-2026-12-26
```

Acquire the exact locked model files once, into the isolated KittenTTS cache. This command can use the network and verifies each file's locked size and SHA-256 before accepting it:

```sh
python -m generators.kitten2.fetch_assets --assets-dir build/kitten2/assets
```

The fetch command verifies the installed `kittenml` version, Python version, all five locked frontend source files, dependency-lock hash, notices hash, model configuration, and vocabulary mappings before continuing. A corrupt existing file fails verification; it is not silently replaced.

## Offline rerun

After acquisition, use only these commands for verification and pilot generation. The offline asset command does not make network requests and fails on any missing or changed file:

```sh
python -m generators.kitten2.fetch_assets \
  --offline --assets-dir build/kitten2/assets

python -m generators.kitten2.generate \
  --verify-source-only \
  --candidate-root build/candidates/task-0023-local-espeak-2026-12-26

python -m generators.kitten2.generate \
  --candidate-root build/candidates/task-0023-local-espeak-2026-12-26 \
  --assets-dir build/kitten2/assets \
  --cache build/kitten2/local-candidate-generation.sqlite3 \
  --output-dir build/kitten2/local-candidate-pilot \
  --pilot-size 1000 \
  --profile v1 --profile v2
```

`--candidate-root` is the explicit noncanonical opt-in. Omitting it leaves the existing canonical source path and strict canonical checks in effect. The existing `scripts/prepare_kitten2_pilot.nu` remains a canonical workflow and should not be used to select this candidate. KittenTTS frontend generation does not initialize eSpeak.

## Current preparation evidence and limits

- The installed frontend was verified as `kittenml` 0.9.9 with all five locked source files.
- All three model sets, including their vocabulary files, were fetched from locked revisions and passed an offline verification. Total locked model-file footprint is 19,372,679 bytes.
- `publication_authorized` is false in the candidate manifest and report. Candidate quality and license status are review-required. The KittenTTS lock also states that generated outputs require review before distribution and preserves the CMUdict notice.
- The source-only candidate check passed. At the end of todo-0004, a real KittenTTS pilot had not yet been run; todo-0005 evidence is recorded below.
- The earlier candidate at `build/candidates/task-0023-installed-espeak-2026-12-26/` predates the candidate-specific review and publication status fields. Do not use it.
- Task-0022 remains separate and unchanged. No candidate promotion, canonical pin change, catalog update, release, or publication is authorized.


## Todo-0005 pilot evidence

The pilot used the reviewed candidate root above and the verified local KittenTTS assets. Three 1,000-key runs were performed with `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`, on CPU, with separate output directories. Run 1 used an empty cache, run 2 reused that cache, and run 3 used a second empty cache. The full candidate source scan found 771,120 literal keys, grouped into 592,767 normalized keys.

The reproducible invocation shape is:

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python -m generators.kitten2.generate \
  --candidate-root build/candidates/task-0023-installed-espeak-reviewed-2026-12-26 \
  --assets-dir build/kitten2/assets \
  --cache build/kitten2/task-0023-local-candidate-generation.sqlite3 \
  --output-dir build/kitten2/task-0023-local-candidate-pilot-run1 \
  --pilot-size 1000 --profile v1 --profile v2
```

Run 1 took 81.39 seconds for source scanning, 63.97 seconds for v1 generation, and 68.37 seconds for v2. Each profile reported 1,000 normalized keys, 966 accepted (96.6%), 34 rejected, 472 fallback-input keys, and zero dropped-symbol keys. Reason counts are non-exclusive: `empty_output` 31, `key_collision` 1, and `skipped_input` 30. The pilot uses deterministic stratified-sha256-v1 selection; it is bounded and provides no sentence-level evidence.

| Run | Cache state | v1 hits/misses | v2 hits/misses | Result |
| --- | --- | ---: | ---: | --- |
| `task-0023-local-candidate-pilot-run1` | first use | 0 / 1,144 | 0 / 1,144 | cold generation |
| `task-0023-local-candidate-pilot-run2-cached` | reused run-1 cache | 1,144 / 0 | 1,144 / 0 | cached repeat |
| `task-0023-local-candidate-pilot-run3-cold-repeat` | fresh cache | 0 / 1,144 | 0 / 1,144 | uncached repeat |

The JSONL results were byte-identical across all three runs. `pilot-v1.jsonl` SHA-256 is `ff26dc0c7b1538d40c744a6dd1a812d6ca612470ab8b8d570106cb514cf77dc2`; `pilot-v2.jsonl` SHA-256 is `49eab7bf28f08f7c0291143a9c3db48e85b1d7c05dfd2e4b49a992e70e3d82b3`. Run-specific cache counters and execution timings are intentionally separate metadata.

The profiles are distinct: v1 uses dataset `en-us:kitten2-v1` and model keys `pico`/`nano`; v2 uses `en-us:kitten2-v2` and model key `mini`. All 966 accepted outputs matched across profiles; the same 34 keys were rejected by both. This result is not a claim that the models are equivalent or that either matches a canonical reference.

The JSONL includes native phoneme strings and `token_ids` for each spelling result. Every emitted ID sequence was checked against the locked profile vocabulary (`pico/vocab.json` for v1 and `mini/vocab.json` for v2): 1,111 spelling results per profile had phonemes and matching IDs; the remaining 33 had no native output and no token sequence. Sample: normalized key `acridine`, spellings `Acridine` and `acridine`, output `ˈækɹədˌin`, IDs `[156, 72, 53, 123, 83, 46, 157, 51, 56]`.

For each profile, the 966 accepted key-to-phoneme values were written to a temporary JSON map, parsed as typed G2Lex data, packed, checked with `g2lex.verify_file`, and read back with `g2lex.open`. Both round trips were lossless with logical SHA-256 `629911d0fad3904f2ad5e5bbe5e20a3ba0464ee989fa26262e44f2cbdd5b1152`. These temporary assets were discarded and are not release artifacts.

A second isolated candidate was built through the pinned `uv` environment at `build/candidates/task-0023-installed-espeak-uv-repeat-2026-12-26/`. Its asset, manifest, and transform report were byte-identical to the reviewed candidate, with hashes `35bc414fdd1d492c56cad9877f08707cc15b2c42ccf36fbdf30596e5b206864b`, `38a2fe58db4d248a8da18e6c9a923ef307efd415893cac860e9e6ac23dbb4ce7`, and `c35dff6b47d71e9eba2bbc871f1e1a8d6738d114c288ebb541a973edc04fb344`. The repeat candidate passed explicit source-only verification. Checks `check-0054` through `check-0058` record the pilot, cache repeatability, token mapping, and typed round trips; `check-0060` and `check-0061` record the isolated candidate rebuild and byte comparisons.

This evaluates isolated spellings only. No sentence/context parity, independent quality review, licensing approval, canonical comparison, promotion, release, or publication was performed. Both candidate status and pilot report continue to state `publication_authorized: false`.


## Publication and output isolation

Explicit candidate pilot runs now require a fresh output directory separate from the candidate root. They reject paths under canonical assets, manifests, reports, catalog, distribution/release roots, and the default canonical pilot output. A pre-existing path is refused without modifying its contents. Catalog generation, prebuilt validation, and release preparation reject a manifest marked as a noncanonical candidate or with publication disabled, before writing a catalog or release. The canonical default pilot path and canonical eSpeak checksum policy are unchanged. Focused path, release, and catalog tests pass in `check-0070` and `check-0071`.


Final regression evidence: the required focused eSpeak, candidate, KittenTTS, and release suites passed in `check-0072`; `ruff check .` and `git diff --check` passed in `check-0073` and `check-0074`. A direct canonical runtime check still rejects the installed eSpeak library against the configured canonical hash in `check-0075`. Task-0022's ledger state was not touched.
