from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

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



def test_verify_frontend_source_checks_locked_package_and_files(tmp_path, monkeypatch) -> None:
    package_root = tmp_path / "site-packages" / "kittenml"
    package_root.mkdir(parents=True)
    source_path = package_root / "frontend.py"
    source_bytes = b"locked frontend source"
    source_path.write_bytes(source_bytes)
    digest = hashlib.sha256(source_bytes).hexdigest()
    lock = {
        "reference_frontend": {
            "package": "kittenml",
            "package_version": "0.9.9",
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
            "frontend_source_files": {
                "kittenml/frontend.py": {"size": len(source_bytes), "sha256": digest}
            },
        }
    }
    monkeypatch.setattr(fetch_assets.importlib.metadata, "version", lambda _package: "0.9.9")
    monkeypatch.setattr(
        fetch_assets.importlib.util,
        "find_spec",
        lambda _package: SimpleNamespace(submodule_search_locations=[str(package_root)]),
    )

    identity = fetch_assets.verify_frontend_source(lock)

    assert identity["package"] == "kittenml"
    assert identity["version"] == "0.9.9"
    assert identity["source_files"]["kittenml/frontend.py"] == {
        "size": len(source_bytes),
        "sha256": digest,
    }


def test_verify_frontend_source_rejects_changed_locked_file(tmp_path, monkeypatch) -> None:
    package_root = tmp_path / "site-packages" / "kittenml"
    package_root.mkdir(parents=True)
    (package_root / "frontend.py").write_bytes(b"changed frontend source")
    lock = {
        "reference_frontend": {
            "package": "kittenml",
            "package_version": "0.9.9",
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
            "frontend_source_files": {
                "kittenml/frontend.py": {"size": 1, "sha256": "0" * 64}
            },
        }
    }
    monkeypatch.setattr(fetch_assets.importlib.metadata, "version", lambda _package: "0.9.9")
    monkeypatch.setattr(
        fetch_assets.importlib.util,
        "find_spec",
        lambda _package: SimpleNamespace(submodule_search_locations=[str(package_root)]),
    )

    with pytest.raises(fetch_assets.AssetError, match="frontend source integrity mismatch"):
        fetch_assets.verify_frontend_source(lock)


def test_offline_cli_never_requests_network_for_missing_assets(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(fetch_assets, "load_lock", lambda _path: {"reference_frontend": {}})
    monkeypatch.setattr(
        fetch_assets,
        "verify_frontend_source",
        lambda _lock: {"package": "kittenml", "version": "0.9.9", "source_files": {}},
    )
    monkeypatch.setattr(
        fetch_assets,
        "verify_assets",
        lambda *_args: (_ for _ in ()).throw(fetch_assets.AssetError("missing asset: fixture")),
    )
    monkeypatch.setattr(
        fetch_assets,
        "urlopen",
        lambda *_args, **_kwargs: pytest.fail("offline mode attempted a network request"),
    )
    monkeypatch.setattr(
        sys, "argv", ["fetch-assets", "--offline", "--assets-dir", str(tmp_path)]
    )

    assert fetch_assets.main() == 1
    assert "missing asset: fixture" in capsys.readouterr().err
