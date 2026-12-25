from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest

from generators.kitten2 import fetch_assets


def test_load_lock_pins_build_environment() -> None:
    lock = fetch_assets.load_lock(fetch_assets.LOCK_PATH)

    assert lock["reference_frontend"]["commit"] == "7dbd28f8d5183a2c1657675977813c91fb6d2c0c"
    assert lock["models"]["pico"]["phonemizer_version"] == "v1"
    assert lock["models"]["nano"]["phonemizer_version"] == "v1"
    assert lock["models"]["mini"]["phonemizer_version"] == "v2"


def test_load_lock_rejects_changed_dependency_lock(tmp_path: Path) -> None:
    lock_path = tmp_path / "upstream.lock.json"
    requirements_path = tmp_path / "requirements.lock"
    lock = {
        "schema_version": 1,
        "reference_frontend": {
            "requirements_lock": "requirements.lock",
            "requirements_lock_sha256": "0" * 64,
        },
        "models": {model: {} for model in fetch_assets.MODELS},
    }
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    requirements_path.write_text("torch==2.16.0\n", encoding="utf-8")

    with pytest.raises(fetch_assets.AssetError, match="dependency lock hash mismatch"):
        fetch_assets.load_lock(lock_path)


def test_load_lock_rejects_changed_notice(tmp_path: Path) -> None:
    lock_path = tmp_path / "upstream.lock.json"
    requirements_path = tmp_path / "requirements.lock"
    requirements_path.write_bytes(
        fetch_assets.LOCK_PATH.with_name("requirements.lock").read_bytes()
    )
    lock = json.loads(fetch_assets.LOCK_PATH.read_text(encoding="utf-8"))
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    (tmp_path / "NOTICES.md").write_text("changed notice", encoding="utf-8")

    with pytest.raises(fetch_assets.AssetError, match="license notice hash mismatch"):
        fetch_assets.load_lock(lock_path)


def test_checked_asset_path_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(fetch_assets.AssetError, match="unsafe asset path"):
        fetch_assets.checked_asset_path(tmp_path, "pico", "../outside")


def test_verify_file_rejects_integrity_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "asset.bin"
    path.write_bytes(b"not the pinned content")

    with pytest.raises(fetch_assets.AssetError, match="asset integrity mismatch"):
        fetch_assets.verify_file(path, {"size": 4, "sha256": hashlib.sha256(b"good").hexdigest()})


def test_fetch_file_verifies_before_installing(tmp_path: Path, monkeypatch) -> None:
    content = b"pinned content"
    destination = tmp_path / "nested" / "asset.bin"

    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self.close()

    monkeypatch.setattr(fetch_assets, "urlopen", lambda *_args, **_kwargs: Response(content))
    fetch_assets.fetch_file(
        "https://example.invalid/asset.bin",
        destination,
        {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()},
    )

    assert destination.read_bytes() == content


def test_v1_vocab_digest_is_shared_by_pico_and_nano() -> None:
    lock = fetch_assets.load_lock(fetch_assets.LOCK_PATH)

    assert (
        lock["models"]["pico"]["vocab_mapping_sha256"]
        == lock["models"]["nano"]["vocab_mapping_sha256"]
    )
