# Runtime regression fixture: current public v1 asset

Captured for Taskledger task-0027 on 2026-12-30. This records the current public compatibility failure; it is not release approval.

## Bound environment

- Catalog release: `data-2026.12.24`
- Dataset: `en-us:gold-expanded`, data version `2026.12.24`
- Public asset SHA-256: `ab55d6f587f1dae6291ca20bdc2cf68aa6533d886651b67842d1f8982171ea62`
- Runtime: Python 3.13.17, KokoroG2P 0.9.21, Lexphon 0.2.6, PyKokoro 0.10.16
- Isolated downloaded data home: `/tmp/g2lex-data-review-public`

The asset hash was recomputed from the downloaded current catalog artifact. The user data home was not changed.

## Reproduction

```python
from lexphon import DataStore
from kokorog2p.en.g2p import EnglishG2P

store = DataStore("/tmp/g2lex-data-review-public")
EnglishG2P(
    language="en-us",
    use_spacy=False,
    store=store,
    lexicons=("gold-expanded",),
)
```

Observed result:

```text
ValueError: en-us:gold-expanded requires layered asset contract version 2
```

The same runtime opens `en-us:gold` from the same isolated store and phonemizes `CD52` as `sˌidˈi fˈɪfti tˈu`. This isolates the failure to the currently published combined v1 `gold-expanded` asset, which the v2-aware consumer rejects.

## Candidate status, separate from the public failure

The existing task-0026-v2 review-store asset hash is `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`. It loads with this consumer. The known `CD52` model-validity issue remains unresolved and is not hidden by this fixture. Candidate pronunciation, quality, listening and licensing gates remain pending. Do not publish from this evidence alone.
