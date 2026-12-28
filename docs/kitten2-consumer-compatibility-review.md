# KittenTTS 2 consumer compatibility review packet

Status: maintainer-approved native-encoding and isolated-word scope. Actual consumer integration remains unverified, no exact full asset hashes exist, and no publication authorization is recorded.

## Approved scope and contract

The maintainer approved `en-us:kitten2-v1` as the shared Pico/Nano contract only with full per-spelling parity, and `en-us:kitten2-v2` for Mini. The profile-specific native encoding identifiers are `kitten2-native-v1` and `kitten2-native-v2`. The typed asset stores a normalized spelling to a native phoneme string under explicit `phoneme_encoding` metadata. No token IDs are stored; generated token IDs remain evidence for vocabulary compatibility, not the asset's stored representation. Until actual consumer integration is verified, use is limited to isolated-word lookup and context-sensitive lookup must be bypassed.

The encoding identifiers are maintainer-approved. Candidate manifests record that decision separately from the still-pending actual-consumer validation.

## Evidence available

- `generators/kitten2/production.py` evaluates Pico and Nano independently for each v1 spelling and rejects result mismatches. It evaluates Mini separately for v2. A 1,144-distinct-input pilot showed Pico/Nano identical outputs; this is sample-bounded evidence, not full-inventory proof.
- `generators/kitten2/package.py` creates isolated typed candidates with an explicit encoding string, calls G2Lex verification and inspection, reopens each package through `g2lex.open`, checks every accepted key/value, confirms rejected keys are absent, and compares entry counts.
- Package unit tests exercise complete fixture round-trip and fail-closed behavior on tampered results or mismatched run manifests. Native offline 100-group end-to-end smokes reopened both candidate assets with 97 accepted keys per profile. These are format/reader checks, not model-consumer integration tests.
- The current frontend smoke test did not load eSpeak modules or a mapped eSpeak library. The candidate must not claim or inherit canonical eSpeak identity.

## Compatibility risks and unresolved contract

1. No downstream application or production lookup call site has been selected. The repository test proves G2Lex file readback, not that a KittenTTS consumer reads the asset, understands the encoding metadata, maps every stored symbol to the intended profile vocabulary, or handles misses correctly.
2. The normalized-key policy and collision behavior must match the actual consumer. A single stored normalized key cannot encode context-sensitive alternatives unless the consumer has a verified selection contract.
3. An isolated-word pronunciation may be unsuitable in sentence context, especially for heteronyms, contractions, punctuation, number expansion, abbreviations, names, stress changes, and word boundaries. Do not claim general-purpose text compatibility based on isolated-key round trips.
4. v1 is shared by Pico and Nano only if the full generated output and vocabulary mapping meet the per-spelling parity contract. The 1,144-input parity pilot does not establish parity for the complete inventory.
5. The native encoding identifiers and isolated-word policy are maintainer-approved. The accepted symbol set and fallback behavior still need to be verified against a pinned actual consumer before any broader compatibility claim.
6. No full candidate content hash, final manifest hash, or released consumer artifact is available to bind an approval.

## Required verification before approval

- Name and pin the actual consumer and exact version/commit. Document the lookup API, normalization order, encoding identifier, miss behavior, invalid-entry behavior, and whether lookups happen before or after context-sensitive processing.
- Prove all accepted outputs for the exact full run are representable by the pinned profile vocabulary. Check each spelling's output, token IDs, skipped/dropped evidence, and parity for Pico/Nano across all v1 groups. Reject unresolved case or variant collisions.
- Through the real G2Lex lookup path and actual consumer integration, compare native frontend behavior with lexicon lookup for all three models. Include the frozen, independently reviewed 200-or-more context cases, and show that the consumer bypasses lookup where context is required or enforce an explicitly narrower isolated-word contract.
- Test misses, rejected keys, malformed or unsupported values, normalization collisions, and exact typed asset metadata. Confirm runtime fallback and fail-closed behavior without mutating unrelated canonical datasets.
- Repeat generation and packing independently, bind the review to both exact asset byte/logical hashes and manifest hashes, and record reviewer/date, supported-use scope, limitations, and explicit decision.

## Current decision

The maintainer-approved encoding and isolated-word policy are recorded, but consumer compatibility is not yet demonstrated. The small typed-reader smoke does not satisfy end-to-end integration evidence. Keep candidates local and preserve the publication gate until actual consumer, vocabulary, fallback, context, and exact-hash checks are complete. Do not include or release `en-us:gold-expanded`, and do not use `en-us:gold-extended` as an asset ID.
