from __future__ import annotations

from generators.kitten2.cache import GenerationCache
from generators.kitten2.generate import _generate_group, _spelling_result, run_pilot
from generators.kitten2.profiles import PROFILES
from generators.kitten2.source import InputSpelling, InventoryScan, WordGroup


def _lock() -> dict[str, object]:
    models = {
        name: {
            "phonemizer_version": version,
            "vocab_mapping_sha256": f"{name}-vocab",
            "files": {"g2p/model.safetensors": {"sha256": f"{name}-asset"}},
        }
        for name, version in (("pico", "v1"), ("nano", "v1"), ("mini", "v2"))
    }
    return {
        "generator_schema_version": 1,
        "reference_frontend": {
            "repository": "https://example.invalid/KittenTTS.git",
            "commit": "frontend-commit",
            "requirements_lock_sha256": "requirements-hash",
        },
        "models": models,
    }


class _DifferentCaseFrontend:
    def generate(self, input_text: str) -> dict[str, object]:
        phonemes = input_text.upper() if input_text[0].isupper() else input_text
        return {
            "input": input_text,
            "status": "accepted",
            "reason": None,
            "reasons": [],
            "phonemes": phonemes,
            "chunks": [phonemes],
            "fallback": [],
            "skipped": [],
            "dropped": [],
            "unsupported_symbols": [],
        }


class _FailingFrontend:
    calls = 0

    def generate(self, input_text: str) -> dict[str, object]:
        self.calls += 1
        raise RuntimeError("temporary frontend failure")


def test_normalized_key_collision_is_quarantined(tmp_path) -> None:
    group = WordGroup(
        "word",
        "simple_word",
        (InputSpelling("Word", 1, ()), InputSpelling("word", 1, ())),
    )
    record, _, _ = _generate_group(
        group,
        profile=PROFILES["v1"],
        frontend=_DifferentCaseFrontend(),
        cache=GenerationCache(tmp_path / "cache.sqlite3"),
        lock=_lock(),
        source_inventory_sha256="inventory-hash",
    )

    assert record["status"] == "rejected"
    assert record["reason"] == "key_collision"
    assert record["phonemes"] is None
    assert "key_collision" in record["reasons"]


def test_frontend_errors_are_not_cached(tmp_path) -> None:
    frontend = _FailingFrontend()
    cache = GenerationCache(tmp_path / "cache.sqlite3")

    for _ in range(2):
        result, was_cached = _spelling_result(
            input_text="word",
            profile=PROFILES["v1"],
            frontend=frontend,
            cache=cache,
            lock=_lock(),
            source_inventory_sha256="inventory-hash",
        )
        assert result["reason"] == "frontend_error"
        assert was_cached is False

    assert frontend.calls == 2


def test_pilot_jsonl_is_deterministic_across_cache_reuse(tmp_path, monkeypatch) -> None:
    import generators.kitten2.generate as pilot

    group = WordGroup("word", "simple_word", (InputSpelling("word", 1, ()),))
    scan = InventoryScan(
        {
            "inventory_sha256": "inventory-hash",
            "source_entry_count": 1,
            "pilot_selected_key_count": 1,
        },
        (group,),
    )
    monkeypatch.setattr(
        pilot, "load_source_inventory", lambda **_kwargs: ({"source": "fixture"}, scan)
    )
    monkeypatch.setattr(pilot, "load_lock", lambda _path: _lock())
    monkeypatch.setattr(pilot, "verify_assets", lambda *_args: None)
    monkeypatch.setattr(pilot, "_dependency_versions", lambda: {"kittenml": "fixture"})

    class Frontend:
        def __init__(self, *_args) -> None:
            pass

        def generate(self, input_text: str) -> dict[str, object]:
            return {
                "input": input_text,
                "status": "accepted",
                "reason": None,
                "reasons": [],
                "phonemes": "wɜːd",
                "chunks": ["wɜːd"],
                "fallback": [],
                "skipped": [],
                "dropped": [],
                "unsupported_symbols": [],
            }

    monkeypatch.setattr(pilot, "NativeFrontend", Frontend)
    cache_path = tmp_path / "cache.sqlite3"
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"

    first, _ = run_pilot(
        profiles=(PROFILES["v1"],),
        assets_dir=tmp_path / "assets",
        cache_path=cache_path,
        output_dir=first_dir,
        pilot_size=1,
    )
    second, _ = run_pilot(
        profiles=(PROFILES["v1"],),
        assets_dir=tmp_path / "assets",
        cache_path=cache_path,
        output_dir=second_dir,
        pilot_size=1,
    )

    assert (first_dir / "pilot-v1.jsonl").read_bytes() == (
        second_dir / "pilot-v1.jsonl"
    ).read_bytes()
    assert first["profiles"]["v1"]["cache_misses"] == 1
    assert second["profiles"]["v1"]["cache_hits"] == 1
    assert second["reference_parity"] == "independent_validation_pending"
    assert second["publication_authorized"] is False


def test_pilot_validates_source_before_model_assets(tmp_path, monkeypatch) -> None:
    import generators.kitten2.generate as pilot

    events = []
    scan = InventoryScan(
        {"inventory_sha256": "empty-inventory", "source_entry_count": 0, "pilot_selected_key_count": 0},
        (),
    )
    monkeypatch.setattr(
        pilot,
        "load_source_inventory",
        lambda **_kwargs: (events.append("source") or {"source": "fixture"}, scan),
    )
    monkeypatch.setattr(pilot, "load_lock", lambda _path: _lock())
    monkeypatch.setattr(pilot, "verify_assets", lambda *_args: events.append("assets"))
    monkeypatch.setattr(pilot, "_dependency_versions", lambda: {"kittenml": "fixture"})

    class Frontend:
        def __init__(self, *_args) -> None:
            events.append("frontend")

    monkeypatch.setattr(pilot, "NativeFrontend", Frontend)
    run_pilot(
        profiles=(PROFILES["v1"],),
        assets_dir=tmp_path / "assets",
        cache_path=tmp_path / "cache.sqlite3",
        output_dir=tmp_path / "pilot",
        pilot_size=0,
    )

    assert events == ["source", "assets", "frontend"]


def test_verify_source_only_skips_frontend_generation(monkeypatch, capsys) -> None:
    import json
    import sys

    import generators.kitten2.generate as pilot

    received = {}
    scan = InventoryScan({"inventory_sha256": "verified-inventory"}, ())

    def load_source_inventory(**kwargs):
        received.update(kwargs)
        return {"source": "fixture"}, scan

    monkeypatch.setattr(pilot, "load_source_inventory", load_source_inventory)
    monkeypatch.setattr(
        pilot,
        "run_pilot",
        lambda **_kwargs: (_ for _ in ()).throw(AssertionError("frontend generation started")),
    )
    monkeypatch.setattr(sys, "argv", ["generate", "--verify-source-only"])

    assert pilot.main() == 0
    assert received["pilot_size"] == 0
    assert json.loads(capsys.readouterr().out)["verified"] is True
