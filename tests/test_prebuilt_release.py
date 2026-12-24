from __future__ import annotations

import shutil
from types import SimpleNamespace

import pytest

from g2lex_data.build import build_one
from g2lex_data.catalog import build_catalog
from g2lex_data.common import ASSET_DIR, CATALOG_PATH
from g2lex_data.config import ROOT, load_config
from g2lex_data.release import prepare_release
from g2lex_data.validate import validate_one


@pytest.fixture(autouse=True)
def clean_outputs() -> None:
    shutil.rmtree(ROOT / "build", ignore_errors=True)
    shutil.rmtree(ROOT / "dist", ignore_errors=True)
    CATALOG_PATH.unlink(missing_ok=True)


def _demo_records():
    return [load_config().asset(identifier) for identifier in ("de-de:demo", "en-us:demo-cmu")]


def test_prebuilt_release_does_not_call_build(monkeypatch) -> None:
    records = _demo_records()
    for record in records:
        build_one(record, data_version="2026.09.test")

    def fail_build(*args, **kwargs):
        raise AssertionError("prebuilt release called build")

    monkeypatch.setattr("g2lex_data.release.build", fail_build)
    release_dir = prepare_release(
        "2026.09.test", ids=[record.id for record in records], from_build=True
    )

    assert release_dir.is_dir()
    assert (release_dir / "catalog.json").is_file()


def test_prebuilt_release_rejects_missing_asset() -> None:
    record = _demo_records()[0]
    build_one(record, data_version="2026.09.test")
    (ASSET_DIR / record.asset_name).unlink()

    with pytest.raises(FileNotFoundError, match="missing asset"):
        prepare_release("2026.09.test", ids=[record.id], from_build=True)


def test_prebuilt_release_rejects_mixed_versions() -> None:
    records = _demo_records()
    build_one(records[0], data_version="2026.09.12")
    build_one(records[1], data_version="2026.09.13")

    with pytest.raises(ValueError, match="manifest data version mismatch"):
        prepare_release("2026.09.12", ids=[record.id for record in records], from_build=True)


def test_offline_validation_does_not_resolve_external_source(monkeypatch) -> None:
    record = _demo_records()[0]
    build_one(record, data_version="test")
    monkeypatch.setattr(
        "g2lex_data.validate.resolve_source",
        lambda record: (_ for _ in ()).throw(AssertionError("source was resolved")),
    )

    validate_one(record, verify_source=False, verify_transform=False)


def test_catalog_rejects_manifest_version_mismatch() -> None:
    record = _demo_records()[0]
    build_one(record, data_version="2026.09.12")

    with pytest.raises(ValueError, match="manifest data version mismatch"):
        build_catalog("2026.09.13", ids=[record.id])


@pytest.mark.parametrize("field", ["library_sha256", "data_sha256", "version"])
def test_generator_identity_rejects_mixed_shards(monkeypatch, field: str) -> None:
    from g2lex_data import validate as validate_module

    records = [
        SimpleNamespace(
            id="aa:espeak", source_provider="g2lex-assets", manifest_name="aa.manifest.json"
        ),
        SimpleNamespace(
            id="bb:espeak", source_provider="g2lex-assets", manifest_name="bb.manifest.json"
        ),
    ]
    generator = {"version": "1", "git_revision": "r", "library_sha256": "l", "data_sha256": "d"}
    manifests = {
        "aa.manifest.json": {"transform": {"inputs": {"generator": generator}}},
        "bb.manifest.json": {"transform": {"inputs": {"generator": {**generator, field: "other"}}}},
    }
    monkeypatch.setattr(validate_module, "read_json", lambda path: manifests[path.name])

    with pytest.raises(ValueError, match="generator identity differs"):
        validate_module.validate_espeak_generator_consistency(records)



def test_expanded_release_stages_notices_and_rejects_pending_review(
    monkeypatch, tmp_path
) -> None:
    import json

    from g2lex_data import release as release_module

    record = load_config().asset("en-us:gold-expanded")
    root = tmp_path / "root"
    docs = root / "docs/en-us-gold-expansion"
    docs.mkdir(parents=True)
    files = {
        "LICENSE": "Apache test license\\n",
        "ATTRIBUTION.md": "Exact upstream attribution\\n",
        "NOTICE-en-us-gold-expanded.md": "Asset-specific notice\\n",
    }
    (root / "LICENSE").write_text(files["LICENSE"], encoding="utf-8")
    for name in ("ATTRIBUTION.md", "NOTICE-en-us-gold-expanded.md"):
        (docs / name).write_text(files[name], encoding="utf-8")

    assets = tmp_path / "assets"
    manifests = tmp_path / "manifests"
    reports = tmp_path / "reports"
    dist = tmp_path / "dist"
    catalog_path = tmp_path / "catalog.json"
    for directory in (assets, manifests, reports):
        directory.mkdir()
    asset_path = assets / record.asset_name
    asset_path.write_bytes(b"expanded candidate")
    manifest_path = manifests / record.manifest_name
    manifest = {
        "asset": {"name": record.asset_name, "sha256": "0" * 64},
        "sidecars": {},
        "capabilities": {"pronunciation_resolution": {"status": "unavailable"}},
        "transform": {
            "quality_status": "sample_review_pending",
            "license_status": "upstream_review_required_before_publication",
        },
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.setattr(release_module, "ROOT", root)
    monkeypatch.setattr(release_module, "ASSET_DIR", assets)
    monkeypatch.setattr(release_module, "MANIFEST_DIR", manifests)
    monkeypatch.setattr(release_module, "REPORT_DIR", reports)
    monkeypatch.setattr(release_module, "DIST_DIR", dist)
    monkeypatch.setattr(release_module, "CATALOG_PATH", catalog_path)
    monkeypatch.setattr(release_module, "validate_prebuilt_set", lambda **_kwargs: None)
    monkeypatch.setattr(release_module, "validate_espeak_generator_consistency", lambda _records: None)
    monkeypatch.setattr(release_module, "validate_all", lambda **_kwargs: None)

    def write_catalog(_version, ids=None):
        catalog_path.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(release_module, "build_catalog", write_catalog)
    with pytest.raises(ValueError, match="review gates are not passed"):
        prepare_release("2026.10.test", ids=[record.id], from_build=True)

    manifest["transform"] = {
        "quality_status": "quality_review_passed",
        "license_status": "publication_review_approved",
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    release_dir = prepare_release("2026.10.test", ids=[record.id], from_build=True)
    for name, content in files.items():
        assert (release_dir / name).read_text(encoding="utf-8") == content
    release = json.loads((release_dir / "release.json").read_text(encoding="utf-8"))
    assert {item["name"] for item in release["files"]} >= set(files)
