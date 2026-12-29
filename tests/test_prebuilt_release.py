from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import g2lex_data.build as build_module
import g2lex_data.catalog as catalog_module
import g2lex_data.common as common_module
import g2lex_data.release as release_module
import g2lex_data.validate as validate_module
from g2lex_data.build import build_one
from g2lex_data.catalog import build_catalog
from g2lex_data.common import ASSET_DIR
from g2lex_data.config import load_config
from g2lex_data.release import prepare_release
from g2lex_data.validate import validate_one


@pytest.fixture(autouse=True)
def isolate_output_paths(tmp_path, monkeypatch) -> None:
    build_dir = tmp_path / "build"
    paths = {
        "BUILD_DIR": build_dir,
        "ASSET_DIR": build_dir / "assets",
        "MANIFEST_DIR": build_dir / "manifests",
        "REPORT_DIR": build_dir / "reports",
        "CATALOG_PATH": tmp_path / "catalog.json",
        "DIST_DIR": tmp_path / "dist",
    }
    for module in (common_module, build_module, catalog_module, release_module, validate_module):
        for name, value in paths.items():
            if hasattr(module, name):
                monkeypatch.setattr(module, name, value)
    build_catalog_original = build_catalog
    validate_catalog_original = validate_module.validate_catalog

    def build_catalog_to_temp(*args, **kwargs):
        kwargs.setdefault("output", paths["CATALOG_PATH"])
        return build_catalog_original(*args, **kwargs)

    def validate_catalog_in_temp(path=None, *, ids=None):
        catalog_path = paths["CATALOG_PATH"] if path is None else path
        return validate_catalog_original(catalog_path, ids=ids)

    monkeypatch.setattr(catalog_module, "build_catalog", build_catalog_to_temp)
    monkeypatch.setattr(release_module, "build_catalog", build_catalog_to_temp)
    monkeypatch.setattr(validate_module, "validate_catalog", validate_catalog_in_temp)
    test_module = sys.modules[__name__]
    monkeypatch.setattr(test_module, "ASSET_DIR", paths["ASSET_DIR"])
    monkeypatch.setattr(test_module, "build_catalog", build_catalog_to_temp)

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

    manifests["bb.manifest.json"] = {"transform": {"inputs": {"generator": generator}}}
    validate_module.validate_espeak_generator_consistency(records)
    manifests["bb.manifest.json"] = {
        "transform": {"inputs": {"generator": {**generator, field: "other"}}}
    }

    with pytest.raises(ValueError, match="generator identity differs"):
        validate_module.validate_espeak_generator_consistency(records)


def test_generator_consistency_uses_stable_fingerprint(monkeypatch) -> None:
    from g2lex_data import validate as validate_module
    from g2lex_data.espeak import stable_identity_fingerprint

    records = [
        SimpleNamespace(
            id="aa:espeak", source_provider="g2lex-assets", manifest_name="aa.manifest.json"
        ),
        SimpleNamespace(
            id="bb:espeak", source_provider="g2lex-assets", manifest_name="bb.manifest.json"
        ),
    ]
    stable_identity = {
        "schema_version": 1,
        "engine_version": "1.52.0",
        "upstream_revision": "revision",
        "library_sha256": "library",
        "data_sha256": "data",
    }
    generator = {
        "version": "1.52.0",
        "git_revision": "revision",
        "library_sha256": "library",
        "data_sha256": "data",
        "stable_identity": stable_identity,
        "stable_identity_sha256": stable_identity_fingerprint(stable_identity),
    }
    manifests = {
        "aa.manifest.json": {"transform": {"inputs": {"generator": generator}}},
        "bb.manifest.json": {"transform": {"inputs": {"generator": generator}}},
    }
    monkeypatch.setattr(validate_module, "read_json", lambda path: manifests[path.name])

    validate_module.validate_espeak_generator_consistency(records)

    changed_identity = {**stable_identity, "library_sha256": "other-library"}
    changed_generator = {
        **generator,
        "library_sha256": "other-library",
        "stable_identity": changed_identity,
        "stable_identity_sha256": stable_identity_fingerprint(changed_identity),
    }
    manifests["bb.manifest.json"] = {
        "transform": {"inputs": {"generator": changed_generator}}
    }
    with pytest.raises(ValueError, match="generator identity differs"):
        validate_module.validate_espeak_generator_consistency(records)

    changed_generator["stable_identity_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        validate_module.validate_espeak_generator_consistency(records)

    changed_generator["stable_identity"] = None
    changed_generator["stable_identity_sha256"] = None
    with pytest.raises(ValueError, match="invalid stable eSpeak"):
        validate_module.validate_espeak_generator_consistency(records)


def test_expanded_release_stages_notices_and_rejects_pending_review(
    monkeypatch, tmp_path
) -> None:
    import json
    from dataclasses import replace

    from g2lex_data import release as release_module

    config = load_config()
    record = replace(
        config.asset("en-us:gold-expanded"),
        transform="en-us-gold-lexhint-expansion-v1",
    )
    monkeypatch.setattr(
        release_module,
        "load_config",
        lambda: replace(
            config,
            assets=tuple(record if item.id == record.id else item for item in config.assets),
        ),
    )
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
    assert not catalog_path.exists()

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



def _mark_manifest_as_noncanonical_candidate(record) -> None:
    manifest_path = common_module.MANIFEST_DIR / record.manifest_name
    manifest = common_module.read_json(manifest_path)
    manifest.update(
        {
            "artifact_class": "noncanonical-runtime-candidate",
            "canonical_publication": False,
            "publication_authorized": False,
        }
    )
    common_module.write_json(manifest_path, manifest)


def test_catalog_rejects_candidate_manifest_before_writing_catalog() -> None:
    record = _demo_records()[0]
    build_one(record, data_version="2026.11.test")
    _mark_manifest_as_noncanonical_candidate(record)

    with pytest.raises(ValueError, match="catalog refuses noncanonical candidate artifact"):
        build_catalog("2026.11.test", ids=[record.id])

    assert not common_module.CATALOG_PATH.exists()


def test_release_rejects_candidate_manifest_before_build_or_catalog(monkeypatch) -> None:
    record = _demo_records()[0]
    build_one(record, data_version="2026.11.test")
    _mark_manifest_as_noncanonical_candidate(record)
    monkeypatch.setattr(
        release_module,
        "build",
        lambda *_args, **_kwargs: pytest.fail("release attempted to rebuild a candidate manifest"),
    )

    with pytest.raises(ValueError, match="release refuses noncanonical candidate artifact"):
        prepare_release("2026.11.test", ids=[record.id])

    assert not common_module.CATALOG_PATH.exists()
