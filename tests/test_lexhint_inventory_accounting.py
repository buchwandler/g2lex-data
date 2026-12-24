from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from lexhint import DictionaryEntry, Pronunciation

from g2lex_data.lexhint_inventory import (
    iter_inventory_dispositions,
    write_inventory_dispositions,
)


def entry(
    word: str,
    pos: str = "noun",
    *pronunciations: Pronunciation,
) -> DictionaryEntry:
    return DictionaryEntry(word, pos, (), pronunciations=tuple(pronunciations))


def test_inventory_groups_literal_forms_and_applies_locale_precedence() -> None:
    rows = list(
        iter_inventory_dispositions(
            [
                entry("Live", "verb", Pronunciation("[ˈlɪv]", ("US",))),
                entry("LIVE", "noun", Pronunciation("[laɪv]")),
                entry("read", "verb", Pronunciation("[ɹiːd]", ("UK",))),
                entry("unlived", "adjective"),
            ],
            existing_keys=set(),
        )
    )

    assert [row["normalized_key"] for row in rows] == ["live", "read", "unlived"]
    assert rows[0]["literal_keys"] == ["LIVE", "Live"]
    assert rows[0]["source_entry_count"] == 2
    assert rows[0]["source_evidence_categories"] == ["us_tagged_ipa", "neutral_ipa"]
    assert rows[0]["initial_disposition"] == "eligible_us_tagged_ipa"
    assert rows[1]["source_evidence_categories"] == ["other_region_only_ipa"]
    assert rows[1]["initial_disposition"] == "other_region_only_ipa"
    assert rows[2]["source_evidence_categories"] == ["no_pronunciation"]
    assert rows[2]["initial_disposition"] == "no_pronunciation"


def test_existing_key_precedes_pronunciation_evidence() -> None:
    rows = list(
        iter_inventory_dispositions(
            [entry("Live", "verb", Pronunciation("[ˈlɪv]", ("US",)))],
            existing_keys={"live"},
        )
    )

    assert rows[0]["initial_disposition"] == "existing"
    assert rows[0]["source_evidence_categories"] == ["us_tagged_ipa"]


def test_empty_ipa_is_reported_without_counting_as_usable_evidence() -> None:
    row = next(
        iter_inventory_dispositions(
            [entry("word", "noun", Pronunciation("  ", ("US",)))],
            existing_keys=set(),
        )
    )

    assert row["initial_disposition"] == "no_pronunciation"
    assert row["empty_ipa_count"] == 1
    assert row["pronunciations"][0]["evidence_category"] == "empty_ipa"
    assert row["pronunciations"][0]["original_ipa"] == "  "


def test_inventory_report_is_complete_and_deterministic(tmp_path: Path) -> None:
    rows = list(
        iter_inventory_dispositions(
            [
                entry("Live", "verb", Pronunciation("[ˈlɪv]", ("US",))),
                entry("LIVE", "noun"),
            ],
            existing_keys=set(),
        )
    )
    first = tmp_path / "first.jsonl.gz"
    second = tmp_path / "second.jsonl.gz"

    summary = write_inventory_dispositions(rows, first, expected_source_entry_count=2)
    write_inventory_dispositions(rows, second, expected_source_entry_count=2)

    assert first.read_bytes() == second.read_bytes()
    assert summary["accounting_complete"] is True
    assert summary["normalized_key_count"] == 1
    assert summary["literal_key_count"] == 2
    assert summary["source_entry_count"] == 2
    assert summary["source_evidence_key_counts"] == {"us_tagged_ipa": 1}
    assert gzip.decompress(first.read_bytes()).decode().count("\n") == 1


def test_inventory_report_refuses_an_incomplete_source_stream(tmp_path: Path) -> None:
    rows = list(iter_inventory_dispositions([entry("word")], existing_keys=set()))

    with pytest.raises(ValueError, match="entry count mismatch"):
        write_inventory_dispositions(
            rows,
            tmp_path / "incomplete.jsonl.gz",
            expected_source_entry_count=2,
        )



def test_inventory_writer_counts_legacy_only_asset_keys_separately(tmp_path: Path) -> None:
    inventory_row = next(
        iter_inventory_dispositions(
            [entry("Word")],
            existing_keys={"word"},
        )
    )
    inventory_row.update(
        {
            "final_disposition": "existing",
            "output_has_pronunciation": True,
            "conversion_failure": {"reason": "source codec failure"},
            "conversion_failures": [{"reason": "unsupported length mark", "source_reference": {}}],
            "generation_trigger": "conversion_failure",
            "output_pronunciations": [
                {"kokoro_v1": "wɜɹd", "asset_variants": [], "source_references": []}
            ],
        }
    )
    legacy_only_row = {
        "record_type": "legacy_only",
        "normalized_key": "legacy",
        "literal_keys": [],
        "asset_keys": ["Legacy", "legacy"],
        "source_entry_count": 0,
        "source_pronunciation_count": 0,
        "empty_ipa_count": 0,
        "source_evidence_categories": [],
        "initial_disposition": "legacy_only",
        "final_disposition": "existing",
        "output_has_pronunciation": True,
        "output_pronunciations": [
            {"kokoro_v1": "lɛɡəsi", "asset_variants": [], "source_references": []}
        ],
    }
    report_path = tmp_path / "sidecar.jsonl.gz"

    summary = write_inventory_dispositions(
        [inventory_row, legacy_only_row],
        report_path,
        expected_source_entry_count=1,
    )
    rows = [json.loads(line) for line in gzip.decompress(report_path.read_bytes()).splitlines()]

    assert summary["normalized_key_count"] == 1
    assert summary["literal_key_count"] == 1
    assert summary["legacy_only_key_count"] == 1
    assert summary["legacy_only_asset_key_count"] == 2
    assert summary["sidecar_record_count"] == 2
    assert summary["pronunciation_coverage_count"] == 2
    assert summary["generation_trigger_counts"] == {"conversion_failure": 1}
    assert summary["conversion_failure_key_count"] == 1
    assert summary["conversion_failure_reason_counts"] == {"source codec failure": 1}
    assert summary["source_variant_conversion_failure_count"] == 1
    assert summary["source_variant_conversion_failure_reason_counts"] == {"unsupported length mark": 1}
    assert [row["record_type"] for row in rows] == ["key", "legacy_only"]
