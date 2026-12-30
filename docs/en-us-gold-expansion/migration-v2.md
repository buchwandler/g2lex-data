# Migration guide for the future layered replacement

This guide applies only after a v2 release has been published. The current candidate is not approved for installation or publication.

## Before upgrading

The published `data-2026.12.24` release is immutable and remains available as historical data. Do not overwrite that release or copy its legacy combined `en-us:gold-expanded` file into a v2 install. A v2-aware KokoroG2P intentionally rejects the combined v1 format rather than guessing that it is a generated layer.

Upgrade KokoroG2P to a release that supports layered contract v2 (minimum version declared in the manifest, currently `0.9.21`) before installing the replacement. Older consumers cannot interpret the generated-only asset.

## Install and verify after publication

Install the baseline and replacement layers from the published catalog, then verify both IDs:

```bash
lexphon data install en-us:gold en-us:gold-expanded
lexphon data verify en-us:gold en-us:gold-expanded
```

The default `get_g2p("en-us")` source remains `gold-expanded`. Explicit `lexicons="gold"` continues to select only the original baseline. Explicit source ordering, user overrides, `lexicons=()` and fallback controls retain their existing semantics. The separate LexHint source remains an explicit IPA source and is not substituted for generated output.

The runtime resolves the reviewed lexical-token exception, the original gold exact/morphology layer, the generated-only layer, and then existing fallback. The `unlived` exception applies to one token in standalone or sentence context and never overrides an exact baseline entry.

## Troubleshooting

- A v1 combined asset or absent layer contract produces an explicit contract-v2 error. Upgrade the consumer and reinstall/verify the future catalog entry.
- A baseline identity or sidecar hash error means the installed layers do not form the reviewed build. Reinstall both IDs from the same catalog release and verify again.
- Do not use a generated-only file as a standalone replacement for `en-us:gold`; both assets are required by the contract.
- If the future release has not passed quality, listening, licensing and owner-publication gates, continue using the currently supported release and do not install a candidate build.
