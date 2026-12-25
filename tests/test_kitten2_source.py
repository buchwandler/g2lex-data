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

    with pytest.raises(ValueError, match="not normalized"):
        scan_inventory(["Alpha"])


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
