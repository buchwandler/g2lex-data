from __future__ import annotations

import pytest

from generators.kitten2.cache import GenerationCache, cache_key
from generators.kitten2.profiles import PROFILES


def _lock() -> dict[str, object]:
    g2p = {"g2p/model.safetensors": {"sha256": "asset-hash"}}
    models = {
        model: {
            "phonemizer_version": "v1",
            "vocab_mapping_sha256": "vocab-hash",
            "files": g2p,
        }
        for model in ("pico", "nano")
    }
    models["mini"] = {
        "phonemizer_version": "v2",
        "vocab_mapping_sha256": "v2-vocab-hash",
        "files": g2p,
    }
    return {
        "generator_schema_version": 1,
        "reference_frontend": {
            "commit": "frontend-commit",
            "requirements_lock_sha256": "requirements-hash",
        },
        "models": models,
    }


def test_cache_key_tracks_exact_input_and_profile() -> None:
    lock = _lock()
    v1_key = cache_key(
        lock=lock,
        profile=PROFILES["v1"],
        input_text="Word",
        source_inventory_sha256="inventory-hash",
    )
    changed_case = cache_key(
        lock=lock,
        profile=PROFILES["v1"],
        input_text="word",
        source_inventory_sha256="inventory-hash",
    )
    v2_key = cache_key(
        lock=lock,
        profile=PROFILES["v2"],
        input_text="Word",
        source_inventory_sha256="inventory-hash",
    )

    assert len({v1_key, changed_case, v2_key}) == 3


def test_cache_commits_canonical_payload_and_rejects_conflicts(tmp_path) -> None:
    cache = GenerationCache(tmp_path / "generation.sqlite3")
    payload = {"input": "word", "status": "accepted", "phonemes": "wɜːd"}

    cache.put("key", "v1", "word", payload)
    assert cache.get("key", "word") == payload
    cache.put("key", "v1", "word", payload)

    with pytest.raises(ValueError, match="conflicting result"):
        cache.put("key", "v1", "word", {**payload, "phonemes": "different"})

    with pytest.raises(ValueError, match="collision"):
        cache.get("key", "Word")
    cache.close()
    reopened = GenerationCache(tmp_path / "generation.sqlite3")
    assert reopened.get("key", "word") == payload
    reopened.close()
