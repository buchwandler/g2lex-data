from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .canonical import (
    canonical_audit_sha256,
    canonical_generator_metadata,
    canonical_licensing_document,
    canonical_listening_review_sha256,
    canonical_pronunciation_review_sha256,
    canonical_sha256,
    canonical_sidecar_sha256,
    strip_volatile_metadata,
)
from .common import AUDIT_REPORT_RELATIVE_PATH, read_json, sha256_file

APPROVALS_PATH = Path("docs/en-us-gold-expansion/release-approvals-v2.json")
AUDIT_REPORT_PATH = AUDIT_REPORT_RELATIVE_PATH
QUALITY_PACKET_PATH = Path("docs/en-us-gold-expansion/quality-sample-v2.json")
NOTICE_PATH = Path("docs/en-us-gold-expansion/NOTICE-en-us-gold-expanded-v2.md")
LICENSING_REVIEW_PATH = Path("docs/en-us-gold-expansion/licensing-attribution-review-v2.md")

LEGACY_APPROVAL_SCHEMA_VERSION = 1
APPROVAL_SCHEMA_VERSION = 2
APPROVAL_SCHEMA_ID = "g2lex-data.en-us-gold-expanded.release-approval.v2"

ARTIFACT_BINDING_FIELDS = (
    "asset_sha256",
    "asset_logical_sha256",
    "baseline_logical_sha256",
    "manifest_sha256",
    "provenance_sidecar_sha256",
    "dataset_audit_sha256",
    "notice_sha256",
    "licensing_review_sha256",
    "quality_packet_sha256",
)

SEMANTIC_BINDING_FIELDS = (
    "asset_logical_sha256",
    "baseline_logical_sha256",
    "transform_configuration_sha256",
    "provenance_sha256",
    "licensing_sha256",
    "pronunciation_review_sha256",
    "listening_review_sha256",
    "audit_accounting_sha256",
)

_REQUIRED_REVIEWS = {
    "pronunciation_quality": "quality_review_passed",
    "listening": "listening_review_passed",
    "licensing": "publication_review_approved",
    "owner_publication": "owner_publication_approved",
}


def _format_binding_mismatches(
    *,
    actual_binding: object,
    expected_binding: Mapping[str, object],
    fields: tuple[str, ...],
) -> list[str]:
    if not isinstance(actual_binding, Mapping):
        return [
            f"{field}: approved=<missing> actual={expected_binding.get(field)}"
            for field in fields
        ]
    mismatches: list[str] = []
    for field in fields:
        approver_value = actual_binding.get(field)
        actual_value = expected_binding.get(field)
        if approver_value != actual_value:
            mismatches.append(
                f"{field}: approved={approver_value!r} actual={actual_value!r}"
            )
    extras = sorted(set(actual_binding) - set(fields))
    if extras:
        mismatches.append(
            "unexpected binding fields: " + ", ".join(str(item) for item in extras)
        )
    return mismatches


def _canonical_transform_configuration(manifest: Mapping[str, Any]) -> dict[str, Any]:
    transform = manifest.get("transform")
    transform = transform if isinstance(transform, Mapping) else {}
    inputs = transform.get("inputs")
    normalized_inputs = strip_volatile_metadata(inputs) if isinstance(inputs, Mapping) else {}
    if isinstance(normalized_inputs, dict):
        generator = normalized_inputs.get("generator")
        if isinstance(generator, Mapping):
            normalized_inputs["generator"] = canonical_generator_metadata(generator)
            if not normalized_inputs.get("espeak_git_revision"):
                normalized_inputs["generator"].pop("git_revision", None)
    return {
        "contract_version": manifest.get("contract_version"),
        "id": transform.get("id"),
        "inputs": normalized_inputs,
        "layer_contract": strip_volatile_metadata(transform.get("layer_contract")),
        "quality_status": transform.get("quality_status"),
        "license_status": transform.get("license_status"),
    }


def _expected_semantic_binding(
    manifest: Mapping[str, Any],
    *,
    root: Path,
    manifest_path: Path,
    asset_path: Path,
    packet: Mapping[str, Any],
    audit: Mapping[str, Any],
    sidecar_path: Path,
) -> dict[str, Any]:
    layer_contract = (
        manifest.get("transform", {}).get("layer_contract")
        if isinstance(manifest.get("transform"), Mapping)
        else None
    )
    layer_contract = layer_contract if isinstance(layer_contract, Mapping) else {}
    baseline = layer_contract.get("baseline")
    baseline = baseline if isinstance(baseline, Mapping) else {}
    asset = manifest.get("asset")
    asset = asset if isinstance(asset, Mapping) else {}
    notice_path = root / NOTICE_PATH
    licensing_review_path = root / LICENSING_REVIEW_PATH
    notice_text = notice_path.read_text(encoding="utf-8")
    licensing_review_text = licensing_review_path.read_text(encoding="utf-8")
    components: dict[str, Any] = {
        "asset_logical_sha256": asset.get("logical_sha256"),
        "baseline_logical_sha256": baseline.get("logical_sha256"),
        "transform_configuration_sha256": canonical_sha256(
            _canonical_transform_configuration(manifest)
        ),
        "provenance_sha256": canonical_sidecar_sha256(sidecar_path),
        "licensing_sha256": canonical_sha256(
            canonical_licensing_document(
                manifest,
                notice_text=notice_text,
                licensing_review_text=licensing_review_text,
            )
        ),
        "pronunciation_review_sha256": canonical_pronunciation_review_sha256(packet),
        "listening_review_sha256": canonical_listening_review_sha256(packet),
        "audit_accounting_sha256": canonical_audit_sha256(audit),
    }
    components["semantic_identity_sha256"] = canonical_sha256(
        {key: components[key] for key in SEMANTIC_BINDING_FIELDS}
    )
    return components


def _validate_common_contract(
    manifest: Mapping[str, Any],
    *,
    root: Path,
    manifest_path: Path,
    asset_path: Path,
) -> tuple[Mapping[str, Any], Mapping[str, Any], Mapping[str, Any], Path]:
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
    if asset.get("entry_count") is not None and asset.get("logical_sha256") is not None:
        import g2lex

        try:
            inspected = g2lex.inspect_file(asset_path)
        except Exception as error:
            raise ValueError(
                f"v2 publication review candidate asset cannot be inspected: {error}"
            ) from error
        if (
            inspected.get("entry_count") != asset.get("entry_count")
            or inspected.get("logical_sha256") != asset.get("logical_sha256")
        ):
            raise ValueError(
                "v2 publication review candidate asset logical identity does not match the manifest"
            )
    return transform, asset, sidecar, sidecar_path


def _validate_reviews_and_evidence(
    packet: Mapping[str, Any],
    approvals: Mapping[str, Any],
) -> None:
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
    if packet.get("review_status") != "reviewed":
        raise ValueError("quality packet is not fully reviewed")
    if not _all_rows_reviewed(packet, "generated_words", "sentence_contexts", "regression_sentence_contexts", "required_regression_cases"):
        raise ValueError("quality packet contains pending sample or regression dispositions")
    if packet.get("voice_profile", {}).get("status") != "rendered":
        raise ValueError("listening approval requires the pinned review voice to be rendered")
    if not _all_audio_reviewed(packet, "generated_words", "sentence_contexts", "regression_sentence_contexts"):
        raise ValueError("listening approval requires rendered, hash-bound sample and context audio")


def _require_legacy_approvals(
    approvals: Mapping[str, Any],
    *,
    root: Path,
    manifest: Mapping[str, Any],
    manifest_path: Path,
    asset_path: Path,
    asset: Mapping[str, Any],
    layer_contract: Mapping[str, Any],
    packet: Mapping[str, Any],
    audit: Mapping[str, Any],
    sidecar: Mapping[str, Any],
) -> None:
    asset_sha256 = asset.get("sha256")
    manifest_sha256 = sha256_file(manifest_path)
    audit_sha256 = sha256_file(root / AUDIT_REPORT_PATH)
    packet_sha256 = sha256_file(root / QUALITY_PACKET_PATH)
    baseline = layer_contract.get("baseline")
    if not isinstance(baseline, Mapping) or not isinstance(baseline.get("logical_sha256"), str):
        raise TypeError("v2 publication review has no exact baseline identity")
    baseline_sha256 = baseline["logical_sha256"]
    notice_path = root / NOTICE_PATH
    notice_sha256 = sha256_file(notice_path)
    licensing_review_sha256 = sha256_file(root / LICENSING_REVIEW_PATH)
    notice_text = notice_path.read_text(encoding="utf-8")
    sidecar_sha256 = sidecar.get("sha256")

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
    mismatches = _format_binding_mismatches(
        actual_binding=approvals.get("artifact_binding"),
        expected_binding=expected_binding,
        fields=ARTIFACT_BINDING_FIELDS,
    )
    if mismatches:
        raise ValueError(
            "publication approvals are stale or do not match the exact candidate hashes:\n"
            + "\n".join(mismatches)
        )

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

def _require_schema_v2_approvals(
    approvals: Mapping[str, Any],
    *,
    root: Path,
    manifest: Mapping[str, Any],
    manifest_path: Path,
    asset_path: Path,
    asset: Mapping[str, Any],
    layer_contract: Mapping[str, Any],
    packet: Mapping[str, Any],
    audit: Mapping[str, Any],
    sidecar_path: Path,
) -> None:
    expected_semantic = _expected_semantic_binding(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
        packet=packet,
        audit=audit,
        sidecar_path=sidecar_path,
    )
    mismatches = _format_binding_mismatches(
        actual_binding=approvals.get("semantic_binding"),
        expected_binding=expected_semantic,
        fields=(*SEMANTIC_BINDING_FIELDS, "semantic_identity_sha256"),
    )
    if mismatches:
        raise ValueError(
            "approval semantic binding is stale or does not match the candidate:\n"
            + "\n".join(mismatches)
        )

    if not audit.get("accounting", {}).get("complete"):
        raise ValueError("dataset audit report does not record complete accounting")
    typed_comparison = audit.get("baseline_identity", {}).get("typed_entry_comparison", {})
    if typed_comparison.get("typed_value_or_normalized_key_mismatch_count") != 0:
        raise ValueError("dataset audit report does not prove exact typed baseline preservation")
    audit_candidate = audit.get("candidate", {})
    if isinstance(audit_candidate, Mapping):
        logical = audit_candidate.get("logical_sha256")
        if logical is not None and logical != asset.get("logical_sha256"):
            raise ValueError(
                "dataset audit report candidate logical identity does not match the candidate asset"
            )
    audit_baseline = audit.get("baseline_identity", {})
    if isinstance(audit_baseline, Mapping):
        logical = audit_baseline.get("logical_sha256")
        baseline = layer_contract.get("baseline", {})
        if (
            isinstance(logical, str)
            and isinstance(baseline, Mapping)
            and logical != baseline.get("logical_sha256")
        ):
            raise ValueError("dataset audit report baseline identity does not match the manifest")


def require_en_us_gold_expanded_approvals(
    manifest: Mapping[str, Any],
    *,
    root: Path,
    manifest_path: Path,
    asset_path: Path,
    approvals: Mapping[str, Any] | None = None,
) -> None:
    from .canonical import canonical_manifest_sha256

    if canonical_manifest_sha256(manifest) != canonical_manifest_sha256(
        read_json(manifest_path)
    ):
        raise ValueError("publication approval manifest argument does not match the manifest file")
    transform, asset, sidecar, sidecar_path = _validate_common_contract(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
    )
    layer_contract = transform.get("layer_contract")
    assert isinstance(layer_contract, Mapping)
    packet_path = root / QUALITY_PACKET_PATH
    audit_path = root / AUDIT_REPORT_PATH
    packet = read_json(packet_path)
    audit = read_json(audit_path)
    if approvals is None:
        approvals = read_json(root / APPROVALS_PATH)
    schema_version = approvals.get("schema_version")
    if approvals.get("dataset_id") != "en-us:gold-expanded":
        raise ValueError("unsupported v2 publication approval record")
    if schema_version == LEGACY_APPROVAL_SCHEMA_VERSION:
        # Legacy schema-1 records are never reinterpreted as semantic approvals.
        _require_legacy_approvals(
            approvals,
            root=root,
            manifest=manifest,
            manifest_path=manifest_path,
            asset_path=asset_path,
            asset=asset,
            layer_contract=layer_contract,
            packet=packet,
            audit=audit,
            sidecar=sidecar,
        )
    elif schema_version == APPROVAL_SCHEMA_VERSION:
        if approvals.get("schema_id") != APPROVAL_SCHEMA_ID:
            raise ValueError("unsupported v2 publication approval schema identifier")
        _require_schema_v2_approvals(
            approvals,
            root=root,
            manifest=manifest,
            manifest_path=manifest_path,
            asset_path=asset_path,
            asset=asset,
            layer_contract=layer_contract,
            packet=packet,
            audit=audit,
            sidecar_path=sidecar_path,
        )
    else:
        raise ValueError(
            f"unsupported v2 publication approval schema_version: {schema_version!r}"
        )
    _validate_reviews_and_evidence(packet, approvals)


def build_schema_v2_approval_record(
    legacy_approvals: Mapping[str, Any],
    *,
    manifest: Mapping[str, Any],
    root: Path,
    manifest_path: Path,
    asset_path: Path,
    require_exact_legacy_binding: bool = True,
) -> dict[str, Any]:
    """Explicitly migrate a schema-1 exact-build approval to schema 2.

    The migration preserves the human review records byte-for-byte. It never
    creates, modifies or infers a human approval. Legacy exact bindings are
    verified before migration unless explicitly disabled by a caller that is
    performing a separately audited recovery.
    """
    if legacy_approvals.get("schema_version") != LEGACY_APPROVAL_SCHEMA_VERSION:
        raise ValueError("approval migration requires an explicit schema_version 1 record")
    if legacy_approvals.get("dataset_id") != "en-us:gold-expanded":
        raise ValueError("approval migration requires the en-us:gold-expanded dataset")
    transform, asset, sidecar, sidecar_path = _validate_common_contract(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
    )
    layer_contract = transform.get("layer_contract")
    assert isinstance(layer_contract, Mapping)
    packet = read_json(root / QUALITY_PACKET_PATH)
    audit = read_json(root / AUDIT_REPORT_PATH)
    if require_exact_legacy_binding:
        _require_legacy_approvals(
            legacy_approvals,
            root=root,
            manifest=manifest,
            manifest_path=manifest_path,
            asset_path=asset_path,
            asset=asset,
            layer_contract=layer_contract,
            packet=packet,
            audit=audit,
            sidecar=sidecar,
        )
    _validate_reviews_and_evidence(packet, legacy_approvals)
    semantic_binding = _expected_semantic_binding(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
        packet=packet,
        audit=audit,
        sidecar_path=sidecar_path,
    )
    reviews = legacy_approvals.get("reviews")
    if not isinstance(reviews, Mapping):
        raise TypeError("legacy approval reviews are missing")
    return {
        "schema_version": APPROVAL_SCHEMA_VERSION,
        "schema_id": APPROVAL_SCHEMA_ID,
        "dataset_id": "en-us:gold-expanded",
        "semantic_binding": semantic_binding,
        "reviews": {
            name: dict(review) if isinstance(review, Mapping) else review
            for name, review in reviews.items()
        },
        "migration": {
            "from_schema_version": LEGACY_APPROVAL_SCHEMA_VERSION,
            "preserved_human_reviews": True,
            "legacy_artifact_binding": dict(legacy_approvals.get("artifact_binding", {})),
        },
    }


def migrate_approvals_v1_to_v2(
    *,
    root: Path,
    manifest: Mapping[str, Any],
    manifest_path: Path,
    asset_path: Path,
    approvals_path: Path | None = None,
    require_exact_legacy_binding: bool = True,
) -> dict[str, Any]:
    source_path = root / APPROVALS_PATH if approvals_path is None else approvals_path
    legacy = read_json(source_path)
    migrated = build_schema_v2_approval_record(
        legacy,
        manifest=manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
        require_exact_legacy_binding=require_exact_legacy_binding,
    )
    # write deterministic JSON with the standard writer
    source_path.write_text(__json_pretty(migrated), encoding="utf-8")
    return migrated


def __json_pretty(value: object) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def semantic_identity_for_manifest(
    manifest: Mapping[str, Any],
    *,
    root: Path,
    manifest_path: Path,
    asset_path: Path,
) -> dict[str, Any]:
    """Compute the schema-v2 semantic identity components for review tooling."""
    transform, _asset, _sidecar, sidecar_path = _validate_common_contract(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
    )
    _ = transform
    packet = read_json(root / QUALITY_PACKET_PATH)
    audit = read_json(root / AUDIT_REPORT_PATH)
    return _expected_semantic_binding(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
        packet=packet,
        audit=audit,
        sidecar_path=sidecar_path,
    )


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


__all__ = [
    "APPROVALS_PATH",
    "APPROVAL_SCHEMA_ID",
    "APPROVAL_SCHEMA_VERSION",
    "ARTIFACT_BINDING_FIELDS",
    "LEGACY_APPROVAL_SCHEMA_VERSION",
    "SEMANTIC_BINDING_FIELDS",
    "build_schema_v2_approval_record",
    "migrate_approvals_v1_to_v2",
    "require_en_us_gold_expanded_approvals",
    "semantic_identity_for_manifest",
]
