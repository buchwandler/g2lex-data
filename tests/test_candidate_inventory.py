from __future__ import annotations

import json
from pathlib import Path

import pytest

import g2lex_data.build as build_module
import g2lex_data.common as common_module
from g2lex_data.build import build_one
from g2lex_data.candidate import (
    CandidateInventoryError,
    verify_candidate_inventory,
    write_candidate_inventory,
)
from g2lex_data.canonical import canonical_manifest_sha256, detect_volatile_metadata
from g2lex_data.config import load_config

SOURCE_COMMIT = "a" * 40
CONSUMER_COMMIT = "b" * 40


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "candidate"
    (root / "build/assets").mkdir(parents=True)
    (root / "build/manifests").mkdir(parents=True)
    (root / "build/reports").mkdir(parents=True)
    (root / "docs/en-us-gold-expansion").mkdir(parents=True)
    (root / "build/assets/example.g2lex").write_bytes(b"binary asset")
    (root / "build/manifests/example.manifest.json").write_text("{}\n", encoding="utf-8")
    (root / "build/reports/audit.json").write_text('{"complete":true}\n', encoding="utf-8")
    (root / "docs/en-us-gold-expansion/release-approvals-v2.json").write_text("{}\n", encoding="utf-8")
    (root / "LICENSE").write_text("license\n", encoding="utf-8")
    return root


def test_candidate_inventory_is_deterministic_and_binding_complete(tmp_path: Path) -> None:
    root = _root(tmp_path)
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    document = write_candidate_inventory(
        first,
        root=root,
        data_version="2026.12.31",
        source_commit=SOURCE_COMMIT,
        consumer_commit=CONSUMER_COMMIT,
        workflow_run_id="53205015094",
        artifact_name="candidate-2026.12.31",
    )
    write_candidate_inventory(
        second,
        root=root,
        data_version="2026.12.31",
        source_commit=SOURCE_COMMIT,
        consumer_commit=CONSUMER_COMMIT,
        workflow_run_id="53205015094",
        artifact_name="candidate-2026.12.31",
    )

    assert first.read_bytes() == second.read_bytes()
    assert document["source_commit"] == SOURCE_COMMIT
    assert document["consumer_commit"] == CONSUMER_COMMIT
    assert document["workflow_run_id"] == "53205015094"
    assert document["data_version"] == "2026.12.31"
    assert document["file_count"] == 5
    assert document["files"] == sorted(document["files"], key=lambda item: item["path"])
    assert verify_candidate_inventory(
        first,
        root=root,
        data_version="2026.12.31",
        source_commit=SOURCE_COMMIT,
        consumer_commit=CONSUMER_COMMIT,
        workflow_run_id="53205015094",
    )["content_sha256"] == document["content_sha256"]


def test_candidate_inventory_binding_reports_all_mismatches(tmp_path: Path) -> None:
    root = _root(tmp_path)
    path = tmp_path / "candidate-inventory.json"
    write_candidate_inventory(
        path,
        root=root,
        data_version="2026.12.31",
        source_commit=SOURCE_COMMIT,
        consumer_commit=CONSUMER_COMMIT,
        workflow_run_id="1",
    )
    with pytest.raises(CandidateInventoryError) as error:
        verify_candidate_inventory(
            path,
            root=root,
            data_version="other",
            source_commit="c" * 40,
            consumer_commit="d" * 40,
            workflow_run_id="2",
        )
    message = str(error.value)
    for field in ("data_version", "source_commit", "consumer_commit", "workflow_run_id"):
        assert field in message


def test_candidate_inventory_detects_modified_missing_and_unexpected_files(tmp_path: Path) -> None:
    root = _root(tmp_path)
    path = tmp_path / "candidate-inventory.json"
    write_candidate_inventory(
        path,
        root=root,
        data_version="v1",
        source_commit=SOURCE_COMMIT,
        consumer_commit=CONSUMER_COMMIT,
        workflow_run_id="1",
    )
    asset = root / "build/assets/example.g2lex"
    original = asset.read_bytes()
    asset.write_bytes(original + b"x")
    with pytest.raises(CandidateInventoryError, match="failed integrity"):
        verify_candidate_inventory(path, root=root)
    asset.write_bytes(original)

    extra = root / "build/assets/extra.g2lex"
    extra.write_bytes(b"extra")
    with pytest.raises(CandidateInventoryError, match="unexpected files"):
        verify_candidate_inventory(path, root=root)
    extra.unlink()

    asset.unlink()
    with pytest.raises(CandidateInventoryError, match="missing inventory files"):
        verify_candidate_inventory(path, root=root)


def test_missing_candidate_inventory_fails_before_publication(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="candidate inventory is missing"):
        verify_candidate_inventory(tmp_path / "missing.json", root=tmp_path)


def test_repeated_builds_produce_identical_canonical_identity_without_volatile_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_build = tmp_path / "first"
    second_build = tmp_path / "second"
    record = load_config().asset("de-de:demo")
    manifests = []
    for build_dir in (first_build, second_build):
        paths = {
            "BUILD_DIR": build_dir,
            "ASSET_DIR": build_dir / "assets",
            "MANIFEST_DIR": build_dir / "manifests",
            "REPORT_DIR": build_dir / "reports",
        }
        for name, value in paths.items():
            monkeypatch.setattr(common_module, name, value)
            if hasattr(build_module, name):
                monkeypatch.setattr(build_module, name, value)
        manifests.append(build_one(record, data_version="2026.12.31"))

    assert canonical_manifest_sha256(manifests[0]) == canonical_manifest_sha256(manifests[1])
    first_manifest = (first_build / "manifests" / record.manifest_name).read_bytes()
    second_manifest = (second_build / "manifests" / record.manifest_name).read_bytes()
    assert first_manifest == second_manifest
    assert not detect_volatile_metadata(manifests[0])
    assert "/home/" not in first_manifest.decode("utf-8")
    assert "/tmp/" not in first_manifest.decode("utf-8")


def test_release_publication_does_not_regenerate_audit_or_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import g2lex_data.release as release_module

    record = load_config().asset("de-de:demo")
    build_dir = tmp_path / "build"
    for name, value in {
        "BUILD_DIR": build_dir,
        "ASSET_DIR": build_dir / "assets",
        "MANIFEST_DIR": build_dir / "manifests",
        "REPORT_DIR": build_dir / "reports",
    }.items():
        monkeypatch.setattr(common_module, name, value)
        if hasattr(build_module, name):
            monkeypatch.setattr(build_module, name, value)
    for name, value in {
        "ASSET_DIR": build_dir / "assets",
        "MANIFEST_DIR": build_dir / "manifests",
        "REPORT_DIR": build_dir / "reports",
        "BUILD_DIR": build_dir,
        "DIST_DIR": tmp_path / "dist",
        "CATALOG_PATH": tmp_path / "catalog.json",
    }.items():
        if hasattr(release_module, name):
            monkeypatch.setattr(release_module, name, value)
    build_one(record, data_version="2026.12.31")
    monkeypatch.setattr(
        release_module,
        "build",
        lambda *_args, **_kwargs: pytest.fail("publication invoked dataset build"),
    )
    monkeypatch.setattr(
        release_module,
        "build_catalog",
        lambda version, ids=None: (tmp_path / "catalog.json").write_text(
            json.dumps({"data_version": version}) + "\n", encoding="utf-8"
        ),
    )
    monkeypatch.setattr(release_module, "validate_all", lambda **_kwargs: None)
    monkeypatch.setattr(release_module, "validate_prebuilt_set", lambda **_kwargs: None)
    monkeypatch.setattr(
        "g2lex_data.gold_expanded_audit.run_audit",
        lambda **_kwargs: pytest.fail("publication regenerated reviewed audit"),
    )

    release_dir = release_module.prepare_release(
        "2026.12.31", ids=[record.id], from_build=True
    )
    assert (release_dir / "release.json").is_file()


def test_candidate_and_publication_workflows_are_separate_and_strict() -> None:
    workflows = Path(".github/workflows")
    candidate = (workflows / "candidate.yml").read_text(encoding="utf-8")
    publish = (workflows / "release.yml").read_text(encoding="utf-8")

    assert "candidate-inventory" in candidate
    assert "consumer_commit" in candidate
    assert "retention-days: 30" in candidate
    for shard in ("01-fr", "02-de", "03-es", "04-ru", "05", "06", "07", "08"):
        assert f'shard: "{shard}"' in candidate
    assert "g2lex-data build-static" in candidate
    assert "g2lex-data build-espeak" in candidate
    assert "gold_expanded_audit" in candidate
    assert "publish" not in candidate.split("branches:", 1)[0].split("inputs:", 1)[0]

    assert "candidate_run_id" in publish
    assert "data_version" in publish
    assert "run-id: ${{ inputs.candidate_run_id }}" in publish
    assert "g2lex-data release --data-version \"$DATA_VERSION\" --from-build" in publish
    assert "gold_expanded_audit" not in publish
    assert "g2lex-data build" not in publish
    assert "build-static" not in publish
    assert "build-espeak" not in publish
    release_index = publish.index("g2lex-data release --data-version")
    create_index = publish.index("gh release create")
    catalog_index = publish.index("g2lex-data catalog --data-version")
    assert release_index < create_index < catalog_index
