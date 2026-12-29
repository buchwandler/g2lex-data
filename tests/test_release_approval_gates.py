from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from g2lex_data.release_gates import require_en_us_gold_expanded_approvals


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def _review_row(*, audio: bool = False) -> dict[str, Any]:
    row = {
        "review_status": "reviewed",
        "reviewer": "reviewer-1",
        "disposition": "accepted",
        "evidence": ["review evidence"],
    }
    if audio:
        row.update({"audio_status": "rendered", "audio_path": "review/sample.wav", "audio_sha256": "d" * 64})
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
            "reviewer": "reviewer-1",
            "reviewed_at": "2027-01-01T00:00:00Z",
            "evidence": f"review evidence for {name}",
        }
        for name, status in statuses.items()
    }


def _fixture(root: Path) -> tuple[dict[str, Any], Path, Path, Path]:
    asset_path = root / "build/assets/g2lex-en-us-gold-expanded.g2lex"
    sidecar_path = root / "build/assets/en-us-gold-expanded.pronunciation-provenance.jsonl.gz"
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
                "name": sidecar_path.name,
                "sha256": sidecar_sha256,
                "asset_sha256": asset_sha256,
            }
        },
        "transform": {
            "id": "en-us-gold-espeak-expansion-v2",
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
        "generated_words": [{**row, "normalized_key": f"sample-{index}"} for index in range(200)],
        "sentence_contexts": [row] * 50,
        "regression_sentence_contexts": [row] * 3,
        "required_regression_cases": [case] * 50,
    }
    packet_path = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    _write_json(packet_path, packet)
    audit_path = root / "build/reports/en-us-gold-expanded-v2-dataset-audit.json"
    _write_json(
        audit_path,
        {
            "candidate": {"asset_sha256": asset_sha256},
            "manifest": {"sha256": manifest_sha256},
            "sidecar": {"sha256": sidecar_sha256},
            "accounting": {"complete": True},
            "baseline_identity": {
                "typed_entry_comparison": {"typed_value_or_normalized_key_mismatch_count": 0}
            },
        },
    )
    notice_path = root / "docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md"
    notice_path.write_text(f"asset {asset_sha256}; sidecar {sidecar_sha256}\n", encoding="utf-8")
    (root / "docs/en-us-gold-expansion/licensing-attribution-review-v2.md").write_text(
        "candidate-specific review\n", encoding="utf-8"
    )
    return manifest, manifest_path, asset_path, root


def _write_approvals(root: Path, *, approved: bool) -> None:
    manifest_path = root / "build/manifests/g2lex-en-us-gold-expanded.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset = manifest["asset"]
    sidecar = manifest["sidecars"]["pronunciation-provenance"]
    packet_path = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    audit_path = root / "build/reports/en-us-gold-expanded-v2-dataset-audit.json"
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
    _write_json(root / "docs/en-us-gold-expansion/release-approvals-v2.json", approvals)


def test_exact_candidate_approvals_pass_when_every_bound_gate_is_complete(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=True)

    require_en_us_gold_expanded_approvals(
        manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
    )


def test_pending_approvals_block_publication(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=False)

    with pytest.raises(ValueError, match="exact-artifact review gates are not passed"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_stale_approval_binding_blocks_publication(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=True)
    approval_path = root / "docs/en-us-gold-expansion/release-approvals-v2.json"
    approvals = json.loads(approval_path.read_text(encoding="utf-8"))
    approvals["artifact_binding"]["asset_sha256"] = "0" * 64
    _write_json(approval_path, approvals)

    with pytest.raises(ValueError, match="stale or do not match"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_tampered_packet_blocks_publication(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=True)
    packet_path = root / "docs/en-us-gold-expansion/quality-sample-v2.json"
    packet_path.write_text(packet_path.read_text(encoding="utf-8") + " ", encoding="utf-8")

    with pytest.raises(ValueError, match="stale or do not match"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_missing_or_tampered_sidecar_blocks_publication(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=True)
    sidecar_path = asset_path.parent / manifest["sidecars"]["pronunciation-provenance"]["name"]
    sidecar_path.write_bytes(b"tampered")

    with pytest.raises(ValueError, match="sidecar does not match"):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )


def test_missing_sidecar_blocks_publication(tmp_path: Path) -> None:
    manifest, manifest_path, asset_path, root = _fixture(tmp_path)
    _write_approvals(root, approved=True)
    sidecar_path = asset_path.parent / manifest["sidecars"]["pronunciation-provenance"]["name"]
    sidecar_path.unlink()

    with pytest.raises(FileNotFoundError):
        require_en_us_gold_expanded_approvals(
            manifest, root=root, manifest_path=manifest_path, asset_path=asset_path
        )
