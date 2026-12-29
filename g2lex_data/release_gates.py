from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .common import read_json, sha256_file

APPROVALS_PATH = Path("docs/en-us-gold-expansion/release-approvals-v2.json")
AUDIT_REPORT_PATH = Path("build/reports/en-us-gold-expanded-v2-dataset-audit.json")
QUALITY_PACKET_PATH = Path("docs/en-us-gold-expansion/quality-sample-v2.json")
NOTICE_PATH = Path("docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md")
LICENSING_REVIEW_PATH = Path("docs/en-us-gold-expansion/licensing-attribution-review-v2.md")

_REQUIRED_REVIEWS = {
    "pronunciation_quality": "quality_review_passed",
    "listening": "listening_review_passed",
    "licensing": "publication_review_approved",
    "owner_publication": "owner_publication_approved",
}


def require_en_us_gold_expanded_approvals(
    manifest: Mapping[str, Any],
    *,
    root: Path,
    manifest_path: Path,
    asset_path: Path,
) -> None:
    transform = manifest.get("transform")
    layer_contract = transform.get("layer_contract") if isinstance(transform, Mapping) else None
    asset = manifest.get("asset")
    sidecars = manifest.get("sidecars")
    sidecar = sidecars.get("pronunciation-provenance") if isinstance(sidecars, Mapping) else None
    if not isinstance(layer_contract, Mapping) or not isinstance(asset, Mapping):
        raise TypeError("v2 publication review requires layered asset and manifest metadata")
    if (
        manifest.get("id") != "en-us:gold-expanded"
        or not isinstance(transform, Mapping)
        or transform.get("id") != "en-us-gold-espeak-expansion-v2"
        or layer_contract.get("contract_version") != 2
        or layer_contract.get("schema_version") != 1
        or layer_contract.get("asset_role") != "generated-only"
    ):
        raise ValueError("publication approval gate requires canonical layered contract v2")
    if not isinstance(sidecar, Mapping):
        raise TypeError("v2 publication review requires the bound pronunciation provenance sidecar")

    sidecar_name = sidecar.get("name")
    if not isinstance(sidecar_name, str) or Path(sidecar_name).name != sidecar_name:
        raise ValueError("v2 publication review has an invalid provenance sidecar name")
    sidecar_path = asset_path.parent / sidecar_name
    asset_sha256 = asset.get("sha256")
    sidecar_sha256 = sidecar.get("sha256")
    if not isinstance(asset_sha256, str) or sha256_file(asset_path) != asset_sha256:
        raise ValueError("v2 publication review candidate asset hash does not match the manifest")
    if (
        not isinstance(sidecar_sha256, str)
        or sha256_file(sidecar_path) != sidecar_sha256
        or sidecar.get("asset_sha256") != asset_sha256
    ):
        raise ValueError("v2 publication review provenance sidecar does not match the candidate")

    manifest_sha256 = sha256_file(manifest_path)
    packet_path = root / QUALITY_PACKET_PATH
    audit_path = root / AUDIT_REPORT_PATH
    packet = read_json(packet_path)
    audit = read_json(audit_path)
    packet_sha256 = sha256_file(packet_path)
    audit_sha256 = sha256_file(audit_path)
    baseline = layer_contract.get("baseline")
    if not isinstance(baseline, Mapping) or not isinstance(baseline.get("logical_sha256"), str):
        raise TypeError("v2 publication review has no exact baseline identity")
    baseline_sha256 = baseline["logical_sha256"]
    notice_path = root / NOTICE_PATH
    notice_sha256 = sha256_file(notice_path)
    licensing_review_sha256 = sha256_file(root / LICENSING_REVIEW_PATH)
    notice_text = notice_path.read_text(encoding="utf-8")
    if asset_sha256 not in notice_text or sidecar_sha256 not in notice_text:
        raise ValueError("v2 notice is not bound to the exact candidate asset and sidecar")

    if (
        packet.get("asset", {}).get("asset_sha256") != asset_sha256
        or packet.get("manifest", {}).get("sha256") != manifest_sha256
        or packet.get("sidecar", {}).get("sha256") != sidecar_sha256
    ):
        raise ValueError("quality review packet is not bound to the exact candidate build")
    if (
        audit.get("candidate", {}).get("asset_sha256") != asset_sha256
        or audit.get("manifest", {}).get("sha256") != manifest_sha256
        or audit.get("sidecar", {}).get("sha256") != sidecar_sha256
    ):
        raise ValueError("dataset audit report is not bound to the exact candidate build")
    if not audit.get("accounting", {}).get("complete"):
        raise ValueError("dataset audit report does not record complete accounting")
    typed_comparison = audit.get("baseline_identity", {}).get("typed_entry_comparison", {})
    if typed_comparison.get("typed_value_or_normalized_key_mismatch_count") != 0:
        raise ValueError("dataset audit report does not prove exact typed baseline preservation")

    expected_counts = {
        "generated_words": 200,
        "sentence_contexts": 50,
        "regression_sentence_contexts": 3,
        "required_regression_cases": 50,
    }
    if any(len(packet.get(name, [])) != count for name, count in expected_counts.items()):
        raise ValueError("quality packet is missing required samples or regression contexts")
    sampling = packet.get("sampling", {})
    if sampling.get("selected_count") != 200 or sampling.get("quota_per_stratum") != 50:
        raise ValueError("quality packet does not use the required deterministic sample quota")
    expected_strata = {
        "short_1_to_4": 50,
        "medium_5_to_8": 50,
        "long_9_plus": 50,
        "orthographic_or_phonetic_risk": 50,
    }
    if sampling.get("selected_counts_by_stratum") != expected_strata:
        raise ValueError("quality packet does not contain the required 50-per-stratum sample")
    sample_keys = {row.get("normalized_key") for row in packet["generated_words"] if isinstance(row, Mapping)}
    if len(sample_keys) != 200:
        raise ValueError("quality packet generated-word sample is not distinct")

    approvals = read_json(root / APPROVALS_PATH)
    if approvals.get("schema_version") != 1 or approvals.get("dataset_id") != "en-us:gold-expanded":
        raise ValueError("unsupported v2 publication approval record")
    expected_binding = {
        "asset_sha256": asset_sha256,
        "asset_logical_sha256": asset.get("logical_sha256"),
        "baseline_logical_sha256": baseline_sha256,
        "manifest_sha256": manifest_sha256,
        "provenance_sidecar_sha256": sidecar_sha256,
        "dataset_audit_sha256": audit_sha256,
        "notice_sha256": notice_sha256,
        "licensing_review_sha256": licensing_review_sha256,
        "quality_packet_sha256": packet_sha256,
    }
    if approvals.get("artifact_binding") != expected_binding:
        raise ValueError("publication approvals are stale or do not match the exact candidate hashes")

    reviews = approvals.get("reviews")
    if not isinstance(reviews, Mapping):
        raise TypeError("v2 publication approval records are missing")
    pending: list[str] = []
    for name, expected_status in _REQUIRED_REVIEWS.items():
        review = reviews.get(name)
        if not isinstance(review, Mapping):
            pending.append(name)
            continue
        complete = all(
            isinstance(review.get(field), str) and review[field].strip()
            for field in ("reviewer", "reviewed_at", "evidence")
        )
        if review.get("status") != expected_status or not complete:
            pending.append(name)
    if pending:
        raise ValueError(f"exact-artifact review gates are not passed: {', '.join(pending)}")

    if packet.get("review_status") != "reviewed":
        raise ValueError("quality packet is not fully reviewed")
    if not _all_rows_reviewed(packet, "generated_words", "sentence_contexts", "regression_sentence_contexts", "required_regression_cases"):
        raise ValueError("quality packet contains pending sample or regression dispositions")
    if packet.get("voice_profile", {}).get("status") != "rendered":
        raise ValueError("listening approval requires the pinned review voice to be rendered")
    if not _all_audio_reviewed(packet, "generated_words", "sentence_contexts", "regression_sentence_contexts"):
        raise ValueError("listening approval requires rendered, hash-bound sample and context audio")


def _all_rows_reviewed(packet: Mapping[str, Any], *collections: str) -> bool:
    for collection in collections:
        rows = packet.get(collection)
        if not isinstance(rows, list) or not rows:
            return False
        for row in rows:
            if not isinstance(row, Mapping):
                return False
            if (
                row.get("review_status") != "reviewed"
                or row.get("disposition") in {None, "pending_review", "pending_context_review", "pending_context_capture"}
                or not isinstance(row.get("reviewer"), str)
                or not row["reviewer"].strip()
                or not isinstance(row.get("evidence"), list)
                or not row["evidence"]
            ):
                return False
    return True


def _all_audio_reviewed(packet: Mapping[str, Any], *collections: str) -> bool:
    for collection in collections:
        rows = packet.get(collection)
        if not isinstance(rows, list) or not rows:
            return False
        for row in rows:
            if not isinstance(row, Mapping):
                return False
            audio_sha256 = row.get("audio_sha256")
            if (
                row.get("audio_status") != "rendered"
                or not isinstance(row.get("audio_path"), str)
                or not row["audio_path"].strip()
                or not isinstance(audio_sha256, str)
                or re.fullmatch(r"[0-9a-f]{64}", audio_sha256) is None
                or row.get("review_status") != "reviewed"
            ):
                return False
    return True
