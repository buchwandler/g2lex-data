from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

from .common import sha256_file

SIDECAR_SCHEMA_VERSION = 1


def bind_jsonl_gzip_sidecar(
    source: Path,
    destination: Path,
    *,
    header: dict[str, object],
    record_count: int,
) -> dict[str, object]:
    """Add an asset-binding header and deterministically rewrite a gzip JSONL sidecar."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "record_type": "metadata",
        "schema_version": SIDECAR_SCHEMA_VERSION,
        **header,
    }
    count = 0
    with (
        source.open("rb") as compressed_source,
        destination.open("wb") as raw_destination,
        gzip.GzipFile(fileobj=raw_destination, mode="wb", filename="", mtime=0) as output,
        gzip.open(compressed_source, mode="rt", encoding="utf-8") as rows,
    ):
        output.write(_json_line(metadata))
        for line in rows:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise TypeError("provenance sidecar row must be a JSON object")
            if row.get("record_type") not in {"key", "legacy_only"}:
                row["record_type"] = "key"
            output.write(_json_line(row))
            count += 1
    if count != record_count:
        destination.unlink(missing_ok=True)
        raise ValueError(f"provenance sidecar row count mismatch: expected {record_count}, got {count}")
    return {
        "schema_version": SIDECAR_SCHEMA_VERSION,
        "kind": header["kind"],
        "format": "jsonl+gzip",
        "name": destination.name,
        "path": destination.name,
        "sha256": sha256_file(destination),
        "size": destination.stat().st_size,
        "asset_id": header["asset_id"],
        "asset_name": header["asset_name"],
        "asset_sha256": header["asset_sha256"],
        "record_count": count,
        "pronunciation_coverage_count": header.get("pronunciation_coverage_count"),
        "inventory_key_count": header.get("inventory_key_count"),
        "legacy_only_key_count": header.get("legacy_only_key_count"),
        "legacy_only_asset_key_count": header.get("legacy_only_asset_key_count"),
    }


_VERIFIED_SIDECAR_CACHE: dict[tuple[object, ...], dict[str, object]] = {}


def clear_sidecar_verification_cache() -> None:
    _VERIFIED_SIDECAR_CACHE.clear()


def verify_bound_jsonl_gzip_sidecar(
    path: Path,
    descriptor: dict[str, Any],
    *,
    asset_id: str,
    asset_name: str,
    asset_sha256: str,
) -> dict[str, object]:
    """Verify a sidecar's digest, row accounting and exact asset binding."""
    if descriptor.get("name") != path.name or descriptor.get("path") != path.name:
        raise ValueError("provenance sidecar name mismatch")
    if descriptor.get("format") != "jsonl+gzip":
        raise ValueError("unsupported provenance sidecar format")
    if descriptor.get("schema_version") != SIDECAR_SCHEMA_VERSION:
        raise ValueError("unsupported provenance sidecar schema")
    if path.stat().st_size != descriptor.get("size"):
        raise ValueError("provenance sidecar size mismatch")
    actual_sha256 = sha256_file(path)
    if actual_sha256 != descriptor.get("sha256"):
        raise ValueError("provenance sidecar SHA-256 mismatch")
    cache_key = (
        str(path.resolve()),
        actual_sha256,
        descriptor.get("record_count"),
        descriptor.get("pronunciation_coverage_count"),
        asset_id,
        asset_name,
        asset_sha256,
    )
    cached = _VERIFIED_SIDECAR_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)

    records = 0
    coverage = 0
    inventory_key_count = 0
    legacy_only_key_count = 0
    legacy_only_asset_key_count = 0
    normalized_keys: set[str] = set()
    with gzip.open(path, mode="rt", encoding="utf-8") as stream:
        first_line = stream.readline()
        if not first_line:
            raise ValueError("provenance sidecar is empty")
        header = json.loads(first_line)
        if not isinstance(header, dict) or header.get("record_type") != "metadata":
            raise ValueError("provenance sidecar metadata header is missing")
        if (
            header.get("schema_version") != SIDECAR_SCHEMA_VERSION
            or header.get("kind") != descriptor.get("kind")
            or header.get("asset_id") != asset_id
            or header.get("asset_name") != asset_name
            or header.get("asset_sha256") != asset_sha256
            or descriptor.get("asset_id") != asset_id
            or descriptor.get("asset_name") != asset_name
            or descriptor.get("asset_sha256") != asset_sha256
        ):
            raise ValueError("provenance sidecar is not bound to the exact asset")
        for line in stream:
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("record_type") not in {"key", "legacy_only"}:
                raise ValueError("invalid provenance sidecar key row")
            record_type = row["record_type"]
            normalized_key = row.get("normalized_key")
            if not isinstance(normalized_key, str) or normalized_key in normalized_keys:
                raise ValueError("provenance sidecar has missing or duplicate normalized keys")
            normalized_keys.add(normalized_key)
            if record_type == "key":
                if not isinstance(row.get("literal_keys"), list):
                    raise TypeError("LexHint provenance row lacks literal keys")
                inventory_key_count += 1
            else:
                asset_keys = row.get("asset_keys")
                if not isinstance(asset_keys, list) or not all(isinstance(key, str) for key in asset_keys):
                    raise TypeError("legacy-only provenance row lacks asset keys")
                legacy_only_key_count += 1
                legacy_only_asset_key_count += len(asset_keys)
            output_pronunciations = row.get("output_pronunciations", [])
            unknown_outputs = row.get("unknown_outputs", [])
            if not isinstance(output_pronunciations, list) or not isinstance(unknown_outputs, list):
                raise TypeError("provenance sidecar pronunciation collections must be lists")
            for pronunciation in output_pronunciations:
                if (
                    not isinstance(pronunciation, dict)
                    or not isinstance(pronunciation.get("kokoro_v1"), str)
                    or not isinstance(pronunciation.get("asset_variants"), list)
                    or not isinstance(pronunciation.get("source_references"), list)
                ):
                    raise TypeError("invalid pronunciation provenance record")
            for unknown in unknown_outputs:
                if not isinstance(unknown, dict) or not isinstance(unknown.get("reason"), str):
                    raise TypeError("invalid explicit unknown pronunciation record")
            if not isinstance(row.get("initial_disposition"), str) or not isinstance(
                row.get("final_disposition"), str
            ):
                raise TypeError("provenance sidecar row lacks inventory dispositions")
            if not isinstance(row.get("output_has_pronunciation"), bool):
                raise TypeError("provenance sidecar row lacks pronunciation coverage status")
            if row["output_has_pronunciation"] != bool(output_pronunciations):
                raise ValueError("provenance sidecar coverage flag disagrees with output records")
            records += 1
            coverage += int(row.get("output_has_pronunciation") is True)

    expected_count = descriptor.get("record_count")
    if records != expected_count or header.get("record_count") != records:
        raise ValueError("provenance sidecar record count mismatch")
    expected_coverage = descriptor.get("pronunciation_coverage_count")
    if expected_coverage is not None and coverage != expected_coverage:
        raise ValueError("provenance sidecar coverage count mismatch")
    if header.get("pronunciation_coverage_count") != coverage:
        raise ValueError("provenance sidecar header coverage count mismatch")
    for field, actual in (
        ("inventory_key_count", inventory_key_count),
        ("legacy_only_key_count", legacy_only_key_count),
        ("legacy_only_asset_key_count", legacy_only_asset_key_count),
    ):
        if header.get(field) is not None and header[field] != actual:
            raise ValueError(f"provenance sidecar header {field} mismatch")
        if descriptor.get(field) is not None and descriptor[field] != actual:
            raise ValueError(f"provenance sidecar descriptor {field} mismatch")
    result = {
        "record_count": records,
        "pronunciation_coverage_count": coverage,
        "inventory_key_count": inventory_key_count,
        "legacy_only_key_count": legacy_only_key_count,
        "legacy_only_asset_key_count": legacy_only_asset_key_count,
        "asset_sha256": asset_sha256,
    }
    _VERIFIED_SIDECAR_CACHE[cache_key] = dict(result)
    return result


def _json_line(value: dict[str, object]) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
