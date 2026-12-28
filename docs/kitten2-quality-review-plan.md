# KittenTTS 2 quality review plan

Status: the sampling and threshold protocol is frozen after explicit maintainer approval in the task-0024 chat. Independent reference editions and reviewer assignments remain pending; no quality results or quality approval are recorded. Publication remains unauthorized.

## Scope and input identity

- Profiles: `en-us:kitten2-v1` (Pico and Nano) and `en-us:kitten2-v2` (Mini).
- Approved input inventory: direct LexHint extraction, inventory SHA-256 `c27ade1caccc2e7a76e83e5e8c933bd1100152ea0dc7583a5d7d001779913ebc`; matching inventory-report SHA-256 `4667665789730352695bb32a717fd9c7bff5245a115c2c4b7b6fb2d5f0eb5f15`.
- Source inventory population: 1,355,419 normalized groups, 1,389,991 literal spellings, and 1,491,927 source rows.
- Frontend/model locks: `generators/kitten2/upstream.lock.json` SHA-256 `824a777ae362b1b3d91db49bd85277bd59a6797df1bf855a32e715e2493a2919`; requirements lock SHA-256 `88261a88530301fb4f3f03ad3a2571f6b7aa8516014d5def9b526f570a511929`.
- No complete result set, accepted/rejected population, typed asset, content hash, or quality metric exists yet.

## Frozen sampling protocol

The maintainer approved deterministic sampling before full results are inspected. The sample does not select or alter dataset eligibility.

1. For each profile, form the accepted normalized-group population after the complete deterministic run. Rank each key by `SHA256(b"kitten2-quality-sample-v1\0" + profile_utf8 + b"\0" + normalized_key_utf8)`. Select the lowest 2,000 ranks, breaking any hash tie by UTF-8 key order, or all accepted groups if fewer. Record the full population size, selected keys, ranks, overlap, and inclusion probability `min(2000, N) / N`.
2. For each profile (`v1` or `v2`), form the difficult accepted set from the union of five objective strata. Use these exact ASCII names in priority order: `multi-literal` for more than one literal spelling; `uppercase` when any literal spelling contains at least two characters for which Python `str.isupper()` is true; `punctuation-number` when any literal contains a code point whose Python `unicodedata.category()` begins with `P` or `N`; `extreme-length` when `len(normalized_key)` is at most 4 or at least 17; and `frontend-fallback` when any spelling's profile result has a nonempty `fallback` list under a model result. Rank each stratum with `SHA256(b"kitten2-quality-difficult-v1\0" + stratum_ascii + b"\0" + profile_utf8 + b"\0" + normalized_key_utf8)`, selecting up to 100 not-yet-selected groups per stratum. Fill any remaining places up to 500 from remaining union members ranked with `SHA256(b"kitten2-quality-difficult-fill-v1\0" + profile_utf8 + b"\0" + normalized_key_utf8)`. Break ties by UTF-8 key order. Select all if the union contains fewer than 500 groups. Keep this sample separate from representative accuracy estimates and report membership and overlap for every stratum.
3. For each profile, rank rejected normalized groups with `SHA256(b"kitten2-quality-rejected-v1\0" + profile_utf8 + b"\0" + normalized_key_utf8)`. Select the lowest 300, or all if fewer, breaking ties by UTF-8 key order. Report rejection reasons and downstream fallback behavior separately from pronunciation accuracy.
4. Include high-impact regression fixtures and independently assembled names, loanwords, heteronyms, acronyms, abbreviations, punctuation, digits, apostrophes, hyphens, mixed case, and long inputs. Do not change membership after seeing model output.
5. For all samples, preserve the normalized key, literal spellings, run/profile identity, model result and fallback evidence, reference source/version, adjudication, evaluator, and disposition. Keep raw records local until source-use and distribution review permits otherwise.

Report source-evidence categories, observed case-sensitive output differences, rejection/collision reasons, and fallback status for all selected groups. The five difficult-sample selectors above are mechanical and frozen. Frequency strata are excluded because no independently licensed, versioned frequency source is approved. Names, loanwords, heteronyms, and other manually identified high-impact cases belong in the separate pre-frozen context suite, not a post-result change to the 500-group sample.

## Reference, scoring, and decision fields

An independent reviewer must approve the reference sources and exact editions. CMUdict-derived frontend material is not by itself independent evidence of correctness. Reviewers must set dialect, acceptable variants, stress policy, native-symbol comparison method, reference coverage rules, and qualifications before scoring.

Record exact pronunciation agreement, acceptable-variant rate, stress errors, critical errors, and unknown/unreviewable cases. Compute phoneme error rate only after approving a compatible symbol mapping. Report denominators, per-stratum results, and Wilson intervals for proportions where the sampling design supports them. Do not combine targeted oversamples into an unweighted population estimate.

The maintainer approved these starting gates: at least 98% acceptable pronunciation on the representative accepted sample, at least 95% on the targeted difficult accepted sample, zero unresolved critical systematic defects, and at least 95% accepted coverage of each profile's predeclared eligible-group population. Report ineligible source groups separately with reason counts and require a reviewed exception for any exclusion that materially affects coverage. Report Wilson intervals and denominators; do not silently substitute interval bounds for the approved point thresholds. Failed thresholds require a policy/version change, rebuild, and re-review, not a threshold adjustment after observing outcomes.

## Context and consumer compatibility

Prepare at least 200 independently reviewed sentences or phrases covering heteronyms, contractions, punctuation, numbers, abbreviations, names, stress changes, word boundaries, and missing keys. Compare native frontend behavior without the lexicon against actual lookup integration for Pico, Nano, and Mini. Record exact phoneme/token differences and classify context-dependent differences separately from regressions. Confirm that the consumer bypasses or safely handles isolated-word entries when context controls pronunciation. No audio-quality benefit is claimed by this lexicon review.

## Current blockers and packet completion

- Independent reference editions, named reviewers, dialect/variant rules, and the context-case list still need to be recorded before scoring.
- No complete offline result or exact typed asset hash exists yet, so sample records, metrics, and final hash-bound decisions cannot yet be produced.
- No actual production consumer integration evidence exists beyond the small typed-reader smoke check; the approved interim scope is isolated-word use with context-sensitive lookup bypass.
- The direct inventory and eligibility policy are approved; full-run results have not yet been produced.

Before scoring, record the independent reference editions, reviewer identities, dialect and acceptable-variant policy, and frozen context cases. After two full reproducible builds, bind the completed packet to each exact asset byte/logical hash, manifest hash, run fingerprint, sample record set, reviewer/date, metrics, limitations, and explicit pass/fail decision. Until those records exist, this frozen protocol is not a quality approval and does not authorize publication.
