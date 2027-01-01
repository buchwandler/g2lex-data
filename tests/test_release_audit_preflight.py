from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any

import pytest

import g2lex_data.release as release_module
from g2lex_data.common import AUDIT_REPORT_FILENAME, AUDIT_REPORT_RELATIVE_PATH


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def _review_row(*, audio: bool = False) -> dict[str, Any]:
    row = {
        "review_status": "reviewed",
        "reviewer": "holgern",
        "disposition": "approved",
        "evidence": ["approved in test fixture"],
    }
    if audio:
        row.update(
            {
                "audio_status": "rendered",
                "audio_path": "review/sample.wav",
                "audio_sha256": "d" * 64,
            }
        )
    return row


def _approved_reviews() -> dict[str, dict[str, str]]:
    statuses = {
        "pronunciation_quality": "quality_review_passed",
        "listening": "listening_review_passed",
        "licensing": "publication_review_approved",
        "owner_publication": "owner_publication_approved",
    }
    return {
        name: {
            "status": status,
            "reviewer": "holgern",
            "reviewed_at": "2027-01-01T00:00:00Z",
            "evidence": f"review evidence for {name}",
        }
        for name, status in statuses.items()
    }


def _candidate_files(root: Path) -> tuple[dict[str, Any], Path, Path, Path]:
    asset_path = root / "build/assets/g2lex-en-us-gold-expanded.g2lex"
    sidecar_path = (
        root / "build/assets/en-us-gold-expanded.pronunciation-provenance.jsonl.gz"
    )
    manifest_path = root / "build/manifests/g2lex-en-us-gold-expanded.manifest.json"
    asset_path.parent.mkdir(parents=True)
    asset_path.write_bytes(b"generated candidate")
    sidecar_path.write_bytes(b"bound provenance")
    asset_sha256 = _sha256(asset_path)
    sidecar_sha256 = _sha256(sidecar_path)
    manifest = {
        "id": "en-us:gold-expanded",
        "asset": {
            "name": asset_path.name,
            "sha256": asset_sha256,
            "logical_sha256": "a" * 64,
        },
        "sidecars": {
            "pronunciation-provenance": {
                "kind": "pronunciation-provenance",
                "name": sidecar_path.name,
                "sha256": sidecar_sha256,
                "asset_sha256": asset_sha256,
                "size": sidecar_path.stat().st_size,
            }
        },
        "capabilities": {
            "pronunciation_resolution": {"status": "unavailable"},
        },
        "transform": {
            "id": "en-us-gold-espeak-expansion-v2",
            "quality_status": "quality_review_passed",
            "license_status": "publication_review_approved",
            "layer_contract": {
                "contract_version": 2,
                "schema_version": 1,
                "asset_role": "generated-only",
                "baseline": {"logical_sha256": "b" * 64},
            },
        },
    }
    _write_json(manifest_path, manifest)
    manifest_sha256 = _sha256(manifest_path)
    row = _review_row(audio=True)
    case = _review_row()
    packet = {
        "asset": {"asset_sha256": asset_sha256},
        "manifest": {"sha256": manifest_sha256},
        "sidecar": {"sha256": sidecar_sha256},
        "sampling": {
            "selected_count": 200,
            "quota_per_stratum": 50,
            "selected_counts_by_stratum": {
                "short_1_to_4": 50,
                "medium_5_to_8": 50,
                "long_9_plus": 50,
                "orthographic_or_phonetic_risk": 50,
            },
        },
        "review_status": "reviewed",
        "voice_profile": {"status": "rendered"},
        "generated_words": [
            {**row, "normalized_key": f"sample-{index}"} for index in range(200)
        ],
        "sentence_contexts": [row] * 50,
        "regression_sentence_contexts": [row] * 3,
        "required_regression_cases": [case] * 50,
    }
    docs = root / "docs/en-us-gold-expansion"
    docs.mkdir(parents=True, exist_ok=True)
    packet_path = docs / "quality-sample-v2.json"
    _write_json(packet_path, packet)
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    _write_json(
        audit_path,
        {
            "candidate": {"asset_sha256": asset_sha256},
            "manifest": {"sha256": manifest_sha256},
            "sidecar": {"sha256": sidecar_sha256},
            "accounting": {"complete": True},
            "baseline_identity": {
                "typed_entry_comparison": {
                    "typed_value_or_normalized_key_mismatch_count": 0
                }
            },
        },
    )
    (root / "LICENSE").write_text("Apache test license\n", encoding="utf-8")
    (docs / "ATTRIBUTION.md").write_text("Exact upstream attribution\n", encoding="utf-8")
    (docs / "NOTICE-en-us-gold-expanded-v2.md").write_text(
        f"asset {asset_sha256}; sidecar {sidecar_sha256}\n", encoding="utf-8"
    )
    (docs / "licensing-attribution-review-v2.md").write_text(
        "candidate-specific review\n", encoding="utf-8"
    )
    for name in (
        "layered-contract-v2.md",
        "migration-v2.md",
        "release-gates-v2.md",
        "quality-review-v2.md",
    ):
        (docs / name).write_text(f"{name}\n", encoding="utf-8")
    return manifest, manifest_path, asset_path, root


def _write_approvals(root: Path, *, approved: bool) -> None:
    manifest_path = root / "build/manifests/g2lex-en-us-gold-expanded.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset = manifest["asset"]
    sidecar = manifest["sidecars"]["pronunciation-provenance"]
    packet_path = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    notice_path = root / "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md"
    licensing_review_path = root / "docs/en-us-gold-expansion/licensing-attribution-review-v2.md"
    approvals = {
        "schema_version": 1,
        "dataset_id": "en-us:gold-expanded",
        "artifact_binding": {
            "asset_sha256": asset["sha256"],
            "asset_logical_sha256": asset["logical_sha256"],
            "baseline_logical_sha256": "b" * 64,
            "manifest_sha256": _sha256(manifest_path),
            "provenance_sidecar_sha256": sidecar["sha256"],
            "dataset_audit_sha256": _sha256(audit_path),
            "notice_sha256": _sha256(notice_path),
            "licensing_review_sha256": _sha256(licensing_review_path),
            "quality_packet_sha256": _sha256(packet_path),
        },
        "reviews": _approved_reviews() if approved else {},
    }
    _write_json(
        root / "docs/en-us-gold-expansion/release-approvals-v2.json", approvals
    )


def _fixture(root: Path, *, approved: bool = True) -> None:
    _candidate_files(root)
    _write_approvals(root, approved=approved)


def _configure_release(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    dist = root / "dist"
    catalog_path = root / "catalog.json"
    monkeypatch.setattr(release_module, "ROOT", root)
    monkeypatch.setattr(release_module, "ASSET_DIR", root / "build/assets")
    monkeypatch.setattr(release_module, "MANIFEST_DIR", root / "build/manifests")
    monkeypatch.setattr(release_module, "REPORT_DIR", root / "build/reports")
    monkeypatch.setattr(release_module, "DIST_DIR", dist)
    monkeypatch.setattr(release_module, "CATALOG_PATH", catalog_path)
    monkeypatch.setattr(release_module, "validate_prebuilt_set", lambda **_kwargs: None)
    monkeypatch.setattr(
        release_module, "validate_espeak_generator_consistency", lambda _records: None
    )
    monkeypatch.setattr(release_module, "validate_all", lambda **_kwargs: None)
    monkeypatch.setattr(
        release_module, "verify_bound_jsonl_gzip_sidecar", lambda *_args, **_kwargs: None
    )

    def write_catalog(_version: str, ids: list[str] | None = None) -> None:
        catalog_path.write_text('{"artifacts": []}\n', encoding="utf-8")

    monkeypatch.setattr(release_module, "build_catalog", write_catalog)
    return dist


def test_preflight_allows_valid_candidate_and_inventory_contains_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    _fixture(root)
    dist = _configure_release(root, monkeypatch)

    release_dir = release_module.prepare_release(
        "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
    )

    audit_source = root / AUDIT_REPORT_RELATIVE_PATH
    staged_audit = release_dir / AUDIT_REPORT_FILENAME
    assert staged_audit.is_file()
    assert staged_audit.read_bytes() == audit_source.read_bytes()
    release = json.loads((release_dir / "release.json").read_text(encoding="utf-8"))
    entry = next(
        item for item in release["files"] if item["name"] == AUDIT_REPORT_FILENAME
    )
    assert entry["sha256"] == _sha256(audit_source)
    assert entry["size"] == audit_source.stat().st_size
    assert release_dir.parent == dist


def test_missing_audit_report_fails_preflight_with_canonical_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    _fixture(root)
    (root / AUDIT_REPORT_RELATIVE_PATH).unlink()
    _configure_release(root, monkeypatch)

    with pytest.raises(FileNotFoundError) as error:
        release_module.prepare_release(
            "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
        )

    assert str(root / AUDIT_REPORT_RELATIVE_PATH) in str(error.value)


def test_preflight_reports_all_missing_inputs_together(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    _fixture(root)
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    notice_path = root / "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md"
    audit_path.unlink()
    notice_path.unlink()
    _configure_release(root, monkeypatch)

    with pytest.raises(FileNotFoundError) as error:
        release_module.prepare_release(
            "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
        )

    message = str(error.value)
    assert str(audit_path) in message
    assert str(notice_path) in message


@pytest.mark.parametrize("content", [b"", b"{not valid json\n"])
def test_empty_or_invalid_audit_report_fails_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: bytes
) -> None:
    root = tmp_path / "root"
    _fixture(root)
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    audit_path.write_bytes(content)
    _configure_release(root, monkeypatch)

    with pytest.raises((FileNotFoundError, ValueError)) as error:
        release_module.prepare_release(
            "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
        )

    assert str(audit_path) in str(error.value)


def test_audit_report_for_another_candidate_fails_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    _fixture(root)
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    audit["candidate"]["asset_sha256"] = "0" * 64
    _write_json(audit_path, audit)
    _configure_release(root, monkeypatch)

    with pytest.raises(ValueError, match="not bound to the exact candidate"):
        release_module.prepare_release(
            "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
        )


def test_audit_report_restored_from_candidate_artifact_allows_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    _fixture(source)
    artifact_dir = tmp_path / "artifact"
    artifact_paths = (
        "LICENSE",
        "build/assets/g2lex-en-us-gold-expanded.g2lex",
        "build/assets/en-us-gold-expanded.pronunciation-provenance.jsonl.gz",
        "build/manifests/g2lex-en-us-gold-expanded.manifest.json",
        AUDIT_REPORT_RELATIVE_PATH.as_posix(),
        "docs/en-us-gold-expansion/ATTRIBUTION.md",
        "docs/en-us-gold-expansion/quality-sample-v2.json",
        "docs/en-us-gold-expansion/release-approvals-v2.json",
        "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md",
        "docs/en-us-gold-expansion/licensing-attribution-review-v2.md",
        "docs/en-us-gold-expansion/layered-contract-v2.md",
        "docs/en-us-gold-expansion/migration-v2.md",
        "docs/en-us-gold-expansion/release-gates-v2.md",
        "docs/en-us-gold-expansion/quality-review-v2.md",
    )
    with zipfile.ZipFile(tmp_path / "candidate.zip", "w") as archive:
        for relative in artifact_paths:
            archive.write(source / relative, relative)
    with zipfile.ZipFile(tmp_path / "candidate.zip") as archive:
        archive.extractall(artifact_dir)

    restored = tmp_path / "restored"
    shutil.copytree(artifact_dir, restored)
    _configure_release(restored, monkeypatch)

    release_dir = release_module.prepare_release(
        "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
    )

    assert (release_dir / AUDIT_REPORT_FILENAME).is_file()


def test_publication_approval_gate_remains_enforced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    _fixture(root, approved=False)
    _configure_release(root, monkeypatch)

    with pytest.raises(ValueError, match="exact-artifact review gates are not passed"):
        release_module.prepare_release(
            "2026.12.31", ids=["en-us:gold-expanded"], from_build=True
        )
