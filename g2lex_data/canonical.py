from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

CANONICAL_IDENTITY_SCHEMA_VERSION = 1

# Metadata that describes where a build happened rather than what was built.
# It is intentionally removed from canonical identity documents and hashes.
VOLATILE_PATH_KEYS = frozenset(
    {
        "library_path",
        "data_path",
        "execution_diagnostics",
        "source_paths",
        "primary_source_path",
        "secondary_source_path",
    }
)
VOLATILE_TIMESTAMP_KEYS = frozenset(
    {
        "release_published_at",
        "published_at",
        "created_at",
        "updated_at",
        "generated_at",
        "built_at",
        "timestamp",
        "mtime",
        "elapsed_seconds",
    }
)
_HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")
_ABSOLUTE_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._-])(?:/(?:home|Users|tmp|var|opt|usr|private|runner|workspace)/[^\s\"'`,;)]*)"
)


def canonical_json(value: Any) -> str:
    """Serialize a value deterministically across platforms and Python runs."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def canonical_json_bytes(value: Any) -> bytes:
    return (canonical_json(value) + "\n").encode("utf-8")


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def normalize_text_identity(text: str, *, data_version: str | None = None) -> str:
    """Remove exact packaging hashes and version labels from human review text.

    Human review prose often documents exact hashes and data versions. Those
    bindings are release packaging details; semantic review evidence is the
    reviewed decision and its subject matter. Whitespace and line endings are
    normalized so cross-platform checkouts produce the same identity.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    normalized = _HEX64_RE.sub("<sha256>", normalized)
    normalized = re.sub(
        r"(Data version:\s*`?)[^`\s]+(`?)",
        r"\1<data_version>\2",
        normalized,
        flags=re.IGNORECASE,
    )
    if data_version:
        normalized = normalized.replace(data_version, "<data_version>")
    normalized = _ABSOLUTE_PATH_RE.sub("<path>", normalized)
    return normalized


def strip_volatile_metadata(value: Any) -> Any:
    """Recursively remove build-host paths and wall-clock metadata.

    This is used for diagnostic serialization and for canonical identities of
    generated metadata. It does not rewrite generated review/approval records
    that must remain human-auditable.
    """
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if key_text in VOLATILE_PATH_KEYS or key_text in VOLATILE_TIMESTAMP_KEYS:
                continue
            if key_text == "path" and isinstance(item, str):
                # Keep basenames of artifact references, discard directories.
                cleaned[key_text] = Path(item.replace("\\", "/")).name
                continue
            cleaned[key_text] = strip_volatile_metadata(item)
        return cleaned
    if isinstance(value, list):
        return [strip_volatile_metadata(item) for item in value]
    if isinstance(value, tuple):
        return [strip_volatile_metadata(item) for item in value]
    if isinstance(value, str):
        return _ABSOLUTE_PATH_RE.sub("<path>", value)
    return value


def canonical_source_metadata(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """Return source metadata safe for canonical manifests and reports."""
    cleaned = strip_volatile_metadata(dict(metadata))
    if "path" in cleaned:
        cleaned["path"] = Path(str(cleaned["path"])).name
    source_paths = cleaned.get("source_paths")
    if isinstance(source_paths, Mapping):
        cleaned["source_paths"] = {
            str(key): Path(str(value)).name for key, value in sorted(source_paths.items())
        }
    return cleaned


def canonical_generator_metadata(generator: Mapping[str, Any]) -> dict[str, Any]:
    """Return generator identity without host-specific absolute paths."""
    return strip_volatile_metadata(dict(generator))


def _canonical_sidecar_row(index: int, record: Any) -> Any:
    if isinstance(record, dict):
        item = dict(record)
        if index == 0 and item.get("record_type") == "metadata":
            for key in (
                "asset_sha256",
                "asset_id",
                "asset_name",
                "data_version",
                "quality_status",
                "license_status",
            ):
                item.pop(key, None)
        return strip_volatile_metadata(item)
    return record


def canonical_sidecar_records(path: Path) -> list[Any]:
    """Read a provenance sidecar into canonical semantic records.

    This helper materializes all rows and is intended for tests/diagnostics on
    small sidecars. Use canonical_sidecar_sha256 for production sidecars.
    """
    try:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return [
                _canonical_sidecar_row(index, json.loads(line))
                for index, line in enumerate(stream)
                if line.strip()
            ]
    except (OSError, EOFError, UnicodeDecodeError, json.JSONDecodeError):
        return [
            {
                "record_type": "opaque-bytes",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        ]


def canonical_sidecar_sha256(path: Path) -> str:
    """Stream a sidecar into a deterministic semantic SHA-256.

    For gzip JSONL sidecars, packaging-only header bindings (`asset_sha256`,
    data version and mutable review statuses) are removed. Every row remains
    part of the identity, so changed provenance, pronunciations or source
    references are detected. Non-gzip fixtures fall back to a deterministic
    byte identity so unit-scale fixture tests remain usable.
    """
    digest = hashlib.sha256()
    try:
        with gzip.open(path, "rb") as stream:
            first = stream.readline()
            if not first:
                return hashlib.sha256(canonical_json_bytes([])).hexdigest()
            header = _canonical_sidecar_row(0, json.loads(first.decode("utf-8")))
            digest.update(canonical_json(header).encode("utf-8"))
            digest.update(b"\n")
            while True:
                block = stream.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
    except (OSError, EOFError, UnicodeDecodeError, json.JSONDecodeError):
        return hashlib.sha256(
            canonical_json_bytes(
                {
                    "record_type": "opaque-bytes",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
        ).hexdigest()
    return digest.hexdigest()


def canonical_manifest_document(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Return the release-version-independent canonical identity document.

    It retains pronunciation content identity, transformation configuration,
    provenance identities, source/licensing pins and generator pins while
    excluding packaging-only physical hashes, data version labels, report
    checksums and host paths.
    """
    document = json.loads(json.dumps(dict(manifest), ensure_ascii=False))
    document.pop("data_version", None)
    asset = document.get("asset")
    if isinstance(asset, dict):
        for key in ("sha256", "size"):
            asset.pop(key, None)
    source = document.get("source")
    if isinstance(source, dict):
        resolved = source.get("resolved")
        if isinstance(resolved, dict):
            source["resolved"] = canonical_source_metadata(resolved)
            # Keep source pins but not publication timestamp.
            source["resolved"].pop("release_published_at", None)
    transform = document.get("transform")
    if isinstance(transform, dict):
        transform.pop("report_sha256", None)
        inputs = transform.get("inputs")
        if isinstance(inputs, dict):
            generator = inputs.get("generator")
            if isinstance(generator, dict):
                inputs["generator"] = canonical_generator_metadata(generator)
                # Generator revision is not a pronunciation input when the
                # library and data hashes are pinned; an explicitly pinned
                # revision remains part of the configuration.
                if not inputs.get("espeak_git_revision"):
                    inputs["generator"].pop("git_revision", None)
        layer = transform.get("layer_contract")
        if isinstance(layer, dict):
            layer = json.loads(json.dumps(layer, ensure_ascii=False))
            transform["layer_contract"] = strip_volatile_metadata(layer)
    sidecars = document.get("sidecars")
    if isinstance(sidecars, dict):
        for descriptor in sidecars.values():
            if isinstance(descriptor, dict):
                # Exact asset binding is packaging; semantic identity is the
                # sidecar row identity computed separately.
                for key in ("sha256", "size", "asset_sha256"):
                    descriptor.pop(key, None)
    return {k: v for k, v in document.items() if k not in VOLATILE_TIMESTAMP_KEYS}


def canonical_manifest_sha256(manifest: Mapping[str, Any]) -> str:
    return canonical_sha256(canonical_manifest_document(manifest))


def canonical_audit_document(audit: Mapping[str, Any]) -> dict[str, Any]:
    """Return the semantic identity document of a dataset audit report."""
    document = json.loads(json.dumps(dict(audit), ensure_ascii=False))
    for label in ("candidate", "baseline", "previous"):
        section = document.get(label)
        if isinstance(section, dict):
            for key in ("asset_sha256", "path"):
                section.pop(key, None)
    document.pop("manifest", None)
    sidecar = document.get("sidecar")
    if isinstance(sidecar, dict):
        for key in ("asset_sha256", "sha256", "path"):
            sidecar.pop(key, None)
    review_packet = document.get("review_packet")
    if isinstance(review_packet, dict):
        sampling = review_packet.get("sampling")
        if isinstance(sampling, dict):
            sampling.pop("seed", None)
    morph = document.get("morphology_reachability")
    if isinstance(morph, dict):
        baseline_asset = morph.get("baseline_asset")
        if isinstance(baseline_asset, dict):
            baseline_asset.pop("data_version", None)
    return strip_volatile_metadata(document)


def canonical_audit_sha256(audit: Mapping[str, Any]) -> str:
    return canonical_sha256(canonical_audit_document(audit))


def canonical_transform_report_document(report: Mapping[str, Any]) -> dict[str, Any]:
    document = json.loads(json.dumps(dict(report), ensure_ascii=False))
    # A report's inventory hash binds a pre-binding sidecar stream; the bound
    # sidecar is verified separately. Keep semantic summary fields.
    document.pop("runtime_policy", None)
    generator_runtime = document.get("generator_runtime")
    if isinstance(generator_runtime, dict):
        for key in ("source_revision",):
            generator_runtime.pop(key, None)
    return strip_volatile_metadata(document)


def canonical_review_packet_document(packet: Mapping[str, Any]) -> dict[str, Any]:
    """Return review evidence identity independent of packaging bindings."""
    document = json.loads(json.dumps(dict(packet), ensure_ascii=False))
    for key in ("asset", "manifest", "sidecar"):
        document.pop(key, None)
    sampling = document.get("sampling")
    if isinstance(sampling, dict):
        sampling.pop("seed", None)
    return strip_volatile_metadata(document)


def canonical_review_packet_sha256(packet: Mapping[str, Any]) -> str:
    return canonical_sha256(canonical_review_packet_document(packet))


def canonical_pronunciation_review_sha256(packet: Mapping[str, Any]) -> str:
    """Hash the pronunciation-review decisions and expected outputs."""
    document = json.loads(json.dumps(dict(packet), ensure_ascii=False))
    for key in ("asset", "manifest", "sidecar", "sampling", "morphology_reachability"):
        document.pop(key, None)
    for collection in (
        "generated_words",
        "sentence_contexts",
        "regression_sentence_contexts",
        "required_regression_cases",
        "known_exclusions",
    ):
        rows = document.get(collection)
        if isinstance(rows, list):
            cleaned = []
            for row in rows:
                if isinstance(row, dict):
                    item = {
                        key: value
                        for key, value in row.items()
                        if key
                        not in {
                            "audio_status",
                            "audio_path",
                            "audio_sha256",
                        }
                    }
                    cleaned.append(strip_volatile_metadata(item))
                else:
                    cleaned.append(row)
            document[collection] = cleaned
    return canonical_sha256(document)


def canonical_listening_review_sha256(packet: Mapping[str, Any]) -> str:
    """Hash reviewed listening/audio evidence and dispositions."""
    rows: dict[str, Any] = {}
    for collection in (
        "generated_words",
        "sentence_contexts",
        "regression_sentence_contexts",
        "required_regression_cases",
    ):
        source_rows = packet.get(collection)
        if not isinstance(source_rows, list):
            continue
        selected = []
        for row in source_rows:
            if not isinstance(row, dict):
                selected.append(row)
                continue
            selected.append(
                {
                    key: row.get(key)
                    for key in (
                        "normalized_key",
                        "word",
                        "context_id",
                        "text",
                        "audio_status",
                        "audio_path",
                        "audio_sha256",
                        "review_status",
                        "reviewer",
                        "disposition",
                        "evidence",
                    )
                    if key in row
                }
            )
        rows[collection] = selected
    rows["voice_profile"] = packet.get("voice_profile")
    rows["review_status"] = packet.get("review_status")
    return canonical_sha256(strip_volatile_metadata(rows))


def canonical_licensing_document(
    manifest: Mapping[str, Any], *, notice_text: str, licensing_review_text: str
) -> dict[str, Any]:
    source = manifest.get("source")
    source_value: dict[str, Any] = {}
    if isinstance(source, Mapping):
        for key in (
            "id",
            "provider",
            "provider_type",
            "revision",
            "sha256",
            "size",
            "license_expression",
            "license_url",
            "attribution",
            "url",
            "selector",
        ):
            if key in source:
                source_value[key] = source[key]
        resolved = source.get("resolved")
        if isinstance(resolved, Mapping):
            # Keep exact source/license/provenance pins. Host paths, publication
            # timestamps and other build-location metadata never identify
            # licensing semantics and may legitimately differ between builds.
            stable_resolved_fields = (
                "provider",
                "language",
                "source_variant",
                "variant",
                "dataset_version",
                "schema_version",
                "release_tag",
                "release_asset_sha256",
                "asset",
                "wiktionary_edition",
                "metadata_language",
                "sqlite_sha256",
                "sqlite_size",
                "sha256",
                "size",
                "lexhint_version",
                "artifact_builder_version",
                "include_neutral",
                "locale",
            )
            source_value["resolved"] = {
                key: resolved[key]
                for key in stable_resolved_fields
                if key in resolved
            }
    transform = manifest.get("transform")
    licensing_transform: dict[str, Any] = {}
    if isinstance(transform, Mapping):
        inputs = transform.get("inputs")
        if isinstance(inputs, Mapping):
            for key in (
                "espeak_expected_version",
                "espeak_voice",
                "kokorog2p_version",
                "kokorog2p_wheel_sha256",
                "kororog2p_frontend_profile",
                "kokorog2p_frontend_profile",
                "lexhint_version",
                "lexhint_dataset_version",
                "lexhint_artifact_sha256",
                "lexhint_release_asset_sha256",
                "license_review_status",
                "minimum_consumer_version",
            ):
                if key in inputs:
                    licensing_transform[key] = inputs[key]
        layer = transform.get("layer_contract")
        if isinstance(layer, Mapping):
            provenance = layer.get("provenance")
            if isinstance(provenance, Mapping):
                licensing_transform["provenance"] = strip_volatile_metadata(provenance)
    data_version = manifest.get("data_version")
    return {
        "source": strip_volatile_metadata(source_value),
        "transform": licensing_transform,
        "notice": normalize_text_identity(
            notice_text, data_version=str(data_version) if isinstance(data_version, str) else None
        ),
        "licensing_review": normalize_text_identity(
            licensing_review_text,
            data_version=str(data_version) if isinstance(data_version, str) else None,
        ),
    }


def detect_volatile_metadata(value: Any, *, path: str = "$") -> list[str]:
    """Return diagnostic paths for volatile fields in a generated JSON object."""
    findings: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            key_text = str(key)
            child = f"{path}.{key_text}"
            if key_text in VOLATILE_PATH_KEYS or key_text in VOLATILE_TIMESTAMP_KEYS:
                findings.append(child)
            if key_text == "path" and isinstance(item, str):
                normalized = item.replace("\\", "/")
                if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
                    findings.append(child)
            findings.extend(detect_volatile_metadata(item, path=child))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            findings.extend(detect_volatile_metadata(item, path=f"{path}[{index}]"))
    elif isinstance(value, str) and _ABSOLUTE_PATH_RE.search(value):
        findings.append(path)
    return findings


__all__ = [
    "CANONICAL_IDENTITY_SCHEMA_VERSION",
    "VOLATILE_PATH_KEYS",
    "VOLATILE_TIMESTAMP_KEYS",
    "canonical_audit_document",
    "canonical_audit_sha256",
    "canonical_generator_metadata",
    "canonical_json",
    "canonical_json_bytes",
    "canonical_licensing_document",
    "canonical_listening_review_sha256",
    "canonical_manifest_document",
    "canonical_manifest_sha256",
    "canonical_pronunciation_review_sha256",
    "canonical_review_packet_document",
    "canonical_review_packet_sha256",
    "canonical_sha256",
    "canonical_sidecar_records",
    "canonical_sidecar_sha256",
    "canonical_source_metadata",
    "canonical_transform_report_document",
    "detect_volatile_metadata",
    "normalize_text_identity",
    "strip_volatile_metadata",
]
