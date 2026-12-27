from __future__ import annotations

from pathlib import Path
from typing import Any

import g2lex
import pytest
from lexhint import DictionaryEntry, Pronunciation

from g2lex_data.espeak import EspeakIdentity
from g2lex_data.lexhint_inventory import iter_inventory_dispositions
from g2lex_data.transforms.en_us_gold_expansion import (
    _generator_runtime_record,
    _review_statuses,
    build_legacy_provenance,
    convert_ipa_to_kokoro,
    expand_inventory,
)


def entry(word: str, pos: str = "noun", *pronunciations: Pronunciation) -> DictionaryEntry:
    return DictionaryEntry(word, pos, (), pronunciations=tuple(pronunciations))


def dispositions(entries: list[DictionaryEntry], existing: dict[str, object] | None = None) -> list[dict[str, Any]]:
    existing_keys = {key.lower() for key in (existing or {})}
    return list(iter_inventory_dispositions(entries, existing_keys=existing_keys))


def test_generator_runtime_provenance_keeps_legacy_and_adds_stable_identity() -> None:
    identity = EspeakIdentity(
        version="1.52.0",
        git_revision="revision",
        library_path=Path("/engine/libespeak-ng.so"),
        library_sha256="a" * 64,
        data_path=Path("/engine/espeak-ng-data"),
        data_sha256="b" * 64,
        provider="native-provider",
        runtime_package_version="0.1.6",
        loader_package_version="0.2.4",
        platform="linux-x86_64",
        native_mode=True,
        phoneme_output_api="native-trace",
        phoneme_parity="exact",
        exact_clause_api=True,
        expected_library_sha256="a" * 64,
        expected_data_sha256="b" * 64,
    )

    runtime = _generator_runtime_record(identity)

    assert runtime["runtime_identity"] == identity.to_dict()
    assert runtime["stable_identity"] == identity.stable_dict()
    assert runtime["stable_identity_sha256"] == identity.stable_fingerprint
    assert runtime["execution_diagnostics"] == identity.execution_diagnostics_dict()


def test_candidate_review_status_requires_new_candidate_reviews() -> None:
    quality, license, configured = _review_statuses(
        {
            "quality_review_status": "quality_review_passed",
            "license_review_status": "publication_review_approved",
        },
        "candidate",
    )

    assert quality == "candidate_quality_review_required"
    assert license == "candidate_license_review_required_before_publication"
    assert configured == {
        "quality_status": "quality_review_passed",
        "license_status": "publication_review_approved",
    }


def test_canonical_review_status_is_unchanged() -> None:
    quality, license, configured = _review_statuses(
        {
            "quality_review_status": "quality_review_passed",
            "license_review_status": "publication_review_approved",
        },
        "canonical",
    )

    assert quality == "quality_review_passed"
    assert license == "publication_review_approved"
    assert configured == {
        "quality_status": "quality_review_passed",
        "license_status": "publication_review_approved",
    }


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

def test_lead_baseline_value_is_preserved_despite_lexhint_heteronyms() -> None:
    existing = {"lead": "lˈid"}
    rows = dispositions(
        [
            entry(
                "lead",
                "noun",
                Pronunciation("[ˈlɛd]", ("US",)),
                Pronunciation("[ˈliːd]", ("US",)),
            )
        ],
        existing,
    )
    expanded, finalized = expand_inventory(
        existing, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}")
    )
    report = next(iter(finalized))
    assert expanded == existing
    assert report["final_disposition"] == "existing"
    assert [item["normalized_ipa"] for item in report["pronunciations"]] == ["ˈlɛd", "ˈliːd"]
    assert report["output_pronunciations"][0]["kokoro_v1"] == "lˈid"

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


def test_partial_source_ipa_is_excluded_but_preserved_in_provenance() -> None:
    rows = dispositions(
        [
            entry(
                "hot dog",
                "noun",
                Pronunciation("[ˈhɑt.dɔɡ]", ("US",)),
                Pronunciation("[-dɑɡ]", ("US",)),
                Pronunciation("[-ˈdɑɡ]", ("US",)),
            ),
            entry("cryptoexchange", "noun", Pronunciation("[ˈkɹɪptoʊɛksʧeɪndʒ]", ("US",)), Pronunciation("[-ɛks-]", ("US",))),
        ]
    )
    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}"), codec=lambda ipa: ipa
    )
    reports = {row["normalized_key"]: row for row in finalized}
    assert expanded["hot dog"] == "ˈhɑt.dɔɡ"
    assert "dɑɡ" not in expanded["hot dog"]
    assert len(reports["hot dog"]["excluded_partial_pronunciations"]) == 2
    assert len(reports["cryptoexchange"]["excluded_partial_pronunciations"]) == 1
    assert reports["hot dog"]["source_pronunciation_count"] == 3


def test_partial_us_source_falls_back_to_complete_neutral_ipa() -> None:
    rows = dispositions(
        [
            entry(
                "word",
                "noun",
                Pronunciation("[-wɜɹd]", ("US",)),
                Pronunciation("[ˈwɜɹd]"),
            )
        ]
    )
    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}"), codec=lambda ipa: ipa
    )
    report = next(iter(finalized))
    assert expanded["word"] == "ˈwɜɹd"
    assert report["selected_source_categories"] == ["neutral_ipa"]
    assert len(report["excluded_partial_pronunciations"]) == 1

def test_configured_generation_review_exclusion_stays_unresolved() -> None:
    rows = dispositions([entry("shtikels")])
    expanded, finalized = expand_inventory(
        {},
        rows,
        generate_ipa=lambda word: "ˌɛsˈeɪtʃtˈɪkəlz",
        generation_review_exclusions={
            "shtikels": "letter-name pronunciation is not supported by lexical evidence"
        },
    )
    report = next(iter(finalized))
    assert expanded == {}
    assert report["final_disposition"] == "unresolved_generation_review_required"
    assert report["generation"]["original_ipa"] == "ˌɛsˈeɪtʃtˈɪkəlz"
    assert report["generation"]["review_status"] == "blocked_pending_review"
    assert report["unknown_outputs"][0]["reason"] == "generation_review_required"

def test_supported_source_variants_survive_other_conversion_failures() -> None:
    rows = dispositions(
        [
            entry(
                "Nguyen",
                "name",
                Pronunciation("[wɪn]", ("US",)),
                Pronunciation("[nwɪn]", ("US",)),
                Pronunciation("[ˈnuːjən]", ("US",)),
            )
        ]
    )

    def codec(ipa: str) -> str:
        if "ː" in ipa:
            raise ValueError("unsupported length mark")
        return ipa

    expanded, finalized = expand_inventory(
        {}, rows, generate_ipa=lambda word: pytest.fail(f"unexpected generation for {word}"), codec=codec
    )
    report = next(iter(finalized))
    assert expanded["nguyen"] == ("wɪn", "nwɪn")
    assert report["final_disposition"] == "added_us_tagged_ipa"
    assert report["output_has_pronunciation"] is True
    assert report["conversion_failures"][0]["reason"] == "unsupported length mark"
    assert report["unknown_outputs"][0]["reason"] == "source_conversion_failure"
    assert report["unknown_outputs"][0]["source_references"][0]["original_ipa"] == "[ˈnuːjən]"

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
