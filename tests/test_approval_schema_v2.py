from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from g2lex_data.common import AUDIT_REPORT_RELATIVE_PATH
from g2lex_data.release_gates import (
    APPROVAL_SCHEMA_ID,
    APPROVAL_SCHEMA_VERSION,
    ARTIFACT_BINDING_FIELDS,
    LEGACY_APPROVAL_SCHEMA_VERSION,
    build_schema_v2_approval_record,
    migrate_approvals_v1_to_v2,
    require_en_us_gold_expanded_approvals,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def _row(*, audio: bool = False) -> dict[str, Any]:
    row = {
        "review_status": "reviewed",
        "reviewer": "reviewer-1",
        "disposition": "accepted",
        "evidence": ["review evidence"],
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


def _reviews() -> dict[str, dict[str, str]]:
    statuses = {
        "pronunciation_quality": "quality_review_passed",
        "listening": "listening_review_passed",
        "licensing": "publication_review_approved",
        "owner_publication": "owner_publication_approved",
    }
    return {
        name: {
            "status": status,
            "reviewer": "reviewer-1",
            "reviewed_at": "2027-01-01T00:00:00Z",
            "evidence": f"review evidence for {name}",
        }
        for name, status in statuses.items()
    }


def _fixture(root: Path) -> tuple[dict[str, Any], Path, Path]:
    asset_path = root / "build/assets/g2lex-en-us-gold-expanded.g2lex"
    sidecar_path = root / "build/assets/en-us-gold-expanded.pronunciation-provenance.jsonl.gz"
    manifest_path = root / "build/manifests/g2lex-en-us-gold-expanded.manifest.json"
    asset_path.parent.mkdir(parents=True)
    asset_path.write_bytes(b"generated candidate")
    sidecar_path.write_bytes(b"bound provenance")
    asset_sha = _sha(asset_path)
    sidecar_sha = _sha(sidecar_path)
    manifest = {
        "id": "en-us:gold-expanded",
        "data_version": "2026.12.31",
        "source": {
            "provider": "LexHint, KokoroG2P and eSpeak-NG",
            "license_expression": "CC-BY-SA-4.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "attribution": "reviewed attribution",
            "revision": "2026.09.09",
        },
        "asset": {
            "name": asset_path.name,
            "sha256": asset_sha,
            "logical_sha256": "a" * 64,
        },
        "sidecars": {
            "pronunciation-provenance": {
                "kind": "pronunciation-provenance",
                "name": sidecar_path.name,
                "sha256": sidecar_sha,
                "asset_sha256": asset_sha,
            }
        },
        "transform": {
            "id": "en-us-gold-espeak-expansion-v2",
            "inputs": {"espeak_voice": "en-us", "quality_review_status": "quality_review_passed"},
            "quality_status": "quality_review_passed",
            "license_status": "publication_review_approved",
            "layer_contract": {
                "contract_version": 2,
                "schema_version": 1,
                "asset_role": "generated-only",
                "baseline": {"logical_sha256": "b" * 64},
                "provenance": {"kind": "pronunciation-provenance", "schema_version": 1},
            },
        },
    }
    _write_json(manifest_path, manifest)
    manifest_sha = _sha(manifest_path)
    audio = _row(audio=True)
    case = _row()
    packet = {
        "asset": {"asset_sha256": asset_sha},
        "manifest": {"sha256": manifest_sha},
        "sidecar": {"sha256": sidecar_sha},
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
        "generated_words": [{**audio, "normalized_key": f"sample-{index}"} for index in range(200)],
        "sentence_contexts": [audio] * 50,
        "regression_sentence_contexts": [audio] * 3,
        "required_regression_cases": [case] * 50,
    }
    packet_path = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    _write_json(packet_path, packet)
    audit_path = root / AUDIT_REPORT_RELATIVE_PATH
    _write_json(
        audit_path,
        {
            "candidate": {"asset_sha256": asset_sha, "logical_sha256": "a" * 64},
            "manifest": {"sha256": manifest_sha},
            "sidecar": {"sha256": sidecar_sha},
            "baseline_identity": {
                "logical_sha256": "b" * 64,
                "typed_entry_comparison": {
                    "typed_value_or_normalized_key_mismatch_count": 0
                },
            },
            "accounting": {"complete": True},
        },
    )
    notice = root / "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md"
    notice.write_text(
        f"Data version: `2026.12.31`\nasset {asset_sha}; sidecar {sidecar_sha}\n",
        encoding="utf-8",
    )
    (root / "docs/en-us-gold-expansion/licensing-attribution-review-v2.md").write_text(
        f"Reviewed CC-BY-SA-4.0 for candidate {asset_sha}.\n", encoding="utf-8"
    )
    return manifest, manifest_path, asset_path


def _legacy_approvals(root: Path, manifest_path: Path, asset_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset = manifest["asset"]
    sidecar = manifest["sidecars"]["pronunciation-provenance"]
    packet = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    audit = root / AUDIT_REPORT_RELATIVE_PATH
    notice = root / "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md"
    licensing = root / "docs/en-us-gold-expansion/licensing-attribution-review-v2.md"
    return {
        "schema_version": LEGACY_APPROVAL_SCHEMA_VERSION,
        "dataset_id": "en-us:gold-expanded",
        "artifact_binding": {
            "asset_sha256": asset["sha256"],
            "asset_logical_sha256": asset["logical_sha256"],
            "baseline_logical_sha256": "b" * 64,
            "manifest_sha256": _sha(manifest_path),
            "provenance_sidecar_sha256": sidecar["sha256"],
            "dataset_audit_sha256": _sha(audit),
            "notice_sha256": _sha(notice),
            "licensing_review_sha256": _sha(licensing),
            "quality_packet_sha256": _sha(packet),
        },
        "reviews": _reviews(),
    }


def _schema_v2_fixture(tmp_path: Path) -> tuple[Path, Path, Path, Path, dict[str, Any]]:
    manifest, manifest_path, asset_path = _fixture(tmp_path)
    legacy = _legacy_approvals(tmp_path, manifest_path, asset_path)
    migrated = build_schema_v2_approval_record(
        legacy,
        manifest=manifest,
        root=tmp_path,
        manifest_path=manifest_path,
        asset_path=asset_path,
    )
    approvals_path = tmp_path / "docs/en-us-gold-expansion/release-approvals-v2.json"
    _write_json(approvals_path, migrated)
    return tmp_path, manifest_path, asset_path, approvals_path, migrated


def test_schema_v2_identical_reviewed_candidate_passes(tmp_path: Path) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require_en_us_gold_expanded_approvals(
        manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
    )


def test_every_legacy_binding_mismatch_field_is_reported(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path = _fixture(tmp_path)
    approvals = _legacy_approvals(tmp_path, manifest_path, asset_path)
    for index, field in enumerate(ARTIFACT_BINDING_FIELDS):
        approvals["artifact_binding"][field] = f"{index:x}" * 64
    path = tmp_path / "docs/en-us-gold-expansion/release-approvals-v2.json"
    _write_json(path, approvals)

    with pytest.raises(ValueError) as error:
        require_en_us_gold_expanded_approvals(
            manifest, root=tmp_path, manifest_path=manifest_path, asset_path=asset_path
        )
    message = str(error.value)
    for field in ARTIFACT_BINDING_FIELDS:
        assert field in message


def test_migration_preserves_reviews_and_does_not_reinterpret_legacy(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path = _fixture(tmp_path)
    legacy = _legacy_approvals(tmp_path, manifest_path, asset_path)
    approvals_path = tmp_path / "docs/en-us-gold-expansion/release-approvals-v2.json"
    _write_json(approvals_path, legacy)

    migrated = migrate_approvals_v1_to_v2(
        root=tmp_path,
        manifest=manifest,
        manifest_path=manifest_path,
        asset_path=asset_path,
    )

    assert migrated["schema_version"] == APPROVAL_SCHEMA_VERSION
    assert migrated["schema_id"] == APPROVAL_SCHEMA_ID
    assert migrated["reviews"] == legacy["reviews"]
    assert migrated["migration"]["from_schema_version"] == LEGACY_APPROVAL_SCHEMA_VERSION
    assert migrated["migration"]["preserved_human_reviews"] is True
    assert "artifact_binding" not in migrated

    # A legacy record with changed semantic content is rejected, not silently migrated.
    manifest["transform"]["inputs"]["espeak_voice"] = "en-gb"
    _write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="stale|match|not bound"):
        build_schema_v2_approval_record(
            legacy,
            manifest=manifest,
            root=tmp_path,
            manifest_path=manifest_path,
            asset_path=asset_path,
        )


def test_changed_pronunciations_invalidate_schema_v2_approval(tmp_path: Path) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["asset"]["logical_sha256"] = "c" * 64
    _write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="asset_logical_sha256"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_changed_licensing_or_provenance_invalidates_schema_v2_approval(tmp_path: Path) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source"]["license_expression"] = "MIT"
    _write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="licensing_sha256"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )

    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(
        tmp_path / "provenance"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sidecar_path = asset_path.parent / manifest["sidecars"]["pronunciation-provenance"]["name"]
    sidecar_path.write_bytes(b"changed provenance")
    manifest["sidecars"]["pronunciation-provenance"]["sha256"] = _sha(sidecar_path)
    _write_json(manifest_path, manifest)
    with pytest.raises(ValueError, match="provenance_sha256"):
        require_en_us_gold_expanded_approvals(
            manifest, root=tmp_path / "provenance", manifest_path=manifest_path, asset_path=asset_path
        )


def test_modified_binary_artifact_fails_integrity_check(tmp_path: Path) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset_path.write_bytes(b"tampered binary")
    with pytest.raises(ValueError, match="candidate asset hash does not match"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_release_version_change_alone_keeps_semantic_review_evidence(tmp_path: Path) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["data_version"] = "2027.01.01"
    _write_json(manifest_path, manifest)
    # The quality packet and audit still carry old packaging hashes. Under the
    # semantic schema they remain valid because their reviewed content and
    # logical identities did not change.
    require_en_us_gold_expanded_approvals(
        manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
    )


def test_existing_reviewed_regressions_remain_fixed() -> None:
    packet_path = Path("docs/en-us-gold-expansion/quality-sample-v2.json")
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    required = {row["word"]: row for row in packet["required_regression_cases"]}
    for word in ("interfered", "decisions", "unlived"):
        assert word in required
        assert required[word]["review_status"] == "reviewed"
        assert required[word]["expected_output"]
    regression_texts = {row["text"] for row in packet["regression_sentence_contexts"]}
    assert "I see interfered decisions." in regression_texts
    assert "He unlived his former life." in regression_texts
    assert "An unlived life." in regression_texts
    assert all(row["review_status"] == "reviewed" for row in packet["regression_sentence_contexts"])


def test_reviewed_exception_contract_keeps_unlived_scope() -> None:
    from g2lex_data.config import load_config
    from g2lex_data.transforms.en_us_gold_espeak_expansion import _reviewed_exception_payload

    record = load_config().asset("en-us:gold-expanded")
    payload = _reviewed_exception_payload(record.transform_inputs or {})
    assert len(payload["records"]) == 1
    record_payload = payload["records"][0]
    assert record_payload["normalized_key"] == "unlived"
    assert record_payload["kokoro_v1"] == "ʌnlˈɪvd"
    assert record_payload["scope"] == "lexical_token"
    assert record_payload["overrides_exact_baseline"] is False


def test_volatile_source_resolution_metadata_does_not_change_licensing_identity(
    tmp_path: Path,
) -> None:
    root, manifest_path, asset_path, _approvals_path, _approvals = _schema_v2_fixture(tmp_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source"]["resolved"] = {
        "provider": "lexhint",
        "dataset_version": "2026.09.09",
        "schema_version": "10",
        "sqlite_sha256": "e" * 64,
        "sqlite_size": 123,
    }
    _write_json(manifest_path, manifest)
    from g2lex_data.release_gates import semantic_identity_for_manifest

    baseline = semantic_identity_for_manifest(
        manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
    )

    manifest["source"]["resolved"]["release_published_at"] = "2026-09-09T16:36:03Z"
    manifest["source"]["resolved"]["path"] = "lexhint.sqlite3"
    _write_json(manifest_path, manifest)
    updated = semantic_identity_for_manifest(
        manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
    )
    assert updated["licensing_sha256"] == baseline["licensing_sha256"]
    assert updated["semantic_identity_sha256"] == baseline["semantic_identity_sha256"]
