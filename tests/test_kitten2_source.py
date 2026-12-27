from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import g2lex
import pytest

from g2lex_data.common import sha256_file
from generators.kitten2 import source
from generators.kitten2.source import CATEGORY_ORDER, scan_inventory


def _candidate_source_fixture(tmp_path):
    root = tmp_path / "candidate"
    assets_dir = root / "assets"
    manifests_dir = root / "manifests"
    reports_dir = root / "reports"
    for directory in (assets_dir, manifests_dir, reports_dir):
        directory.mkdir(parents=True)

    source_json = tmp_path / "source.json"
    source_json.write_text(json.dumps({"alice": "a", "zebra": "z"}), encoding="utf-8")
    asset_path = assets_dir / "gold-expanded.g2lex"
    g2lex.pack_file(source_json, asset_path, input_format="json-map")
    asset_info = g2lex.inspect_file(asset_path)

    expected_library = "a" * 64
    expected_data = "b" * 64
    actual_library = "1" * 64
    actual_data = "2" * 64
    source_sha256 = "c" * 64
    release_asset_sha256 = "d" * 64
    transform_inputs = {
        "lexhint_schema_version": "10",
        "lexhint_entry_count": 2,
        "lexhint_artifact_sha256": source_sha256,
        "lexhint_release_asset_sha256": release_asset_sha256,
        "lexhint_dataset_version": "2026.09.09",
        "espeak_expected_version": "1.52.0.1",
        "espeak_git_revision": "724808c",
        "espeak_library_sha256": expected_library,
        "espeak_data_sha256": expected_data,
        "espeak_voice": "en-us",
        "quality_review_status": "quality_review_passed",
        "license_review_status": "publication_review_approved",
    }
    stable_identity = {
        "schema_version": 1,
        "engine": "espeak-ng",
        "engine_version": "1.52.0",
        "upstream_revision": None,
        "library_sha256": actual_library,
        "data_sha256": actual_data,
        "provider": "fixture-provider",
        "runtime_package_version": "0.1.6",
        "loader_package_version": "0.2.4",
        "platform": "linux-x86_64",
        "native_mode": True,
        "phoneme_output_api": "native-trace",
        "phoneme_parity": "exact",
        "exact_clause_api": False,
    }
    runtime_identity = {
        "provider": "fixture-provider",
        "runtime_package_version": "0.1.6",
        "loader_package_version": "0.2.4",
        "engine_version": "1.52.0",
        "upstream_revision": None,
        "platform": "linux-x86_64",
        "library_path": "/fixture/libespeak-ng.so",
        "library_sha256": actual_library,
        "data_path": "/fixture/espeak-ng-data",
        "data_sha256": actual_data,
        "native_mode": True,
        "phoneme_output_api": "native-trace",
        "phoneme_parity": "exact",
        "exact_clause_api": False,
        "expected_library_sha256": expected_library,
        "expected_data_sha256": expected_data,
    }
    generator_runtime = {
        "version": "1.52.0",
        "source_revision": None,
        "library_sha256": actual_library,
        "data_sha256": actual_data,
        "runtime_identity": runtime_identity,
        "stable_identity": stable_identity,
        "stable_identity_sha256": source.stable_identity_fingerprint(stable_identity),
    }
    transform_report = {
        "transform": "gold-expansion-v1",
        "runtime_policy": "candidate",
        "artifact_class": "noncanonical-runtime-candidate",
        "candidate_for": "en-us:gold-expanded",
        "publication_authorized": False,
        "configured_review_status": {
            "quality_status": "quality_review_passed",
            "license_status": "publication_review_approved",
        },
        "quality_status": "candidate_quality_review_required",
        "license_status": "candidate_license_review_required_before_publication",
        "source": {
            "dataset_version": "2026.09.09",
            "language": "en",
            "lexhint_version": "0.4.8",
            "release_asset_sha256": release_asset_sha256,
            "schema_version": "10",
            "source_variant": "native",
            "sqlite_sha256": source_sha256,
            "sqlite_size": 123,
            "variant": "dictionary",
        },
        "generator": {
            "name": "eSpeak-NG",
            "version": transform_inputs["espeak_expected_version"],
            "source_revision": transform_inputs["espeak_git_revision"],
            "library_sha256": expected_library,
            "data_sha256": expected_data,
            "voice": "en-us",
            "output_mode": "ipa",
        },
        "generator_runtime": generator_runtime,
        "summary": {
            "source_entry_count": 4,
            "literal_key_count": 3,
            "normalized_key_count": 2,
            "legacy_only_key_count": 1,
        },
    }
    report_bytes = (json.dumps(transform_report, sort_keys=True) + "\n").encode("utf-8")
    report_path = reports_dir / "gold-expanded.transform-report.json"
    report_path.write_bytes(report_bytes)

    manifest_path = manifests_dir / "gold-expanded.json"
    record = SimpleNamespace(
        id="en-us:gold-expanded",
        manifest_name=manifest_path.name,
        asset_name=asset_path.name,
        source_provider="lexhint",
        source_id="lexhint:en:native:dictionary",
        transform="gold-expansion-v1",
        transform_inputs=transform_inputs,
        slug="gold-expanded",
    )
    resolved = {
        "source_sha256": source_sha256,
        "source_version": "2026.09.09",
        "lexhint_release_tag": "data-en-native-2026.09.09",
        "lexhint_release_asset_sha256": release_asset_sha256,
        "source_size": 123,
        "lexhint_source_path": str(tmp_path / "lexhint.sqlite3"),
    }
    manifest = {
        "id": record.id,
        "data_version": "local-candidate-fixture",
        "artifact_class": "noncanonical-runtime-candidate",
        "candidate_for": record.id,
        "canonical_publication": False,
        "publication_authorized": False,
        "source": {
            "id": record.source_id,
            "sha256": source_sha256,
            "revision": resolved["lexhint_release_tag"],
            "size": resolved["source_size"],
            "provider_type": record.source_provider,
        },
        "transform": {
            "id": record.transform,
            "inputs": transform_inputs,
            "quality_status": "candidate_quality_review_required",
            "license_status": "candidate_license_review_required_before_publication",
            "report_name": report_path.name,
            "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        },
        "asset": {
            "filename": asset_path.name,
            "sha256": sha256_file(asset_path),
            "size": asset_path.stat().st_size,
            "entry_count": asset_info["entry_count"],
            "logical_sha256": asset_info["logical_sha256"],
        },
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return root, record, resolved, asset_path, manifest_path, report_path


def _patch_candidate_loader(monkeypatch, tmp_path, fixture):
    root, record, resolved, *_paths = fixture
    canonical_root = tmp_path / "canonical"
    monkeypatch.setattr(source, "ASSET_DIR", canonical_root / "assets")
    monkeypatch.setattr(source, "MANIFEST_DIR", canonical_root / "manifests")
    monkeypatch.setattr(source, "REPORT_DIR", canonical_root / "reports")
    monkeypatch.setattr(source, "source_record", lambda _lock_path: (record, dict(resolved)))
    monkeypatch.setattr(source, "_lexhint_labels", lambda _path: {"alice": {"name"}})
    return root


def test_inventory_is_accounted_and_pilot_is_deterministic() -> None:
    words = ["!", "alice", "can't", "foo", "good-day", "i18n", "nasa", "new york", "world"]
    labels = {"alice": {"name"}, "nasa": {"acronym"}}

    first = scan_inventory(words, pilot_size=8, source_labels=labels)
    second = scan_inventory(words, pilot_size=8, source_labels=labels)

    assert first.summary == second.summary
    assert first.summary["source_entry_count"] == 9
    assert first.summary["unique_literal_input_count"] == 9
    assert first.summary["duplicate_source_row_count"] == 0
    assert first.summary["normalized_key_count"] == 9
    assert first.summary["normalized_collision_count"] == 0
    assert first.summary["pilot_selected_key_count"] == 8
    assert set(first.summary["pilot_selected_category_counts"]) == set(CATEGORY_ORDER)
    assert tuple(group.normalized_key for group in first.selected_groups) == tuple(
        sorted(group.normalized_key for group in first.selected_groups)
    )


def test_inventory_digest_does_not_depend_on_pilot_size() -> None:
    words = ["alpha", "beta", "gamma"]

    small = scan_inventory(words, pilot_size=1)
    large = scan_inventory(words, pilot_size=3)

    assert small.summary["inventory_sha256"] == large.summary["inventory_sha256"]
    assert small.summary["pilot_selected_key_count"] == 1
    assert large.summary["pilot_selected_key_count"] == 3


def test_inventory_requires_canonical_unique_utf8_order() -> None:
    with pytest.raises(ValueError, match="unique UTF-8 byte order"):
        scan_inventory(["beta", "alpha"])

    normalized = scan_inventory(["Alpha"], pilot_size=1)
    assert normalized.selected_groups[0].normalized_key == "alpha"
    assert normalized.selected_groups[0].spellings[0].text == "Alpha"


def test_inventory_groups_case_variants_without_losing_literal_inputs() -> None:
    scan = scan_inventory(["ALPHA", "alpha"], pilot_size=1)

    assert scan.summary["source_entry_count"] == 2
    assert scan.summary["unique_literal_input_count"] == 2
    assert scan.summary["normalized_key_count"] == 1
    assert scan.summary["normalized_collision_count"] == 1
    assert scan.selected_groups[0].normalized_key == "alpha"
    assert [item.text for item in scan.selected_groups[0].spellings] == ["ALPHA", "alpha"]


def test_load_source_inventory_reads_the_canonical_g2lex_asset(tmp_path, monkeypatch) -> None:
    assets_dir = tmp_path / "assets"
    manifests_dir = tmp_path / "manifests"
    reports_dir = tmp_path / "reports"
    assets_dir.mkdir()
    manifests_dir.mkdir()
    reports_dir.mkdir()
    source_json = tmp_path / "source.json"
    source_json.write_text(json.dumps({"alice": "a", "zebra": "z"}), encoding="utf-8")
    asset_path = assets_dir / "gold-expanded.g2lex"
    g2lex.pack_file(source_json, asset_path, input_format="json-map")
    asset_sha256 = sha256_file(asset_path)
    transform_inputs = {
        "lexhint_schema_version": "10",
        "lexhint_entry_count": 2,
        "espeak_expected_version": "1.52.0.1",
        "espeak_git_revision": "724808c",
        "espeak_library_sha256": "library-hash",
        "espeak_data_sha256": "data-hash",
    }
    transform_report = {
        "transform": "gold-expansion-v1",
        "summary": {
            "source_entry_count": 4,
            "literal_key_count": 3,
            "normalized_key_count": 2,
            "legacy_only_key_count": 1,
        },
        "generator_runtime": {
            "version": transform_inputs["espeak_expected_version"],
            "source_revision": transform_inputs["espeak_git_revision"],
            "library_sha256": transform_inputs["espeak_library_sha256"],
            "data_sha256": transform_inputs["espeak_data_sha256"],
        },
    }
    report_bytes = (json.dumps(transform_report, sort_keys=True) + "\n").encode("utf-8")
    transform_report_path = reports_dir / "gold-expanded.transform-report.json"
    transform_report_path.write_bytes(report_bytes)
    manifest_path = manifests_dir / "gold-expanded.json"
    manifest = {
        "id": "en-us:gold-expanded",
        "data_version": "fixture",
        "source": {
            "id": "lexhint:en:native:dictionary",
            "sha256": "source-hash",
            "revision": "release-tag",
            "size": 123,
            "provider_type": "lexhint",
        },
        "transform": {
            "id": "gold-expansion-v1",
            "inputs": transform_inputs,
            "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        },
        "asset": {
            "filename": asset_path.name,
            "sha256": asset_sha256,
            "size": asset_path.stat().st_size,
            "entry_count": 2,
            "logical_sha256": "logical-hash",
        },
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    record = SimpleNamespace(
        id="en-us:gold-expanded",
        manifest_name=manifest_path.name,
        asset_name=asset_path.name,
        source_provider="lexhint",
        source_id="lexhint:en:native:dictionary",
        transform="gold-expansion-v1",
        transform_inputs=transform_inputs,
        slug="gold-expanded",
    )
    resolved = {
        "source_sha256": "source-hash",
        "source_version": "source-version",
        "lexhint_release_tag": "release-tag",
        "source_size": 123,
        "lexhint_source_path": str(tmp_path / "lexhint.sqlite3"),
    }
    monkeypatch.setattr(source, "ASSET_DIR", assets_dir)
    monkeypatch.setattr(source, "MANIFEST_DIR", manifests_dir)
    monkeypatch.setattr(source, "REPORT_DIR", reports_dir)
    monkeypatch.setattr(source, "source_record", lambda _lock_path: (record, dict(resolved)))
    monkeypatch.setattr(source, "_lexhint_labels", lambda _path: {"alice": {"name"}})

    metadata, scan = source.load_source_inventory(
        pilot_size=2,
        lock_path=Path(__file__).parents[1] / "generators/kitten2/upstream.lock.json",
    )

    assert metadata["canonical_asset_sha256"] == asset_sha256
    assert metadata["gold_expanded_source_accounting"] == {
        "source_entry_count": 4,
        "unique_literal_input_count": 3,
        "duplicate_source_row_count": 1,
        "normalized_key_count": 2,
        "normalized_collision_count": 1,
        "legacy_only_key_count": 1,
    }
    assert "lexhint_source_path" not in metadata
    assert scan.summary["source_entry_count"] == 2
    assert scan.selected_groups[0].category == "name"



def test_load_source_inventory_verifies_explicit_candidate_and_lineage(tmp_path, monkeypatch) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)

    from g2lex_data import espeak

    monkeypatch.setattr(
        espeak,
        "EspeakBackend",
        lambda *_args, **_kwargs: pytest.fail("candidate verification initialized eSpeak"),
    )
    metadata, scan = source.load_source_inventory(pilot_size=2, candidate_root=candidate_root)

    assert metadata["artifact_class"] == "noncanonical-runtime-candidate"
    assert metadata["publication_authorized"] is False
    assert metadata["candidate_root"] == str(candidate_root.resolve())
    assert metadata["candidate_asset_sha256"] == sha256_file(fixture[3])
    assert metadata["candidate_transform_report_sha256"] == sha256_file(fixture[5])
    assert metadata["candidate_generator_runtime"]["library_sha256"] == "1" * 64
    assert metadata["candidate_generator_runtime"]["data_sha256"] == "2" * 64
    assert scan.summary["source_entry_count"] == 2


@pytest.mark.parametrize("missing_index", (3, 4, 5))
def test_candidate_source_rejects_missing_asset_manifest_or_report(
    tmp_path, monkeypatch, missing_index
) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)
    fixture[missing_index].unlink()

    with pytest.raises(FileNotFoundError):
        source.load_source_inventory(pilot_size=0, candidate_root=candidate_root)


@pytest.mark.parametrize("target", ("asset", "report"))
def test_candidate_source_rejects_tampered_asset_and_report(tmp_path, monkeypatch, target) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)
    path = fixture[3] if target == "asset" else fixture[5]
    if target == "asset":
        path.write_bytes(path.read_bytes() + b"tampered")
    else:
        report = json.loads(path.read_text(encoding="utf-8"))
        report["publication_authorized"] = True
        path.write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(ValueError, match="differs from"):
        source.load_source_inventory(pilot_size=0, candidate_root=candidate_root)


def test_candidate_source_rejects_tampered_manifest_and_source_lineage(
    tmp_path, monkeypatch
) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)
    manifest_path = fixture[4]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source"]["sha256"] = "e" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="source identity differs"):
        source.load_source_inventory(pilot_size=0, candidate_root=candidate_root)


def test_candidate_source_requires_explicit_opt_in_and_isolated_root(
    tmp_path, monkeypatch
) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)
    monkeypatch.setattr(source, "ASSET_DIR", candidate_root / "assets")
    monkeypatch.setattr(source, "MANIFEST_DIR", candidate_root / "manifests")
    monkeypatch.setattr(source, "REPORT_DIR", candidate_root / "reports")

    with pytest.raises(ValueError, match="explicit --candidate-root"):
        source.load_source_inventory(pilot_size=0)

    with pytest.raises(ValueError, match="isolated from canonical build directories"):
        source.load_source_inventory(pilot_size=0, candidate_root=candidate_root)


def test_candidate_source_rejects_mismatched_report_runtime_lineage(
    tmp_path, monkeypatch
) -> None:
    fixture = _candidate_source_fixture(tmp_path)
    candidate_root = _patch_candidate_loader(monkeypatch, tmp_path, fixture)
    report_path = fixture[5]
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["generator_runtime"]["data_sha256"] = "3" * 64
    report_bytes = (json.dumps(report, sort_keys=True) + "\n").encode("utf-8")
    report_path.write_bytes(report_bytes)
    manifest_path = fixture[4]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["transform"]["report_sha256"] = hashlib.sha256(report_bytes).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="inconsistent actual eSpeak identity"):
        source.load_source_inventory(pilot_size=0, candidate_root=candidate_root)
