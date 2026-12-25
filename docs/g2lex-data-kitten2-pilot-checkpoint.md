# KittenTTS 2 pilot checkpoint

Status: blocked before frontend generation. No pilot output or release asset was produced.

## Source evidence

The registered identity is `en-us:gold-expanded`; `generators/kitten2/source.py` also names `en-us:gold-extended` only as a requested specification label, not as a registered asset. `source_record()` resolved the cached LexHint dataset and matched the upstream lock: source version `2026.09.09`, source size `864923648`, extracted SQLite SHA-256 `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`, and release asset SHA-256 `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`.

`python -m generators.kitten2.generate --verify-source-only` exited 1 with `canonical en-us:gold-expanded build is missing`. The current `build/` tree has no matching G2Lex asset or manifest, and no matching `build/reports/en-us-gold-expanded.transform-report.json`. The earlier task-0021 handout described the asset and manifest as present at its observation time, but they are absent from the current tree. The handout itself notes that its matching report was missing. Task-0021 state was not modified.

The LexHint source blob identity is available and validated, but the source-only command could not finish its required canonical asset, manifest, transform-report, and inventory checks. No replacement asset was built.

## Offline frontend evidence

- The installed `kittenml` version is `0.9.9`, matching the upstream lock.
- All five pinned frontend source files match the locked sizes and SHA-256 values.
- `generators/kitten2/requirements.lock` hashes to the pinned `88261a88530301fb4f3f03ad3a2571f6b7aa8516014d5def9b526f570a511929`. Lock loading also verified the pinned notices hash `232bd8f72846a07f77ec164dc7168e2fa9804c388ad0a7fab21fd79312728dbe`.
- `python -m generators.kitten2.fetch_assets --offline` exited 1 because `build/kitten2/assets/pico/README.md` is absent. No pinned model or vocabulary asset set is cached, so model hashes and vocabulary mappings could not be verified offline.
- The focused Kitten2 source, asset, frontend, cache, and generator tests passed: 20 tests. These are fixture-level software checks, not pilot evidence.

The source-only path does not construct an eSpeak backend. No Kitten2 frontend generation was started.

## Canonical runtime gate and unperformed checks

The baseline probe recorded actual eSpeak library/data hashes `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf` and `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`. The registered canonical pins are `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815` and `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`. Neither actual hash matches its pin. A canonical rebuild is therefore not safe in this environment.

No exact native KittenTTS strings, token-ID checks, cached/uncached comparisons, repeatability results, profile parity, inventory accounting, or G2Lex round-trip were produced. Publication remains disallowed by `review_required_before_publication`; no outputs were published.

## Evidence and unblock requirements

- `check-0059`: source-only verification failed because canonical build artifacts are missing.
- `check-0060`: offline model verification failed at the first missing pinned model asset.
- `check-0061`: pinned frontend package version and source-file checks passed; `load_lock()` accepted the requirements and notices pins.
- `check-0062`: registered LexHint source identity resolved and matched the upstream lock.
- `check-0063`: 20 focused Kitten2 fixture tests passed.

Resume this checkpoint only after either (a) the authenticated canonical asset, manifest, and matching transform report are restored together, with the report binding and canonical runtime identity verified, or (b) a verified canonical eSpeak runtime is available for a rebuild. The exact locked KittenTTS model/vocabulary files must also be present locally for offline verification. Do not substitute the noncanonical runtime or claim fixture tests as a pilot.
