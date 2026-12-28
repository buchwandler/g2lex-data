from __future__ import annotations

import json
from pathlib import Path

import pytest
from lexhint import DictionaryEntry

from generators.kitten2.inventory import compare_inventory, write_inventory


def _entry(word: str) -> DictionaryEntry:
    return DictionaryEntry(word, "noun", (), pronunciations=())


def _entries() -> list[DictionaryEntry]:
    return [_entry(word) for word in ("S", "s", "ss", "ß", "t", "t")]


def test_inventory_is_utf8_sorted_and_accounts_for_duplicates(tmp_path: Path) -> None:
    path = tmp_path / "inventory.jsonl"

    summary = write_inventory(_entries(), path, expected_source_entry_count=6)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    assert [row["normalized_key"] for row in rows] == ["s", "ss", "t", "ß"]
    assert rows[0]["literal_spellings"] == ["S", "s"]
    assert summary["source_entry_count"] == 6
    assert summary["unique_literal_spelling_count"] == 5
    assert summary["duplicate_source_row_count"] == 1
    assert summary["normalized_collision_count"] == 1
    assert summary["ordering"] == "normalized_key_utf8_bytes"


def test_inventory_repeat_is_byte_identical_and_does_not_overwrite(tmp_path: Path) -> None:
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"

    first_summary = write_inventory(_entries(), first, expected_source_entry_count=6)
    second_summary = write_inventory(_entries(), second, expected_source_entry_count=6)

    assert first.read_bytes() == second.read_bytes()
    assert first_summary["logical_key_sha256"] == second_summary["logical_key_sha256"]
    with pytest.raises(FileExistsError, match="already exists"):
        write_inventory(_entries(), first, expected_source_entry_count=6)


def test_inventory_refuses_incomplete_source_accounting(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="entry count mismatch"):
        write_inventory(_entries(), tmp_path / "inventory.jsonl", expected_source_entry_count=7)


def test_inventory_comparison_records_exact_differences(tmp_path: Path) -> None:
    inventory = tmp_path / "inventory.jsonl"
    write_inventory([_entry("Alpha"), _entry("beta")], inventory, expected_source_entry_count=2)
    diff = tmp_path / "diff.jsonl"

    summary = compare_inventory(inventory, ["alpha", "gamma"], diff)
    records = [json.loads(line) for line in diff.read_text(encoding="utf-8").splitlines()]

    assert summary["normalized"]["intersection_count"] == 1
    assert summary["normalized"]["left_only_count"] == 1
    assert summary["normalized"]["right_only_count"] == 1
    assert records == [
        {"comparison": "normalized", "key": "beta", "side": "source_only"},
        {"comparison": "normalized", "key": "gamma", "side": "candidate_only"},
        {"comparison": "literal", "key": "Alpha", "side": "source_only"},
        {"comparison": "literal", "key": "beta", "side": "source_only"},
        {"comparison": "literal", "key": "alpha", "side": "candidate_only"},
        {"comparison": "literal", "key": "gamma", "side": "candidate_only"},
    ]
