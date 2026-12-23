from __future__ import annotations

from typing import Any

import g2lex
import pytest
from lexhint import DictionaryEntry, Pronunciation

from g2lex_data.lexhint_inventory import iter_inventory_dispositions
from g2lex_data.transforms.en_us_gold_expansion import (
    build_legacy_provenance,
    convert_ipa_to_kokoro,
    expand_inventory,
)


def entry(word: str, pos: str = "noun", *pronunciations: Pronunciation) -> DictionaryEntry:
    return DictionaryEntry(word, pos, (), pronunciations=tuple(pronunciations))


def dispositions(entries: list[DictionaryEntry], existing: dict[str, object] | None = None) -> list[dict[str, Any]]:
    existing_keys = {key.lower() for key in (existing or {})}
    return list(iter_inventory_dispositions(entries, existing_keys=existing_keys))


def test_source_precedence_is_per_pos_and_preserves_distinct_selectors() -> None:
    rows = dispositions(
        [
            entry("Live", "verb", Pronunciation("[ˈlɪv]", ("US",))),
            entry("LIVE", "noun", Pronunciation("[laɪv]")),
            entry("live", "noun", Pronunciation("[laɪv]", ("US",))),
            entry("LIVE", "adjective", Pronunciation("[læɪv]")),
        ]
    )
    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}"), codec=lambda ipa: ipa
    )
    report = list(finalized)

    assert expanded["live"] == {"DEFAULT": "laɪv", "NOUN": "laɪv", "VERB": "ˈlɪv", "ADJ": "læɪv"}
    assert report[0]["final_disposition"] == "added_mixed_us_neutral_ipa"
    assert report[0]["selected_source_categories"] == ["us_tagged_ipa", "neutral_ipa"]
    assert report[0]["output_pronunciations"][0]["source_references"][0]["literal_key"] == "Live"


def test_existing_effective_keys_are_preserved_and_not_overwritten() -> None:
    existing = {"Live": ["ˈlɪv"], "Null": None, "sel": {"DEFAULT": "sɛl"}}
    rows = dispositions(
        [
            entry("live", "noun", Pronunciation("[laɪv]", ("US",))),
            entry("null", "noun", Pronunciation("[nʌl]", ("US",))),
        ],
        existing,
    )
    expanded, finalized = expand_inventory(
        existing, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}")
    )
    report = list(finalized)
    assert expanded == existing
    assert [row["normalized_key"] for row in report] == ["live", "null", "sel"]
    assert [row["final_disposition"] for row in report] == ["existing", "existing", "existing"]
    assert report[0]["output_has_pronunciation"] is True
    assert report[1]["output_has_pronunciation"] is False
    assert report[2]["record_type"] == "legacy_only"
    assert report[2]["asset_keys"] == ["sel"]

def test_unlived_is_labeled_as_generated_and_keeps_generator_ipa() -> None:
    rows = dispositions([entry("unlived", "adjective")])
    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: "ʌnlˈɪvd"
    )
    report = next(iter(finalized))

    assert expanded["unlived"] == convert_ipa_to_kokoro("ʌnlˈɪvd")
    assert report["final_disposition"] == "added_generated"
    assert report["generation"]["original_ipa"] == "ʌnlˈɪvd"
    assert report["generation"]["review_status"] == "unreviewed"
    assert report["generation_trigger"] == "no_eligible_source_ipa"


def test_lossy_source_conversion_falls_back_to_generator_with_failure_record() -> None:
    rows = dispositions([entry("word", "noun", Pronunciation("[ˈwɜːd]", ("US",)))])
    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: "ˈwɜɹd"
    )
    report = next(iter(finalized))

    assert expanded["word"] == convert_ipa_to_kokoro("ˈwɜɹd")
    assert report["final_disposition"] == "added_generated"
    assert report["conversion_failure"]["reason"]
    assert report["generation_trigger"] == "conversion_failure"


def test_generator_failure_is_explicitly_unresolved() -> None:
    rows = dispositions([entry("unpronounced")])

    def fail(word: str) -> str:
        raise RuntimeError(f"cannot generate {word}")

    expanded, finalized = expand_inventory({}, rows, generate_ipa=fail)
    report = next(iter(finalized))

    assert expanded == {}
    assert report["final_disposition"] == "unresolved_generation_failure"
    assert report["generation_failure"] == "cannot generate unpronounced"


def test_generated_ipa_conversion_failure_is_distinct_from_generation_failure() -> None:
    rows = dispositions([entry("word")])

    def reject_conversion(ipa: str) -> str:
        raise ValueError(f"unsupported generated IPA: {ipa}")

    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda _word: "ˈwɜːd", codec=reject_conversion
    )
    report = next(iter(finalized))

    assert expanded == {}
    assert report["final_disposition"] == "unresolved_generated_conversion_failure"
    assert report["generation"]["original_ipa"] == "ˈwɜːd"
    assert report["unknown_outputs"][0]["reason"] == "generated_conversion_failure"
    assert report["unknown_outputs"][0]["source_references"][0]["review_status"] == "unreviewed"


def test_codec_rejects_length_and_other_lossy_symbols() -> None:
    with pytest.raises(ValueError, match="ː"):
        convert_ipa_to_kokoro("ˈriːd")
    with pytest.raises(ValueError, match="whitespace"):
        convert_ipa_to_kokoro("ˈnɛw jɔrk")
    with pytest.raises(ValueError, match="would lose or alter"):
        convert_ipa_to_kokoro("ˈe")
    with pytest.raises(ValueError, match="əʊ"):
        convert_ipa_to_kokoro("ˈəʊ")
    assert convert_ipa_to_kokoro("ˈeɪ") == "ˈA"


def test_codec_preserves_supported_us_ipa_stress_and_affricates() -> None:
    assert convert_ipa_to_kokoro("ˈt͡ʃɝt͡ʃ") == "ˈʧɜɹʧ"



def test_multiple_source_variants_have_deterministic_order_and_provenance() -> None:
    source_entries = [
        entry(
            "word",
            "noun",
            Pronunciation("[ˈwɜɹd]", ("US",)),
            Pronunciation("[wɜɹd]", ("US",)),
        )
    ]
    results = []
    for _ in range(2):
        expanded, finalized = expand_inventory(
            {}, dispositions(source_entries), generate_ipa=lambda word: pytest.fail(word), codec=lambda ipa: ipa
        )
        results.append((expanded, list(finalized)))

    assert results[0] == results[1]
    assert results[0][0]["word"] == ("ˈwɜɹd", "wɜɹd")
    assert len(results[0][1][0]["output_pronunciations"]) == 2



def test_legacy_provenance_tracks_aliases_selectors_and_identical_sources() -> None:
    gold_entries = {
        "Word": "same",
        "word": "same",
        "Case": {"DEFAULT": "default", "NOUN": "noun"},
        "Null": None,
    }
    silver_entries = {"word": "same", "other": "other"}
    gold_aliases = g2lex.CaseAliasMapping(gold_entries)
    silver_aliases = g2lex.CaseAliasMapping(silver_entries)
    baseline = {
        key: gold_aliases[key] if key in gold_aliases else silver_aliases[key]
        for key in sorted(set(gold_aliases) | set(silver_aliases))
    }
    sources = [
        {
            "source_id": "gold-source",
            "source_role": "gold",
            "source_path": "gold.json",
            "source_sha256": "a" * 64,
            "entries": gold_entries,
            "aliases": gold_aliases,
        },
        {
            "source_id": "silver-source",
            "source_role": "silver",
            "source_path": "silver.json",
            "source_sha256": "b" * 64,
            "entries": silver_entries,
            "aliases": silver_aliases,
        },
    ]
    provenance = build_legacy_provenance(baseline, sources)

    word = provenance["word"]
    same = next(item for item in word["output_pronunciations"] if item["kokoro_v1"] == "same")
    assert {ref["source_id"] for ref in same["source_references"]} == {
        "gold-source",
        "silver-source",
    }
    assert {ref["source_key"] for ref in same["source_references"]} >= {"Word", "word"}
    assert len(same["asset_variants"]) >= 2
    assert {candidate["source_role"]: candidate["selected"] for candidate in word["legacy_source_candidates"]} == {
        "gold": True,
        "silver": False,
    }

    case_pronunciations = {
        item["kokoro_v1"]: item["asset_variants"] for item in provenance["case"]["output_pronunciations"]
    }
    assert {variant["selectors"][0] for variant in case_pronunciations["noun"]} == {"NOUN"}
    assert provenance["null"]["unknown_outputs"][0]["reason"] == "explicit_null"
    assert provenance["null"]["unknown_outputs"][0]["source_references"]
