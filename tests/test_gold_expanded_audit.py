from __future__ import annotations

import gzip
import json
import sqlite3
from pathlib import Path

import g2lex

from g2lex_data.gold_expanded_audit import (
    _audit_sidecar,
    _compare_datasets,
    _required_cases,
    _value_json,
    deterministic_sample,
)


def _sample_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index in range(60):
        suffix = chr(97 + index // 26) + chr(97 + index % 26)
        words = (
            f"a{suffix}b",
            f"a{suffix}bbbb",
            f"a{suffix}bbbbbbbb",
            f"a-{suffix}",
        )
        for word in words:
            rows.append(
                {
                    "normalized_key": word,
                    "input_spelling": word,
                    "final_disposition": "added_generated",
                    "generation": {
                        "original_ipa": "ˈeɪ",
                        "converted_value": "ˈA",
                        "model_facing_value": "ˈA",
                    },
                }
            )
    return rows


def test_deterministic_sample_is_reproducible_and_stratified() -> None:
    first, first_metadata = deterministic_sample(_sample_rows(), "a" * 64)
    second, second_metadata = deterministic_sample(_sample_rows(), "a" * 64)

    assert first == second
    assert first_metadata == second_metadata
    assert len(first) == 200
    assert len({item["normalized_key"] for item in first}) == 200
    assert first_metadata["selected_counts_by_stratum"] == {
        "long_9_plus": 50,
        "medium_5_to_8": 50,
        "orthographic_or_phonetic_risk": 50,
        "short_1_to_4": 50,
    }
    assert all(item["review_status"] == "not_reviewed" for item in first)




def test_required_cases_use_reviewed_exception_unless_baseline_is_exact() -> None:
    exception_payload = {
        "records": [{"spelling": "unlived", "kokoro_v1": "ʌnlˈɪvd"}]
    }
    morphology = {
        "selected_word_resolutions": {
            "unlived": {
                "default_phonemes": "ʌnlˈIvd",
                "default_source": "baseline_default_morphology",
                "context_hits": [],
            }
        }
    }
    cases = _required_cases({}, morphology, {}, exception_payload)
    unlived = next(row for row in cases if row["word"] == "unlived")
    assert unlived["expected_output"] == "ʌnlˈɪvd"

    morphology["selected_word_resolutions"]["unlived"]["default_source"] = "baseline_exact"
    cases = _required_cases({}, morphology, {}, exception_payload)
    unlived = next(row for row in cases if row["word"] == "unlived")
    assert unlived["expected_output"] == "ʌnlˈIvd"


    runtime_outputs = {"unlived": {"phonemes": "finalized-runtime-output"}}
    cases = _required_cases({}, morphology, {}, exception_payload, runtime_outputs)
    unlived = next(row for row in cases if row["word"] == "unlived")
    assert unlived["expected_output"] == "finalized-runtime-output"

def test_typed_value_encoding_does_not_collapse_types() -> None:
    assert _value_json(None) != _value_json("")
    assert _value_json(["a"]) != _value_json("a")
    assert _value_json(g2lex.TaggedValue.from_mapping({"DEFAULT": "a"})) != _value_json(
        {"DEFAULT": "a"}
    )


def test_full_key_comparison_reports_added_removed_changed_and_selectors() -> None:
    database = sqlite3.connect(":memory:")
    database.execute(
        "CREATE TABLE records(dataset TEXT, normalized TEXT, key TEXT, value TEXT, covered INTEGER)"
    )
    old = [
        ("previous", "alpha", "alpha", _value_json("old"), 1),
        (
            "previous",
            "read",
            "read",
            _value_json(g2lex.TaggedValue.from_mapping({"DEFAULT": "ɹˈid", "VBD": "ɹˈɛd"})),
            1,
        ),
        ("previous", "gone", "gone", _value_json("gˈɔn"), 1),
    ]
    new = [
        ("effective", "alpha", "alpha", _value_json("new"), 1),
        (
            "effective",
            "read",
            "read",
            _value_json(g2lex.TaggedValue.from_mapping({"DEFAULT": "ɹˈid", "VBD": "ɹˈɛd", "VBN": "ɹˈɛd"})),
            1,
        ),
        ("effective", "added", "added", _value_json("ˈeɪ"), 1),
    ]
    database.executemany("INSERT INTO records VALUES (?, ?, ?, ?, ?)", [*old, *new])

    comparison = _compare_datasets(database, "previous", "effective")

    assert comparison["normalized_key_changes"] == {
        "added": 1,
        "removed": 1,
        "changed": 2,
        "unchanged": 0,
    }
    assert comparison["coverage_changes"] == {
        "gained": 1,
        "lost": 1,
        "retained": 2,
        "uncovered_in_both": 0,
    }
    assert comparison["changed_structured_selectors"] == {"VBN": 1}


def test_sidecar_accounting_checks_mutually_exclusive_totals(tmp_path: Path) -> None:
    sidecar_path = tmp_path / "provenance.jsonl.gz"
    header = {"asset_sha256": "a" * 64, "record_count": 6}
    records = [
        {"inventory_membership": "lexhint", "normalized_key": "base", "source_entry_count": 2, "literal_keys": ["Base", "base"], "final_disposition": "baseline_preserved"},
        {"inventory_membership": "lexhint", "normalized_key": "added", "source_entry_count": 1, "literal_keys": ["added"], "final_disposition": "added_generated"},
        {"inventory_membership": "lexhint", "normalized_key": "generationfail", "source_entry_count": 1, "literal_keys": ["generationfail"], "final_disposition": "unresolved_generation_failure"},
        {"inventory_membership": "lexhint", "normalized_key": "conversionfail", "source_entry_count": 1, "literal_keys": ["conversionfail"], "final_disposition": "unresolved_generated_conversion_failure"},
        {"inventory_membership": "lexhint", "normalized_key": "excluded", "source_entry_count": 1, "literal_keys": ["excluded"], "final_disposition": "unresolved_generation_review_required"},
        {"inventory_membership": "legacy_only", "normalized_key": "baselineonly", "source_entry_count": 0, "literal_keys": [], "final_disposition": "baseline_only"},
    ]
    with gzip.open(sidecar_path, "wt", encoding="utf-8") as target:
        target.write(json.dumps(header) + "\n")
        for row in records:
            target.write(json.dumps(row) + "\n")
    expected = {
        "eligible_new_key_count": 4,
        "inventory_normalized_key_count": 5,
        "inventory_literal_spelling_count": 6,
        "normalization_collision_count": 1,
        "baseline_overlap_key_count": 1,
        "generation_success_count": 1,
        "generation_failure_count": 1,
        "conversion_failure_count": 1,
        "review_exclusion_count": 1,
        "baseline_only_key_count": 1,
        "source_entry_count": 6,
        "final_disposition_counts": {
            "added_generated": 1,
            "baseline_only": 1,
            "baseline_preserved": 1,
            "unresolved_generated_conversion_failure": 1,
            "unresolved_generation_failure": 1,
            "unresolved_generation_review_required": 1,
        },
    }

    actual_header, counts, specials = _audit_sidecar(sidecar_path, "a" * 64, expected)

    assert actual_header == header
    assert counts["eligible_new_key_count"] == 4
    assert counts["accounting_complete"] == 1
    assert counts["conversion_failure_count"] == 1
    assert specials == {}


def test_sidecar_rejects_nonexclusive_summary_totals(tmp_path: Path) -> None:
    sidecar_path = tmp_path / "provenance.jsonl.gz"
    header = {"asset_sha256": "b" * 64, "record_count": 1}
    row = {
        "inventory_membership": "lexhint",
        "normalized_key": "new",
        "source_entry_count": 1,
        "literal_keys": ["new"],
        "final_disposition": "added_generated",
    }
    with gzip.open(sidecar_path, "wt", encoding="utf-8") as target:
        target.write(json.dumps(header) + "\n")
        target.write(json.dumps(row) + "\n")
    expected = {
        "eligible_new_key_count": 2,
        "inventory_normalized_key_count": 1,
        "inventory_literal_spelling_count": 1,
        "normalization_collision_count": 0,
        "baseline_overlap_key_count": 0,
        "generation_success_count": 1,
        "generation_failure_count": 0,
        "conversion_failure_count": 0,
        "review_exclusion_count": 0,
        "baseline_only_key_count": 0,
        "source_entry_count": 1,
        "final_disposition_counts": {
            "added_generated": 1,
            "baseline_only": 0,
            "baseline_preserved": 0,
            "unresolved_generated_conversion_failure": 0,
            "unresolved_generation_failure": 0,
            "unresolved_generation_review_required": 0,
        },
    }

    try:
        _audit_sidecar(sidecar_path, "b" * 64, expected)
    except ValueError as error:
        assert "eligible-new-key accounting" in str(error)
    else:
        raise AssertionError("inconsistent eligible-key total was accepted")
