from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import g2lex
from lexhint import Lexicon

from g2lex_data.common import sha256_file
from g2lex_data.sources import resolve_source

from .source import load_source_inventory, source_record

SCHEMA_VERSION = 1
NORMALIZATION = "g2lex_data.transforms.common.normalize_key:nfc-lower-v1"
CANDIDATE_ASSET = "g2lex-en-us-gold-expanded.g2lex"


def _key(value: str) -> bytes:
    return value.encode("utf-8")


def _digest(values: Iterable[str]) -> str:
    digest = hashlib.sha256()
    for value in sorted(values, key=_key):
        encoded = _key(value)
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    return digest.hexdigest()


def _merge_rows(database: sqlite3.Connection, rows: Iterable[dict[str, object]]) -> int:
    source_entry_count = 0
    for row in rows:
        key = str(row["normalized_key"])
        spellings = {str(value) for value in row["literal_keys"]}
        categories = {str(value) for value in row["source_evidence_categories"]}
        row_count = int(row["source_entry_count"])
        previous = database.execute(
            "SELECT literal_spellings, source_entry_count, evidence_categories "
            "FROM inventory WHERE normalized_key = ?",
            (key,),
        ).fetchone()
        if previous is not None:
            spellings.update(json.loads(previous[0]))
            row_count += int(previous[1])
            categories.update(json.loads(previous[2]))
        database.execute(
            "INSERT OR REPLACE INTO inventory "
            "(normalized_key, literal_spellings, source_entry_count, evidence_categories) "
            "VALUES (?, ?, ?, ?)",
            (
                key,
                json.dumps(sorted(spellings, key=_key), ensure_ascii=False, separators=(",", ":")),
                row_count,
                json.dumps(sorted(categories, key=_key), ensure_ascii=False, separators=(",", ":")),
            ),
        )
        source_entry_count += int(row["source_entry_count"])
    return source_entry_count


def write_inventory(
    entries: Iterable[Any], output_path: Path, expected_source_entry_count: int
) -> dict[str, object]:
    if output_path.exists():
        raise FileExistsError(f"inventory file already exists: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_path.parent) as temp_dir:
        temp_dir_path = Path(temp_dir)
        database_path = temp_dir_path / "inventory.sqlite3"
        temporary_inventory = temp_dir_path / "inventory.jsonl"
        with sqlite3.connect(database_path) as database:
            database.execute(
                "CREATE TABLE inventory ("
                "normalized_key TEXT PRIMARY KEY, literal_spellings TEXT NOT NULL, "
                "source_entry_count INTEGER NOT NULL, evidence_categories TEXT NOT NULL) "
                "WITHOUT ROWID"
            )
            from g2lex_data.lexhint_inventory import iter_inventory_dispositions

            source_entry_count = _merge_rows(
                database,
                iter_inventory_dispositions(entries, existing_keys=set()),
            )
            if source_entry_count != expected_source_entry_count:
                raise ValueError(
                    "LexHint inventory entry count mismatch: "
                    f"expected {expected_source_entry_count}, got {source_entry_count}"
                )
            database.commit()
            logical_digest = hashlib.sha256()
            group_count = 0
            unique_literal_count = 0
            with temporary_inventory.open("xb") as output:
                cursor = database.execute(
                    "SELECT normalized_key, literal_spellings, source_entry_count, "
                    "evidence_categories FROM inventory ORDER BY CAST(normalized_key AS BLOB)"
                )
                for key, spellings_json, row_count, categories_json in cursor:
                    encoded_key = _key(key)
                    logical_digest.update(len(encoded_key).to_bytes(8, "big"))
                    logical_digest.update(encoded_key)
                    spellings = json.loads(spellings_json)
                    record = {
                        "normalized_key": key,
                        "literal_spellings": spellings,
                        "source_entry_count": row_count,
                        "source_evidence_categories": json.loads(categories_json),
                    }
                    output.write(
                        (
                            json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                            + "\n"
                        ).encode("utf-8")
                    )
                    group_count += 1
                    unique_literal_count += len(spellings)
        os.replace(temporary_inventory, output_path)
    return {
        "schema_version": SCHEMA_VERSION,
        "normalization": NORMALIZATION,
        "ordering": "normalized_key_utf8_bytes",
        "source_entry_count": source_entry_count,
        "unique_literal_spelling_count": unique_literal_count,
        "duplicate_source_row_count": source_entry_count - unique_literal_count,
        "normalized_key_count": group_count,
        "normalized_collision_count": unique_literal_count - group_count,
        "logical_key_sha256": logical_digest.hexdigest(),
        "file_sha256": sha256_file(output_path),
        "file_size": output_path.stat().st_size,
    }


def _inventory_keys(path: Path) -> Iterator[tuple[str, list[str]]]:
    previous: bytes | None = None
    with path.open(encoding="utf-8") as source:
        for line in source:
            record = json.loads(line)
            key = str(record["normalized_key"])
            encoded = _key(key)
            if previous is not None and encoded <= previous:
                raise ValueError("inventory keys are not in unique UTF-8 byte order")
            previous = encoded
            yield key, [str(value) for value in record["literal_spellings"]]


def _set_summary(left: set[str], right: set[str]) -> dict[str, object]:
    left_only = left - right
    right_only = right - left
    return {
        "left_count": len(left),
        "right_count": len(right),
        "intersection_count": len(left & right),
        "left_only_count": len(left_only),
        "right_only_count": len(right_only),
        "left_sha256": _digest(left),
        "right_sha256": _digest(right),
        "left_only_sha256": _digest(left_only),
        "right_only_sha256": _digest(right_only),
        "left_only_examples": sorted(left_only, key=_key)[:20],
        "right_only_examples": sorted(right_only, key=_key)[:20],
    }


def compare_inventory(
    inventory_path: Path, candidate_keys: Iterable[str], diff_path: Path
) -> dict[str, object]:
    source_normalized: set[str] = set()
    source_literal: set[str] = set()
    for key, spellings in _inventory_keys(inventory_path):
        source_normalized.add(key)
        source_literal.update(spellings)
    candidate_literal = set(candidate_keys)
    from g2lex_data.transforms.common import normalize_key

    candidate_normalized = {normalize_key(key) for key in candidate_literal}
    comparisons = {
        "normalized": (source_normalized, candidate_normalized),
        "literal": (source_literal, candidate_literal),
    }
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    with diff_path.open("xb") as output:
        for name, (source_values, candidate_values) in comparisons.items():
            for side, values in (
                ("source_only", source_values - candidate_values),
                ("candidate_only", candidate_values - source_values),
            ):
                for value in sorted(values, key=_key):
                    record = {"comparison": name, "side": side, "key": value}
                    output.write(
                        (json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
                    )
    return {
        name: _set_summary(source_values, candidate_values)
        for name, (source_values, candidate_values) in comparisons.items()
    } | {"diff_file_sha256": sha256_file(diff_path), "diff_file_size": diff_path.stat().st_size}


def _candidate_keys(candidate_root: Path) -> set[str]:
    path = candidate_root / "assets" / CANDIDATE_ASSET
    with g2lex.open(path) as lexicon:
        return {str(key) for key in lexicon}


def build_inventory(output_dir: Path, candidate_root: Path, lock_path: Path | None = None) -> dict[str, object]:
    if output_dir.exists():
        raise FileExistsError(f"inventory output directory already exists: {output_dir}")
    source_metadata, _ = load_source_inventory(
        pilot_size=0, lock_path=lock_path, candidate_root=candidate_root
    )
    record, _ = source_record(lock_path)
    resolved_source = resolve_source(record)
    source_entries = int((record.transform_inputs or {})["lexhint_entry_count"])
    output_dir.mkdir(parents=True, exist_ok=False)
    inventory_path = output_dir / "inventory.jsonl"
    lexicon = Lexicon.from_path(resolved_source.path, language="en")
    inventory_summary = write_inventory(
        lexicon.iter_entries(), inventory_path, expected_source_entry_count=source_entries
    )
    comparison = compare_inventory(
        inventory_path,
        _candidate_keys(candidate_root),
        output_dir / "candidate-diff.jsonl",
    )
    source_identity = {
        key: source_metadata.get(key)
        for key in (
            "source_id",
            "source_provider",
            "source_format",
            "source_version",
            "source_sha256",
            "source_size",
            "lexhint_release_asset_sha256",
            "lexhint_release_tag",
            "license_expression",
        )
    }
    report = {
        "schema_version": SCHEMA_VERSION,
        "inventory": inventory_summary,
        "source": source_identity,
        "candidate": {
            "artifact_class": source_metadata.get("artifact_class"),
            "publication_authorized": source_metadata.get("publication_authorized"),
            "asset_sha256": source_metadata.get("candidate_asset_sha256"),
            "logical_sha256": source_metadata.get("candidate_asset_logical_sha256"),
            "entry_count": source_metadata.get("candidate_asset_entry_count"),
        },
        "comparison": comparison,
        "policy_status": "maintainer_approved",
    }
    report_path = output_dir / "inventory-report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract and compare the locked Kitten2 source inventory.")
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--lock", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report = build_inventory(args.output_dir, args.candidate_root, args.lock)
    except (OSError, ValueError, RuntimeError, sqlite3.Error, KeyError) as error:
        print(f"kitten2 inventory: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
