from __future__ import annotations

import pytest

from g2lex_data.lexhint_inventory import iter_spelling_dispositions
from g2lex_data.transforms.en_us_gold_espeak_expansion import (
    FRONTEND_PROFILE,
    _convert_espeak_ipa,
    _reviewed_exception_payload,
    _version_pinned_backend,
    expand_spelling_inventory,
)


class SpellingOnlyEntry:
    def __init__(self, word: str) -> None:
        self.word = word

    @property
    def pronunciations(self) -> object:
        raise AssertionError("the spelling-only path must not read LexHint pronunciations")


def spelling_rows(words: list[str], existing: dict[str, object] | None = None):
    existing_keys = {key.lower() for key in (existing or {})}
    return list(
        iter_spelling_dispositions(
            [SpellingOnlyEntry(word) for word in words], existing_keys=existing_keys
        )
    )


def test_spelling_inventory_groups_normalized_collisions_without_pronunciation_access() -> None:
    rows = spelling_rows(["Alpha", "alpha", "beta"], {"ALPHA": None})

    assert rows == [
        {
            "normalized_key": "alpha",
            "literal_keys": ["Alpha", "alpha"],
            "lexhint_storage_keys": ["alpha"],
            "source_entry_count": 2,
            "source_pronunciation_count": 0,
            "empty_ipa_count": 0,
            "source_evidence_categories": [],
            "pronunciations": [],
            "initial_disposition": "existing",
        },
        {
            "normalized_key": "beta",
            "literal_keys": ["beta"],
            "lexhint_storage_keys": ["beta"],
            "source_entry_count": 1,
            "source_pronunciation_count": 0,
            "empty_ipa_count": 0,
            "source_evidence_categories": [],
            "pronunciations": [],
            "initial_disposition": "eligible_generated",
        },
    ]


def test_spelling_inventory_rejects_unsorted_source_instead_of_splitting_collisions() -> None:
    with pytest.raises(ValueError, match="not sorted"):
        list(iter_spelling_dispositions([SpellingOnlyEntry("z"), SpellingOnlyEntry("a")], existing_keys=set()))


def test_baseline_empty_null_and_structured_values_are_preserved_exactly() -> None:
    baseline = {
        "Lead": ["lˈid", "lˈɛd"],
        "Null": None,
        "Empty": "",
        "Tagged": {"DEFAULT": ["tˈag"], "VERB": "tˈagd"},
    }
    rows = spelling_rows(["empty", "lead", "New", "new", "null", "tagged"], baseline)
    generated_inputs: list[str] = []

    def generate(word: str) -> str:
        generated_inputs.append(word)
        return f"raw:{word}"

    combined, generated, records = expand_spelling_inventory(
        baseline,
        rows,
        generate_ipa=generate,
        converter=lambda ipa: (f"stored:{ipa}", f"final:{ipa}"),
    )
    report = list(records)

    assert combined["Lead"] == ["lˈid", "lˈɛd"]
    assert type(combined["Lead"]) is list
    assert combined["Null"] is None
    assert combined["Empty"] == ""
    assert combined["Tagged"] == {"DEFAULT": ["tˈag"], "VERB": "tˈagd"}
    assert type(combined["Tagged"]["DEFAULT"]) is list
    assert generated_inputs == ["new"]
    assert combined["new"] == "stored:raw:new"
    assert generated == {"new": "stored:raw:new"}
    assert [row["final_disposition"] for row in report] == [
        "baseline_preserved",
        "baseline_preserved",
        "added_generated",
        "baseline_preserved",
        "baseline_preserved",
    ]
    assert report[2]["generation"]["input_spelling"] == "new"
    assert report[2]["generation"]["original_ipa"] == "raw:new"
    assert report[2]["generation"]["converted_value"] == "stored:raw:new"
    assert report[2]["generation"]["review_status"] == "unreviewed"


def test_new_key_failures_and_exclusions_are_accounted_once() -> None:
    rows = spelling_rows(["bad", "excluded", "fail", "new", "new"])
    calls: list[str] = []

    def generate(word: str) -> str:
        calls.append(word)
        if word == "fail":
            raise RuntimeError("eSpeak failed")
        return f"ipa:{word}"

    def converter(ipa: str) -> tuple[str, str]:
        if ipa == "ipa:bad":
            raise ValueError("unsupported symbol")
        return f"stored:{ipa}", f"final:{ipa}"

    accounting: dict[str, int] = {}
    combined, generated, rows_out = expand_spelling_inventory(
        {},
        rows,
        generate_ipa=generate,
        converter=converter,
        generation_review_exclusions={"excluded": "manual review required"},
        accounting=accounting,
    )
    report = list(rows_out)
    assert generated == {"new": "stored:ipa:new"}
    by_key = {row["normalized_key"]: row for row in report}

    assert calls == ["bad", "fail", "new"]
    assert combined == {"new": "stored:ipa:new"}
    assert by_key["bad"]["final_disposition"] == "unresolved_generated_conversion_failure"
    assert by_key["bad"]["generation"]["original_ipa"] == "ipa:bad"
    assert by_key["fail"]["final_disposition"] == "unresolved_generation_failure"
    assert by_key["excluded"]["final_disposition"] == "unresolved_generation_review_required"
    assert by_key["excluded"]["generation"]["review_exclusion_reason"] == "manual review required"
    assert accounting["eligible_new_key_count"] == 4
    assert accounting["generation_success_count"] == 1
    assert accounting["generation_failure_count"] == 1
    assert accounting["conversion_failure_count"] == 1
    assert accounting["review_exclusion_count"] == 1
    assert accounting["eligible_new_key_count"] == sum(
        accounting[name]
        for name in (
            "generation_success_count",
            "generation_failure_count",
            "conversion_failure_count",
            "review_exclusion_count",
        )
    )


def test_backend_policy_pins_version_without_library_hash_gates(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class FakeBackend:
        def __init__(self, **kwargs: object) -> None:
            calls.update(kwargs)
            self.identity = type("Identity", (), {"version": "1.52.0"})()
            self.closed = False

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(
        "g2lex_data.transforms.en_us_gold_espeak_expansion.EspeakBackend", FakeBackend
    )

    backend = _version_pinned_backend(
        {"espeak_expected_version": "1.52.0.1"}, "canonical"
    )

    assert calls == {
        "expected_version": "1.52.0.1",
        "noncanonical_candidate": False,
    }
    assert backend.identity.version == "1.52.0"




def test_reviewed_exception_payload_is_hash_bound_and_token_context_scoped() -> None:
    from g2lex_data.config import load_config

    record = load_config().asset("en-us:gold-expanded")
    inputs = dict(record.transform_inputs or {})
    payload = _reviewed_exception_payload(inputs)

    assert payload["schema_version"] == 2
    assert len(str(payload["sha256"])) == 64
    assert payload["records"] == [
        {
            "id": "unlived-lexical-token-v2",
            "spelling": "unlived",
            "normalized_key": "unlived",
            "phoneme_encoding": "kokoro-v1",
            "kokoro_v1": "ʌnlˈɪvd",
            "scope": "lexical_token",
            "scope_definition": (
                "one lexical token after consumer tokenization, whether standalone or in sentence context; "
                "does not override an exact baseline entry"
            ),
            "selectors": [],
            "evidence": (
                "User confirmed the short-ɪ pronunciation for the sentence-context regressions "
                "unlived-former-life-he-unlived-his-former-life.wav (SHA-256 "
                "78c1b9a001953b4aed31c1d1ec635fb2fd405ed2361fe7a25c0d7fe463560367) and "
                "unlived-life-an-unlived-life.wav (SHA-256 "
                "fe08f493970b1bb488582b19838e47b29b8be27770a12a877adadbcbe7b23401); earlier "
                "standalone listening evidence is in g2lex_gold_expanded_replacement_brief.md."
            ),
            "review_status": "owner_confirmed_lexical_token_scope",
            "overrides_exact_baseline": False,
        }
    ]

    bad_inputs = dict(inputs)
    bad_inputs["reviewed_exceptions"] = [
        {**inputs["reviewed_exceptions"][0], "scope": "phrase"}
    ]
    with pytest.raises(ValueError, match="outside the approved unlived scope"):
        _reviewed_exception_payload(bad_inputs)

@pytest.mark.parametrize(
    ("raw_ipa", "stored", "model_facing"),
    [
        ("(en)ˈe", "ˈA", "ˈA"),
        ("(de)ˈeɪ", "ˈAɪ", "ˈAɪ"),
        ("t͡ʃ", "ʧ", "ʧ"),
        ("d͡ʒ", "ʤ", "ʤ"),
        ("ɚ", "əɹ", "əɹ"),
        ("n̩", "ᵊn", "ᵊn"),
        ("ɜː", "ɜɹ", "ɜɹ"),
        ("ɾ", "ɾ", "T"),
        ("ʔ", "ʔ", "t"),
        ("ˌɪntəfˈɪ\u200dɹd", "ˌɪntəfˈɪɹd", "ˌɪntəfˈɪɹd"),
        ("dᵻsˈɪʒənz", "dᵻsˈɪʒənz", "dᵻsˈɪʒənz"),
        ("ʌnlˈɪvd", "ʌnlˈɪvd", "ʌnlˈɪvd"),
    ],
)
def test_pinned_espeak_conversion_matches_fallback_realization(
    raw_ipa: str, stored: str, model_facing: str
) -> None:
    assert _convert_espeak_ipa(raw_ipa) == (stored, model_facing)


def test_stored_value_is_pre_finalization_and_frontend_is_pinned() -> None:
    from kokorog2p.en.phoneme_codec import MISAKI_V1
    from kokorog2p.en.realization import finalize_english_phonemes

    stored, model_facing = _convert_espeak_ipa("ˈɾʔ")

    assert FRONTEND_PROFILE == MISAKI_V1.id == "hexgrad-misaki-v1"
    assert stored == "ˈɾʔ"
    assert model_facing == "ˈTt"
    assert finalize_english_phonemes(stored, profile=MISAKI_V1) == model_facing


def test_malformed_markers_controls_and_unsupported_diphthongs_are_rejected() -> None:
    with pytest.raises(ValueError, match="malformed language marker"):
        _convert_espeak_ipa("(en")
    with pytest.raises(ValueError, match=r"control U\+000D"):
        _convert_espeak_ipa("ˈɪ" + chr(13))
    with pytest.raises(ValueError, match="unsupported model symbols: a"):
        _convert_espeak_ipa("ˈaɪ")
    with pytest.raises(ValueError, match="unsupported model symbols"):
        _convert_espeak_ipa("ˈ☃")
    with pytest.raises(ValueError, match="multi-token output"):
        _convert_espeak_ipa("hɛloʊ wɜɹld")


def test_conversion_parity_uses_model_facing_output_without_double_rewrite() -> None:
    stored, model_facing = _convert_espeak_ipa("ˈɾʔ")
    assert stored != model_facing
    assert model_facing == "ˈTt"
