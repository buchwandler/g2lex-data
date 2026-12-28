from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from generators.kitten2.production import (
    _cached_result_key,
    _merge_model_records,
    _validate_frontend_result,
    run_production,
    shard_for,
)

LOCK_PATH = Path(__file__).parents[1] / "generators/kitten2/upstream.lock.json"


class FakeFrontend:
    def __init__(self, profile, _assets_dir: Path, _lock_path: Path) -> None:
        self.model = profile.model_keys[0]
        self.vocabulary = {"a": 0, "b": 1}
        self.calls = 0

    def generate(self, text: str) -> dict[str, object]:
        self.calls += 1
        phonemes = "a"
        return {
            "input": text,
            "status": "accepted",
            "reasons": [],
            "phonemes": phonemes,
            "reason": None,
            "chunks": [phonemes],
            "token_ids": [self.vocabulary[phonemes]],
            "fallback": [],
            "skipped": [],
            "dropped": [],
            "unsupported_symbols": [],
        }


def _inventory(tmp_path: Path) -> Path:
    inventory_path = tmp_path / "inventory.jsonl"
    records = [
        {
            "normalized_key": "alpha",
            "literal_spellings": ["Alpha"],
            "source_entry_count": 1,
            "source_evidence_categories": ["no_pronunciation"],
        },
        {
            "normalized_key": "beta",
            "literal_spellings": ["Beta"],
            "source_entry_count": 2,
            "source_evidence_categories": ["pronunciation"],
        },
    ]
    inventory_path.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
    inventory_sha = hashlib.sha256(inventory_path.read_bytes()).hexdigest()
    (tmp_path / "inventory-report.json").write_text(
        json.dumps({"inventory": {"file_sha256": inventory_sha, "logical_key_sha256": "fixture"}}),
        encoding="utf-8",
    )
    return inventory_path


def test_shard_assignment_is_stable_and_bounded() -> None:
    assert shard_for("alpha", 7) == shard_for("alpha", 7)
    assert 0 <= shard_for("alpha", 7) < 7
    with pytest.raises(ValueError, match="positive"):
        shard_for("alpha", 0)


def test_profile_merge_keeps_v1_and_v2_independent() -> None:
    def record(model: str, phonemes: str) -> dict[str, object]:
        return {
            "normalized_key": "beta",
            "literal_spellings": ["Beta"],
            "source_entry_count": 1,
            "source_evidence_categories": ["pronunciation"],
            "model": model,
            "spelling_results": [
                {
                    "input": "Beta",
                    "status": "accepted",
                    "reasons": [],
                    "phonemes": phonemes,
                    "token_ids": [0 if phonemes == "a" else 1],
                    "fallback": [],
                }
            ],
        }

    merged = _merge_model_records([record("pico", "a"), record("nano", "b"), record("mini", "a")])
    assert merged["profiles"]["v1"]["status"] == "rejected"
    assert merged["profiles"]["v1"]["reasons"] == ["key_collision", "profile_mismatch"]
    assert merged["profiles"]["v2"]["status"] == "accepted"
    assert merged["profiles"]["v2"]["phonemes"] == "a"


def test_run_is_resumable_and_never_authorizes_publication(tmp_path: Path) -> None:
    inventory_path = _inventory(tmp_path)
    output_dir = tmp_path / "candidate-run"
    cache_path = tmp_path / "cache.sqlite3"
    kwargs = {
        "assets_dir": tmp_path / "assets",
        "cache_path": cache_path,
        "shard_count": 3,
        "lock_path": LOCK_PATH,
        "frontend_factory": FakeFrontend,
    }

    report, _ = run_production(inventory_path, output_dir, **kwargs)

    assert report["publication_authorized"] is False
    assert report["artifact_class"] == "local-review-candidate"
    assert report["summary"]["v1"]["group_count"] == 2
    assert report["summary"]["v1"]["accepted_group_count"] == 2
    assert report["summary"]["v1"]["literal_spelling_evaluation_count"] == 4
    assert report["summary"]["v2"]["literal_spelling_evaluation_count"] == 2
    assert report["summary"]["v1"]["literal_spelling_count"] == 2
    assert report["summary"]["v1"]["policy_excluded_spelling_count"] == 0
    assert (output_dir / "results.jsonl").is_file()

    resumed_report, execution = run_production(inventory_path, output_dir, resume=True, **kwargs)
    assert resumed_report == report
    assert all(item["resumed_shards"] == 3 for item in execution["model_runs"].values())
    shard_index = shard_for("alpha", 3)
    marker = output_dir / "model-results" / "pico" / f"shard-{shard_index:04d}.jsonl"
    marker.write_text("corrupt\n", encoding="utf-8")
    report_after_repair, repaired = run_production(inventory_path, output_dir, resume=True, **kwargs)
    assert report_after_repair == report
    assert repaired["model_runs"]["pico"]["resumed_shards"] == 2
    assert repaired["model_runs"]["pico"]["groups"] > 0

    with pytest.raises(ValueError, match="fingerprint differs"):
        run_production(inventory_path, output_dir, resume=True, shard_count=4, **{k: v for k, v in kwargs.items() if k != "shard_count"})


def test_frontend_result_validation_rejects_bad_token_ids() -> None:
    result = {
        "input": "Word",
        "status": "accepted",
        "reason": None,
        "reasons": [],
        "chunks": ["a"],
        "phonemes": "a",
        "token_ids": [1],
        "fallback": [],
        "skipped": [],
        "dropped": [],
        "unsupported_symbols": [],
    }
    with pytest.raises(ValueError, match="token IDs"):
        _validate_frontend_result(result, "Word", {"a": 0, "b": 1})


def test_cache_identity_includes_runtime_and_generation_policy() -> None:
    lock = {"reference_frontend": {"commit": "commit", "requirements_lock_sha256": "requirements"}}
    identity = {
        "models": {"pico": {"revision": "one"}},
        "normalization": "nfc-v1",
        "generation_policy": "policy-v1",
        "runtime": {"torch": "1"},
    }
    original = _cached_result_key("pico", "Word", identity, lock)
    changed_runtime = {**identity, "runtime": {"torch": "2"}}
    changed_policy = {**identity, "generation_policy": "policy-v2"}
    assert original != _cached_result_key("pico", "Word", changed_runtime, lock)
    assert original != _cached_result_key("pico", "Word", changed_policy, lock)
