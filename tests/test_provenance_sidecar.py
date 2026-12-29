from __future__ import annotations

import gzip
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from g2lex_data.provenance import bind_jsonl_gzip_sidecar, verify_bound_jsonl_gzip_sidecar


def _jsonl_gzip(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as stream:
        for row in rows:
            stream.write((json.dumps(row, sort_keys=True) + "\n").encode())


def _sidecar_source(tmp_path: Path) -> Path:
    source = tmp_path / "source.jsonl.gz"
    _jsonl_gzip(
        source,
        [
            {
                "literal_keys": ["word"],
                "normalized_key": "word",
                "initial_disposition": "eligible_us_tagged_ipa",
                "final_disposition": "added_us_tagged_ipa",
                "output_has_pronunciation": True,
                "output_pronunciations": [
                    {
                        "kokoro_v1": "wɜɹd",
                        "asset_variants": [{"asset_key": "word", "selectors": ["DEFAULT"]}],
                        "source_references": [{"source_entry_index": 1}],
                    }
                ],
                "unknown_outputs": [],
            },
            {
                "normalized_key": "unlived",
                "literal_keys": ["unlived"],
                "initial_disposition": "no_pronunciation",
                "final_disposition": "added_generated",
                "output_has_pronunciation": True,
                "output_pronunciations": [
                    {
                        "kokoro_v1": "ʌnlˈɪvd",
                        "asset_variants": [{"asset_key": "unlived", "selectors": ["DEFAULT"]}],
                        "source_references": [{"source": "eSpeak-NG", "review_status": "unreviewed"}],
                    }
                ],
                "unknown_outputs": [],
            },
        ],
    )
    return source


def _bind(source: Path, destination: Path) -> dict[str, object]:
    return bind_jsonl_gzip_sidecar(
        source,
        destination,
        header={
            "kind": "pronunciation-provenance",
            "asset_id": "en-us:gold-expanded",
            "asset_name": "g2lex-en-us-gold-expanded.g2lex",
            "asset_sha256": "a" * 64,
            "record_count": 2,
            "pronunciation_coverage_count": 2,
        },
        record_count=2,
    )


def test_bound_sidecar_is_deterministic_and_verifies_exact_asset(tmp_path: Path) -> None:
    source = _sidecar_source(tmp_path)
    first = tmp_path / "first.provenance.jsonl.gz"
    second = tmp_path / "second.provenance.jsonl.gz"
    first_descriptor = _bind(source, first)
    second_descriptor = _bind(source, second)

    assert first.read_bytes() == second.read_bytes()
    assert first_descriptor["sha256"] == second_descriptor["sha256"]
    result = verify_bound_jsonl_gzip_sidecar(
        first,
        first_descriptor,
        asset_id="en-us:gold-expanded",
        asset_name="g2lex-en-us-gold-expanded.g2lex",
        asset_sha256="a" * 64,
    )
    assert result == {
        "record_count": 2,
        "pronunciation_coverage_count": 2,
        "inventory_key_count": 2,
        "legacy_only_key_count": 0,
        "legacy_only_asset_key_count": 0,
        "asset_sha256": "a" * 64,
    }

    with pytest.raises(ValueError, match="exact asset"):
        verify_bound_jsonl_gzip_sidecar(
            first,
            first_descriptor,
            asset_id="en-us:gold-expanded",
            asset_name="g2lex-en-us-gold-expanded.g2lex",
            asset_sha256="b" * 64,
        )


def test_sidecar_digest_detects_corruption(tmp_path: Path) -> None:
    source = _sidecar_source(tmp_path)
    destination = tmp_path / "bound.provenance.jsonl.gz"
    descriptor = _bind(source, destination)
    data = bytearray(destination.read_bytes())
    data[-1] ^= 0x01
    destination.write_bytes(data)

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_bound_jsonl_gzip_sidecar(
            destination,
            descriptor,
            asset_id="en-us:gold-expanded",
            asset_name="g2lex-en-us-gold-expanded.g2lex",
            asset_sha256="a" * 64,
        )




def test_verifier_accounts_for_legacy_only_asset_keys(tmp_path: Path) -> None:
    source = _sidecar_source(tmp_path)
    rows = [json.loads(line) for line in gzip.decompress(source.read_bytes()).splitlines()]
    legacy_only = rows[1]
    legacy_only.pop("literal_keys")
    legacy_only["record_type"] = "legacy_only"
    legacy_only["initial_disposition"] = "legacy_only"
    legacy_only["asset_keys"] = ["unlived", "Unlived"]
    source = tmp_path / "mixed.jsonl.gz"
    _jsonl_gzip(source, rows)
    destination = tmp_path / "mixed.bound.jsonl.gz"
    header = {
        "kind": "pronunciation-provenance",
        "asset_id": "en-us:gold-expanded",
        "asset_name": "g2lex-en-us-gold-expanded.g2lex",
        "asset_sha256": "a" * 64,
        "record_count": 2,
        "pronunciation_coverage_count": 2,
        "inventory_key_count": 1,
        "legacy_only_key_count": 1,
        "legacy_only_asset_key_count": 2,
    }
    descriptor = bind_jsonl_gzip_sidecar(source, destination, header=header, record_count=2)

    result = verify_bound_jsonl_gzip_sidecar(
        destination,
        descriptor,
        asset_id="en-us:gold-expanded",
        asset_name="g2lex-en-us-gold-expanded.g2lex",
        asset_sha256="a" * 64,
    )

    assert result["inventory_key_count"] == 1
    assert result["legacy_only_key_count"] == 1
    assert result["legacy_only_asset_key_count"] == 2

def test_build_binds_transform_sidecar_to_packed_asset_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from g2lex_data import build
    from g2lex_data.config import load_config
    from g2lex_data.transforms import TransformResult, TransformSidecar

    source = _sidecar_source(tmp_path)
    record = load_config().asset("fr-fr:gold")
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(build, "ASSET_DIR", assets)
    staged_asset = tmp_path / record.asset_name
    staged_asset.write_bytes(b"packed g2lex asset")
    transform = TransformResult(
        input_path=source,
        input_format="json-map",
        metadata={"transform": "test-transform", "summary": {"pronunciation_coverage_count": 2}},
        sidecars=(
            TransformSidecar(
                kind="pronunciation-provenance",
                path=source,
                schema_version=1,
                record_count=2,
            ),
        ),
    )

    descriptors = build._write_transform_sidecars(
        transform,
        record,
        staged_asset,
        tmp_path,
        data_version="test-version",
    )

    descriptor = descriptors["pronunciation-provenance"]
    assert descriptor["asset_sha256"] == build.sha256_file(staged_asset)
    assert (assets / descriptor["name"]).is_file()
    assert descriptor["pronunciation_coverage_count"] == 2


def test_catalog_and_immutable_release_include_bound_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from g2lex_data import catalog, release, validate
    from g2lex_data.capabilities import NO_SENSE_LINKED_MAPPING
    from g2lex_data.config import load_config

    config = load_config()
    record = replace(
        config.asset("en-us:gold-expanded"),
        transform="en-us-gold-lexhint-expansion-v1",
    )
    assets = tmp_path / "assets"
    manifests = tmp_path / "manifests"
    reports = tmp_path / "reports"
    dist = tmp_path / "dist"
    catalog_path = tmp_path / "catalog.json"
    for directory in (assets, manifests, reports, dist):
        directory.mkdir()
    asset_path = assets / record.asset_name
    asset_bytes = b"packed G2Lex asset fixture"
    asset_path.write_bytes(asset_bytes)
    asset_sha256 = hashlib.sha256(asset_bytes).hexdigest()
    source = _sidecar_source(tmp_path)
    sidecar_path = assets / "g2lex-en-us-gold-expanded.pronunciation-provenance.jsonl.gz"
    descriptor = bind_jsonl_gzip_sidecar(
        source,
        sidecar_path,
        header={
            "kind": "pronunciation-provenance",
            "asset_id": record.id,
            "asset_name": record.asset_name,
            "asset_sha256": asset_sha256,
            "record_count": 2,
            "pronunciation_coverage_count": 2,
            "inventory_key_count": 2,
            "legacy_only_key_count": 0,
            "legacy_only_asset_key_count": 0,
        },
        record_count=2,
    )
    manifest = {
        "manifest_version": 1,
        "contract_version": 1,
        "id": record.id,
        "language": record.language,
        "name": record.name,
        "display_name": record.display_name,
        "kind": record.kind,
        "phoneme_encoding": record.phoneme_encoding,
        "data_version": "2026.12.02",
        "source": {
            "id": record.source_id,
            "provider": record.provider,
            "revision": record.revision,
            "license_expression": record.license_expression,
            "license_url": record.license_url,
            "attribution": record.attribution,
        },
        "transform": {
            "inputs": {},
            "quality_status": "quality_review_passed",
            "license_status": "publication_review_approved",
        },
        "sidecars": {"pronunciation-provenance": descriptor},
        "capabilities": {
            "pronunciation_resolution": {
                "status": "unavailable",
                "reason": NO_SENSE_LINKED_MAPPING,
            }
        },
        "asset": {
            "name": record.asset_name,
            "filename": record.asset_name,
            "sha256": asset_sha256,
            "size": len(asset_bytes),
            "format": "g2lex",
            "schema": 2,
            "entry_count": 1,
            "logical_sha256": "b" * 64,
        },
    }
    (manifests / record.manifest_name).write_text(json.dumps(manifest), encoding="utf-8")

    for module in (catalog, validate, release):
        monkeypatch.setattr(module, "ASSET_DIR", assets)
        monkeypatch.setattr(module, "MANIFEST_DIR", manifests)
    monkeypatch.setattr(validate, "_validate_resolver_index", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(release, "REPORT_DIR", reports)
    monkeypatch.setattr(release, "DIST_DIR", dist)
    monkeypatch.setattr(release, "CATALOG_PATH", catalog_path)
    monkeypatch.setattr(release, "validate_prebuilt_set", lambda **_kwargs: None)
    monkeypatch.setattr(release, "validate_all", lambda **_kwargs: None)
    monkeypatch.setattr(
        release,
        "load_config",
        lambda: replace(
            config,
            assets=tuple(record if item.id == record.id else item for item in config.assets),
        ),
    )
    monkeypatch.setattr(
        release,
        "build_catalog",
        lambda version, ids=None: catalog.build_catalog(version, ids=ids, output=catalog_path),
    )

    with pytest.raises(ValueError, match="provenance sidecar is missing"):
        validate._validate_manifest_sidecars(record, asset_path, {"sidecars": {}}, manifest["asset"])
    manifest_path = manifests / record.manifest_name
    pending_manifest = dict(manifest)
    pending_manifest["transform"] = {
        "inputs": {},
        "quality_status": "sample_review_pending",
        "license_status": "upstream_review_required_before_publication",
    }
    manifest_path.write_text(json.dumps(pending_manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="review gates are not passed"):
        release._require_publication_review((record,))
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    built_catalog = catalog.build_catalog(
        "2026.12.02", ids=[record.id], output=catalog_path
    )
    catalog_sidecar = built_catalog["artifacts"][0]["sidecars"]["pronunciation-provenance"]
    assert catalog_sidecar["sha256"] == descriptor["sha256"]
    validate.validate_catalog(path=catalog_path, ids=[record.id])

    release_dir = release.prepare_release("2026.12.02", ids=[record.id], from_build=True)
    release_manifest = json.loads((release_dir / "release.json").read_text(encoding="utf-8"))
    assert (release_dir / sidecar_path.name).is_file()
    assert release_manifest["provenance_sidecar_count"] == 1
    assert release_manifest["provenance_sidecar_total_size"] == sidecar_path.stat().st_size
    assert any(item["name"] == sidecar_path.name for item in release_manifest["files"])


def test_sidecar_writer_rejects_wrong_record_count(tmp_path: Path) -> None:
    source = _sidecar_source(tmp_path)
    destination = tmp_path / "incomplete.provenance.jsonl.gz"

    with pytest.raises(ValueError, match="row count mismatch"):
        bind_jsonl_gzip_sidecar(
            source,
            destination,
            header={
                "kind": "pronunciation-provenance",
                "asset_id": "en-us:gold-expanded",
                "asset_name": "g2lex-en-us-gold-expanded.g2lex",
                "asset_sha256": "a" * 64,
                "record_count": 1,
                "pronunciation_coverage_count": 1,
            },
            record_count=1,
        )
    assert not destination.exists()
