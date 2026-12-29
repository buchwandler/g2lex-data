# Layered `en-us:gold-expanded` contract v2

## Public identity and payloads

Contract v2 keeps the public Lexphon ID `en-us:gold-expanded`, but its G2Lex payload is the **generated-only** layer. It is not a flattened `gold + generated` database. `en-us:gold` remains a separate required runtime dependency with its own exact entry count and logical SHA-256. The generated layer is separately identified by its own entry count and logical SHA-256. The replacement asset's data-version label does not have to equal the baseline's.

The manifest binds:

- contract version 2 and schema version 1;
- `en-us:gold` baseline identity and generated-only asset identity;
- `kokoro-v1` encoding and minimum KokoroG2P version `0.9.20`;
- the reviewed-exception payload and its canonical digest;
- the required pronunciation-provenance sidecar, bound to the exact generated asset SHA-256.

The generated pronunciations are produced from a LexHint spelling inventory with pinned eSpeak-NG `1.52.0.1`, voice `en-us`, and the pinned KokoroG2P eSpeak converter. LexHint pronunciation values are not inputs to generated outputs. Platform library and data hashes are recorded as provenance, not compared for equality across operating systems.

## Lookup order

Explicit user overrides and explicitly selected source ordering retain their existing priority. Within the default US English expanded source, lookup is:

1. A reviewed exception whose selectors and scope match. `unlived` applies only to one lexical token after consumer tokenization; allowed surrounding punctuation does not turn a phrase into a match. It never replaces an exact baseline entry.
2. The original `en-us:gold` exact lexicon and its morphology resolver, including its block semantics.
3. An exact entry in the generated-only v2 layer.
4. Existing fallback behavior.

The baseline is exposed through a gold-only resolution boundary. Runtime must not recursively use `en-us:gold-expanded` as that baseline, and must not apply final phoneme realization twice. Result provenance distinguishes reviewed exceptions, exact baseline hits, baseline morphology, generated entries and fallback.

## Compatibility and failure behavior

A v2-aware consumer rejects an absent, malformed, tampered, unsupported or mismatched layered contract. Missing baseline or generated layer, sidecar, changed baseline identity, wrong generated asset identity, encoding mismatch, or an unsupported consumer version is an explicit error. The old combined v1 asset is not interpreted as v2 and is not retained as a runtime compatibility path.

Published historical releases remain immutable. A future release replaces the current public ID only after the release gates pass. Consumers must upgrade to a v2-capable KokoroG2P before installing that future asset. See `migration-v2.md`.
