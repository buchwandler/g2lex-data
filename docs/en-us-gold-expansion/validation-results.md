# Expansion validation results

These results describe the unpublished `en-us:gold-expanded` candidate built from data version `2026.12.23`. They are technical evidence, not pronunciation-quality or licensing approval.

## Inventory and final dispositions

The pinned LexHint `2026.09.09` English native/dictionary inventory contains 1,491,927 entry records, 1,389,991 literal forms, and 1,355,419 normalized keys. The bound provenance sidecar has 1,374,675 records: all inventory keys plus 19,256 legacy-only baseline keys covering 38,520 asset-key forms.

Among the LexHint keys, 159,155 already had effective baseline pronunciations. The transform added 394,522 keys:

| Final disposition | Inventory keys |
| --- | ---: |
| Added from US-tagged IPA | 10,551 |
| Added from neutral IPA | 12,091 |
| Added from mixed US and neutral IPA | 21 |
| Added from eSpeak-NG generation | 371,859 |
| Existing baseline values | 159,155 |
| Unresolved generated-IPA conversion failure | 801,742 |
| **Total LexHint keys** | **1,355,419** |

The 20,233 source-IPA conversion failures remain recorded even when eSpeak-NG supplied a usable replacement. eSpeak-NG returned IPA for every fallback attempt. There were no eSpeak runtime generation failures. The 801,742 unresolved keys are cases where generated IPA was available but the pinned KokoroG2P codec rejected it under the strict loss-prevention policy. They do not count as pronunciation coverage.

LexHint pronunciation coverage is 553,677 keys, including 159,155 existing values and 394,522 additions. The separate legacy-only baseline rows add 19,256 covered keys, for 572,933 covered keys across the full sidecar. Accounting completeness and pronunciation coverage are separate.

The transform report and per-key sidecar retain exact failure reasons. Common generated-IPA codec rejection reasons include `ː` (343,096 keys), `<whitespace>ː` (159,786), `<whitespace>` (126,783), `ʲː` (40,090), `ɐː` (34,838), `ɐ` (29,767), and `ʲ` (19,107). These are counts of complete reason strings, not additive counts for individual symbols. The sidecar also records source-IPA failures, original IPA, source references, and the generation trigger.

## Quality evaluation status

The fixed sample packet is [`quality-sample-v1.json`](quality-sample-v1.json), bound to asset SHA-256 `4d0e676bfbeabe57861744929186e4ec04e0983eda1e78f82f9b8798470cf7e8` and sidecar SHA-256 `b218a5915ea6a45b14683e9ae24431218a7534df06c582f8790188d568aff21d`.

It contains 321 deterministic random selections: 100 US-tagged IPA, 100 neutral-only IPA, 21 mixed US/neutral IPA, and 100 generated. Its selection digest is `65ff5b147704af2a69a6b63907cb72febcdc2cd99c1d5295adb807c472ebd06c`. The fixed challenge set has 26 present keys covering heteronyms, compound stress, names, and irregular forms, including `unlived`. Selected source evidence, output values, and sidecar-record hashes are stored before judgments.

No qualified human reviewer has recorded judgments. Every sample remains `not_reviewed`; the 95% per-stratum acceptance threshold and zero-critical-error challenge threshold have not been evaluated. Quality status remains `sample_review_pending`. Generated values, including `unlived`, remain generated and unreviewed.

## Baseline preservation and reproducibility

A complete effective-value comparison against `en-us:gold` found:

- Baseline exact keys: 356,764.
- Expanded exact keys: 751,286.
- Added exact keys: 394,522.
- Missing baseline keys: 0.
- Changed baseline values, aliases, selectors, or ordering: 0.

Two final builds with the same code, source pins, and data version produced identical asset and sidecar hashes:

| Artifact | SHA-256 | Size |
| --- | --- | ---: |
| Expanded G2Lex asset | `4d0e676bfbeabe57861744929186e4ec04e0983eda1e78f82f9b8798470cf7e8` | 9,658,540 bytes |
| Asset-bound provenance sidecar | `b218a5915ea6a45b14683e9ae24431218a7534df06c582f8790188d568aff21d` | 76,710,512 bytes |

The asset logical SHA-256 is `1ca79aa21c8cee0349e5972d99dd70ff9be071c3a108f3732a0a00b1247a4705`. Sidecar verification, prebuilt validation, source-pin verification, and local catalog validation passed. The source selector in the manifest is exact: dataset `2026.09.09`, native/dictionary, schema 10.

## Runtime compatibility

The installed released versions were G2Lex `0.1.10` and Lexphon `0.2.5`. The expanded asset installed and passed Lexphon's offline integrity verification through a local HTTP release fixture. Lexphon `0.2.5` cannot phonemize this candidate: it rejects the asset's `kokoro-v1` pronunciation encoding as unsupported. The candidate's encoding was not relabeled or changed to bypass that contract. Direct G2Lex opening and lookup work, and the complete direct G2Lex baseline comparison passed.

A separate compatible `en-us:demo-cmu` release fixture installed and verified with the same released G2Lex/Lexphon versions. Lexphon returned `hello` → `həˈloʊ`, `world` → `ˈwɝld`, and `read` → `ˈɹid`. This confirms the released installer and lookup path for a supported encoding, but it does not resolve Lexphon lookup compatibility for the expanded Kokoro asset.

## Resource and lookup measurements

The two final expansion builds took 452.73 seconds with 468,564 KiB peak RSS and 460.07 seconds with 470,604 KiB peak RSS. The expanded asset is 9,658,540 bytes; its sidecar is 76,710,512 bytes. The baseline asset is 4,667,412 bytes.

A warm-cache G2Lex microbenchmark used seven rounds over the same deterministic sample of 2,048 baseline keys, with 20,480 lookups per round. Median lookup times were 1.495 seconds for baseline and 1.528 seconds for expanded, a 1.022x time ratio (about 2.2% slower). Median open plus key-count-access times were 3.78 ms and 8.64 ms respectively. These measurements describe this local fixture and workload, not general production latency.

## Release gates

The manifest retains `quality_status: sample_review_pending` and `license_status: upstream_review_required_before_publication`. Combined-source terms and publication attribution still require review. No immutable release was assembled. Human pronunciation review, Lexphon lookup support for `kokoro-v1`, and combined licensing/publication approval remain outstanding; release publication remains blocked.
