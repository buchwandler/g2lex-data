from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .canonical import canonical_json_bytes, canonical_sha256, detect_volatile_metadata
from .common import read_json, sha256_file
from .config import ROOT

CANDIDATE_INVENTORY_SCHEMA_VERSION = 1
CANDIDATE_INVENTORY_KIND = "g2lex-data.candidate-inventory"
CANDIDATE_RETENTION_DAYS = 30
DEFAULT_INVENTORY_FILENAME = "candidate-inventory.json"
DEFAULT_MANAGED_ROOTS = ("build", "docs/en-us-gold-expansion", "LICENSE")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class CandidateInventoryError(ValueError):
    """Raised when a candidate artifact inventory is missing, stale or tampered."""


def _safe_relative(path: Path, root: Path) -> str:
    relative = path.relative_to(root).as_posix()
    if relative.startswith("/") or ".." in Path(relative).parts:
        raise CandidateInventoryError(f"unsafe candidate inventory path: {relative}")
    return relative


def _iter_inventory_files(
    root: Path,
    *,
    managed_roots: Iterable[str] = DEFAULT_MANAGED_ROOTS,
    inventory_path: Path | None = None,
) -> list[Path]:
    files: list[Path] = []
    excluded = inventory_path.resolve() if inventory_path is not None else None
    for entry in managed_roots:
        target = root / entry
        if not target.exists():
            continue
        if target.is_file():
            candidates = [target]
        else:
            candidates = [item for item in target.rglob("*") if item.is_file()]
        for item in candidates:
            if excluded is not None and item.resolve() == excluded:
                continue
            if any(part in {"__pycache__", ".pytest_cache"} for part in item.parts):
                continue
            files.append(item)
    files.sort(key=lambda item: item.relative_to(root).as_posix())
    return files


def build_candidate_inventory(
    *,
    data_version: str,
    source_commit: str,
    consumer_commit: str,
    workflow_run_id: str,
    artifact_name: str | None = None,
    root: Path | None = None,
    managed_roots: Iterable[str] = DEFAULT_MANAGED_ROOTS,
    inventory_path: Path | None = None,
) -> dict[str, Any]:
    if not data_version or not data_version.strip() or "/" in data_version:
        raise CandidateInventoryError("candidate inventory requires a valid data version")
    for label, value in (
        ("source_commit", source_commit),
        ("consumer_commit", consumer_commit),
    ):
        if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{40}", value) is None:
            raise CandidateInventoryError(
                f"candidate inventory requires a pinned 40-character {label}: {value!r}"
            )
    if not isinstance(workflow_run_id, str) or not workflow_run_id.strip():
        raise CandidateInventoryError("candidate inventory requires workflow_run_id")

    base = (ROOT if root is None else root).resolve()
    resolved_inventory = (
        (inventory_path if inventory_path is not None else base / DEFAULT_INVENTORY_FILENAME).resolve()
    )
    files = _iter_inventory_files(
        base,
        managed_roots=managed_roots,
        inventory_path=resolved_inventory,
    )
    if not files:
        raise CandidateInventoryError("candidate inventory found no files to inventory")
    entries = [
        {
            "path": _safe_relative(path, base),
            "sha256": sha256_file(path),
            "size": path.stat().st_size,
        }
        for path in files
    ]
    content_sha256 = canonical_sha256(entries)
    document: dict[str, Any] = {
        "schema_version": CANDIDATE_INVENTORY_SCHEMA_VERSION,
        "kind": CANDIDATE_INVENTORY_KIND,
        "data_version": data_version,
        "source_commit": source_commit.lower(),
        "consumer_commit": consumer_commit.lower(),
        "workflow_run_id": str(workflow_run_id),
        "artifact_name": artifact_name or f"candidate-{data_version}",
        "retention_days": CANDIDATE_RETENTION_DAYS,
        "content_sha256": content_sha256,
        "file_count": len(entries),
        "files": entries,
    }
    return document


def write_candidate_inventory(
    output: Path,
    *,
    data_version: str,
    source_commit: str,
    consumer_commit: str,
    workflow_run_id: str,
    artifact_name: str | None = None,
    root: Path | None = None,
    managed_roots: Iterable[str] = DEFAULT_MANAGED_ROOTS,
) -> dict[str, Any]:
    document = build_candidate_inventory(
        data_version=data_version,
        source_commit=source_commit,
        consumer_commit=consumer_commit,
        workflow_run_id=workflow_run_id,
        artifact_name=artifact_name,
        root=root,
        managed_roots=managed_roots,
        inventory_path=output,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(canonical_json_bytes(document))
    return document


def load_candidate_inventory(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"candidate inventory is missing: {path}")
    try:
        document = read_json(path)
    except (ValueError, TypeError, json.JSONDecodeError) as error:
        raise CandidateInventoryError(f"candidate inventory is not valid JSON: {path}: {error}") from error
    if (
        document.get("schema_version") != CANDIDATE_INVENTORY_SCHEMA_VERSION
        or document.get("kind") != CANDIDATE_INVENTORY_KIND
    ):
        raise CandidateInventoryError(f"unsupported candidate inventory schema: {path}")
    return document


def verify_candidate_inventory(
    inventory_path: Path,
    *,
    root: Path | None = None,
    data_version: str | None = None,
    workflow_run_id: str | None = None,
    source_commit: str | None = None,
    consumer_commit: str | None = None,
    artifact_name: str | None = None,
    managed_roots: Iterable[str] = DEFAULT_MANAGED_ROOTS,
) -> dict[str, Any]:
    document = load_candidate_inventory(inventory_path)
    base = (ROOT if root is None else root).resolve()
    expected = {
        "data_version": data_version,
        "workflow_run_id": workflow_run_id,
        "source_commit": source_commit.lower() if isinstance(source_commit, str) else source_commit,
        "consumer_commit": consumer_commit.lower() if isinstance(consumer_commit, str) else consumer_commit,
        "artifact_name": artifact_name,
    }
    mismatches: list[str] = []
    for field, value in expected.items():
        if value is not None and document.get(field) != value:
            mismatches.append(
                f"{field}: inventory={document.get(field)!r} expected={value!r}"
            )
    if mismatches:
        raise CandidateInventoryError(
            "candidate inventory binding mismatch:\n" + "\n".join(mismatches)
        )
    entries = document.get("files")
    if not isinstance(entries, list) or not entries:
        raise CandidateInventoryError("candidate inventory has no file entries")
    recorded: dict[str, Mapping[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise CandidateInventoryError("candidate inventory entry is not an object")
        relative = entry.get("path")
        digest = entry.get("sha256")
        size = entry.get("size")
        if (
            not isinstance(relative, str)
            or not relative
            or relative.startswith("/")
            or ".." in Path(relative).parts
            or not isinstance(digest, str)
            or _SHA256_RE.fullmatch(digest) is None
            or not isinstance(size, int)
            or isinstance(size, bool)
            or size < 0
        ):
            raise CandidateInventoryError(f"invalid candidate inventory entry: {entry!r}")
        if relative in recorded:
            raise CandidateInventoryError(f"duplicate candidate inventory path: {relative}")
        recorded[relative] = entry
    if canonical_sha256(entries) != document.get("content_sha256"):
        raise CandidateInventoryError("candidate inventory content hash mismatch")
    if document.get("file_count") != len(entries):
        raise CandidateInventoryError("candidate inventory file count mismatch")

    actual_paths = {
        _safe_relative(path, base): path
        for path in _iter_inventory_files(
            base,
            managed_roots=managed_roots,
            inventory_path=inventory_path.resolve(),
        )
    }
    missing = sorted(set(recorded) - set(actual_paths))
    unexpected = sorted(set(actual_paths) - set(recorded))
    if missing:
        raise CandidateInventoryError(
            "candidate artifact is missing inventory files: " + ", ".join(missing)
        )
    if unexpected:
        raise CandidateInventoryError(
            "candidate artifact contains unexpected files: " + ", ".join(unexpected)
        )
    changed: list[str] = []
    for relative, entry in sorted(recorded.items()):
        path = actual_paths[relative]
        if path.stat().st_size != entry["size"] or sha256_file(path) != entry["sha256"]:
            changed.append(relative)
    if changed:
        raise CandidateInventoryError(
            "candidate artifact files failed integrity verification: "
            + ", ".join(changed)
        )
    return document


def validate_candidate_approval_bindings(
    *,
    manifest: Mapping[str, Any],
    root: Path,
    manifest_path: Path,
    asset_path: Path,
    approvals: Mapping[str, Any] | None = None,
) -> None:
    """Compatibility wrapper used by publication preflight tests."""
    from .release_gates import require_en_us_gold_expanded_approvals

    require_en_us_gold_expanded_approvals(
        manifest,
        root=root,
        manifest_path=manifest_path,
        asset_path=asset_path,
        approvals=approvals,
    )


def candidate_diagnostic_summary(
    *,
    inventory: Mapping[str, Any],
    optional_documents: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return volatile-metadata diagnostics without altering canonical files."""
    findings: dict[str, list[str]] = {}
    for name, document in sorted((optional_documents or {}).items()):
        volatile = detect_volatile_metadata(document)
        if volatile:
            findings[name] = volatile
    return {
        "schema_version": 1,
        "data_version": inventory.get("data_version"),
        "workflow_run_id": inventory.get("workflow_run_id"),
        "source_commit": inventory.get("source_commit"),
        "consumer_commit": inventory.get("consumer_commit"),
        "volatile_metadata_findings": findings,
    }


__all__ = [
    "CANDIDATE_INVENTORY_KIND",
    "CANDIDATE_INVENTORY_SCHEMA_VERSION",
    "CANDIDATE_RETENTION_DAYS",
    "DEFAULT_INVENTORY_FILENAME",
    "DEFAULT_MANAGED_ROOTS",
    "CandidateInventoryError",
    "build_candidate_inventory",
    "candidate_diagnostic_summary",
    "load_candidate_inventory",
    "validate_candidate_approval_bindings",
    "verify_candidate_inventory",
    "write_candidate_inventory",
]
