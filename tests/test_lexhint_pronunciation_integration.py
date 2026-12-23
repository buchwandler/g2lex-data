from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import g2lex
import pytest
from lexhint import Lexicon
from lexhint.builder import build_dictionary

from g2lex_data.config import load_config
from g2lex_data.transforms import apply


def _build_fixture(tmp_path: Path) -> Path:
    source = tmp_path / "dictionary.jsonl"
    records = [
        {
            "word": "live",
            "lang_code": "en",
            "pos": "verb",
            "sounds": [{"ipa": "[ˈlɪv]"}],
            "senses": [{"glosses": ["to live"]}],
        },
        {
            "word": "live",
            "lang_code": "en",
            "pos": "adjective",
            "sounds": [
                {"ipa": "[ˈlaɪv]", "tags": ["US"]},
                {"ipa": "[ˈlɪv]", "tags": ["GB"]},
            ],
            "senses": [{"glosses": ["alive"]}],
        },
        {
            "word": "neutral",
            "lang_code": "en",
            "pos": "noun",
            "sounds": [{"ipa": "[ˈnjuːtrəl]"}],
            "senses": [{"glosses": ["not regional"]}],
        },
    ]
    source.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
    artifact, _ = build_dictionary(
        "en", source, output=tmp_path / "lexhint.sqlite3", no_frequency=True
    )
    return artifact


def _build_portuguese_fixture(tmp_path: Path) -> Path:
    source = tmp_path / "pt-dictionary.jsonl"
    record = {
        "word": "leite",
        "lang_code": "pt",
        "pos": "noun",
        "sounds": [
            {"ipa": "[ˈlej.t͡ʃi]", "tags": ["Brazil"]},
            {"ipa": "[ˈleɪ̯.t͡ʃi]", "tags": ["Brazil"]},
            {"ipa": "[ˈlej.ti]", "tags": ["Northeast-Brazil"]},
            {"ipa": "[ˈlɐj.tɨ]", "tags": ["Portugal"]},
            {"ipa": "[ˈlej.tɨ]", "tags": ["Northern", "Portugal"]},
            {"ipa": "[ˈle.tɨ]", "tags": ["Portugal", "Southern"]},
        ],
        "senses": [{"glosses": ["milk"]}],
    }
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    artifact, _ = build_dictionary("pt", source, output=tmp_path / "pt.sqlite3", no_frequency=True)
    return artifact


def _pt_record(locale: str | None) -> object:
    base = load_config().asset("pt:lexhint")
    inputs = dict(base.transform_inputs or {})
    if locale is None:
        inputs.pop("lexhint_locale", None)
    else:
        inputs["lexhint_locale"] = locale
    return replace(
        base,
        id=f"pt:{locale or 'neutral'}",
        transform_inputs=inputs,
    )


def _record(locale: str | None) -> object:
    base = load_config().asset("de-de:crane")
    return replace(
        base,
        id=f"en:{locale or 'neutral'}",
        language="en-US",
        source_format="lexhint-dictionary",
        source_provider="lexhint",
        transform="lexhint-pronunciation-lowercase-v1",
        transform_inputs={
            "lexhint_language": "en",
            "lexhint_variant": "dictionary",
            "lexhint_source_variant": "native",
            "lexhint_schema_version": "10",
            "lexhint_locale": locale,
            "include_neutral": True,
        },
    )




def test_one_artifact_can_derive_locale_outputs(tmp_path: Path) -> None:
    artifact = _build_fixture(tmp_path)
    us = apply(_record("en_US"), artifact, tmp_path / "us")
    gb = apply(_record("en_GB"), artifact, tmp_path / "gb")
    assert us.input_path.read_bytes() != gb.input_path.read_bytes()
    assert json.loads(us.input_path.read_text(encoding="utf-8"))["live"] == {
        "DEFAULT": "ˈlɪv",
        "VERB": "ˈlɪv",
        "ADJ": "ˈlaɪv",
    }
    assert json.loads(gb.input_path.read_text(encoding="utf-8"))["live"] == "ˈlɪv"
    assert us.metadata["transform_inputs"] != gb.metadata["transform_inputs"]
    assert (
        us.metadata["source_sha256"]
        == gb.metadata["source_sha256"]
        == hashlib.sha256(artifact.read_bytes()).hexdigest()
    )


def test_portuguese_locale_projections_share_one_artifact(tmp_path: Path) -> None:
    artifact = _build_portuguese_fixture(tmp_path)
    br = apply(_pt_record("pt_BR"), artifact, tmp_path / "br")
    pt = apply(_pt_record("pt_PT"), artifact, tmp_path / "pt")
    neutral = apply(_pt_record(None), artifact, tmp_path / "neutral")
    br_values = json.loads(br.input_path.read_text(encoding="utf-8"))
    pt_values = json.loads(pt.input_path.read_text(encoding="utf-8"))
    neutral_values = json.loads(neutral.input_path.read_text(encoding="utf-8"))

    assert br_values["leite"] == [
        "ˈlej.t͡ʃi",
        "ˈleɪ̯.t͡ʃi",
        "ˈlej.ti",
    ]
    assert pt_values["leite"] == ["ˈlɐj.tɨ", "ˈlej.tɨ", "ˈle.tɨ"]
    assert neutral_values["leite"] == [
        "ˈlej.t͡ʃi",
        "ˈleɪ̯.t͡ʃi",
        "ˈlej.ti",
        "ˈlɐj.tɨ",
        "ˈlej.tɨ",
        "ˈle.tɨ",
    ]
    assert br.input_path.read_bytes() != pt.input_path.read_bytes()
    assert br.metadata["source_sha256"] == pt.metadata["source_sha256"]
    assert br.metadata["source_sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert br.metadata["transform_inputs"] != pt.metadata["transform_inputs"]
    assert br.metadata["transform_inputs"]["lexhint_locale"] == "pt_BR"
    assert pt.metadata["transform_inputs"]["lexhint_locale"] == "pt_PT"


def test_portuguese_regional_values_round_trip_through_g2lex(tmp_path: Path) -> None:
    artifact = _build_portuguese_fixture(tmp_path)
    br = apply(_pt_record("pt_BR"), artifact, tmp_path / "br")
    pt = apply(_pt_record("pt_PT"), artifact, tmp_path / "pt")
    br_asset = tmp_path / "pt-br.g2lex"
    pt_asset = tmp_path / "pt-pt.g2lex"
    g2lex.pack_file(br.input_path, br_asset, input_format=br.input_format, source_id="fixture")
    g2lex.pack_file(pt.input_path, pt_asset, input_format=pt.input_format, source_id="fixture")

    with g2lex.open(br_asset) as lexicon:
        assert lexicon.lookup("leite") == "ˈlej.t͡ʃi"
        assert lexicon.lookup_all("leite") == (
            "ˈlej.t͡ʃi",
            "ˈleɪ̯.t͡ʃi",
            "ˈlej.ti",
        )
    with g2lex.open(pt_asset) as lexicon:
        assert lexicon.lookup("leite") == "ˈlɐj.tɨ"
        assert lexicon.lookup_all("leite") == (
            "ˈlɐj.tɨ",
            "ˈlej.tɨ",
            "ˈle.tɨ",
        )


def test_neutral_pronunciation_survives_locale_filtering(tmp_path: Path) -> None:
    artifact = _build_fixture(tmp_path)
    result = apply(_record("en_US"), artifact, tmp_path / "us")
    values = json.loads(result.input_path.read_text(encoding="utf-8"))
    assert values["neutral"] == "ˈnjuːtrəl"


def test_transformed_values_round_trip_through_g2lex(tmp_path: Path) -> None:
    artifact = _build_fixture(tmp_path)
    result = apply(_record("en_US"), artifact, tmp_path / "us")
    asset = tmp_path / "asset.g2lex"
    g2lex.pack_file(result.input_path, asset, input_format=result.input_format, source_id="fixture")
    with g2lex.open(asset) as lexicon:
        assert lexicon.lookup("live", tag="ADJ") == "ˈlaɪv"
        assert lexicon.lookup_all("neutral") == ("ˈnjuːtrəl",)
    assert (
        Lexicon.from_path(artifact, language="en", locale="en_US").metadata["schema_version"]
        == "10"
    )


@pytest.mark.parametrize(
    ("language", "word", "ipa"),
    (
        ("cs", "DŮM", "duːm"),
        ("el", "ΣΠΊΤΙ", "ˈspiti"),
        ("es", "CASA", "ˈkasa"),
        ("fr", "MAISON", "mɛzɔ̃"),
        ("id", "RUMAH", "ˈrumah"),
        ("it", "CASA", "ˈkaza"),
        ("ja", "家", "kaː"),
        ("ko", "집", "tɕipː"),
        ("ku", "MAL", "mal"),
        ("ms", "RUMAH", "rumah"),
        ("pl", "DOM", "dɔm"),
        ("pt", "AÇÃO", "aˈsɐ̃w"),
        ("ru", "ДОМ", "ˈdom"),
        ("th", "บ้าน", "baːn˥"),
        ("tr", "EV", "ev"),
        ("vi", "NHÀ", "naː˧˩"),
        ("zh", "家", "tɕja˥"),
    ),
)
def test_multilingual_fixture_round_trip(
    tmp_path: Path, language: str, word: str, ipa: str
) -> None:
    source = tmp_path / f"{language}.jsonl"
    source.write_text(
        json.dumps(
            {
                "word": word,
                "lang_code": language,
                "pos": "noun",
                "sounds": [{"ipa": f"[{ipa}]"}],
                "senses": [{"glosses": ["fixture"]}],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    artifact, _ = build_dictionary(
        language, source, output=tmp_path / f"{language}.sqlite3", no_frequency=True
    )

    record = replace(
        load_config().asset("de-de:crane"),
        id=f"{language}:fixture",
        language=language,
        source_provider="lexhint",
        source_format="lexhint-dictionary",
        transform="lexhint-pronunciation-lowercase-v1",
        transform_inputs={
            "lexhint_language": language,
            "lexhint_variant": "dictionary",
            "lexhint_source_variant": "native",
            "lexhint_schema_version": "10",
            "include_neutral": True,
            "key_normalization": "nfc-lower",
            "lexhint_version": "0.4.8",
        },
    )
    result = apply(record, artifact, tmp_path / f"{language}-output")
    asset = tmp_path / f"{language}.g2lex"
    g2lex.pack_file(result.input_path, asset, input_format=result.input_format, source_id="fixture")

    with g2lex.open(asset) as lexicon:
        assert lexicon.lookup(word.lower()) == ipa


def _build_ambiguity_artifact(
    tmp_path: Path, name: str, rows: list[dict[str, object]], *, language: str = "en"
) -> Path:
    source = tmp_path / f"{name}.jsonl"
    source.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    artifact, _ = build_dictionary(
        language, source, output=tmp_path / f"{name}.sqlite3", no_frequency=True
    )
    return artifact


def _ambiguity_entry(
    ipa: str, gloss: str, *, word: str = "read", language: str = "en"
) -> dict[str, object]:
    return {
        "word": word,
        "lang_code": language,
        "pos": "noun",
        "sounds": [{"ipa": f"[{ipa}]"}],
        "senses": [{"glosses": [gloss]}],
    }


def test_discovery_builds_rules_for_the_shared_binder_and_writes_a_report_sidecar(tmp_path: Path) -> None:
    from pronresolve import load_index

    rows = [_ambiguity_entry("riːd", "a reading"), _ambiguity_entry("rɛd", "a past tense")]
    artifact = _build_ambiguity_artifact(tmp_path, "forward", rows)
    reversed_artifact = _build_ambiguity_artifact(tmp_path, "reversed", list(reversed(rows)))
    record = _record("en_US")

    result = apply(record, artifact, tmp_path / "forward-output")
    reversed_result = apply(record, reversed_artifact, tmp_path / "reversed-output")
    assert result is not None and reversed_result is not None
    assert result.resolver_index_path is not None
    assert result.report_path is not None
    index = load_index(result.resolver_index_path)
    reversed_index = load_index(reversed_result.resolver_index_path)
    report = json.loads(result.report_path.read_text(encoding="utf-8"))
    values = json.loads(result.input_path.read_text(encoding="utf-8"))

    assert index.to_dict() == reversed_index.to_dict()
    assert len(index.profiles) == 2
    assert report["ambiguity_discovery"]["entries_scanned"] == 2
    assert report["ambiguity_discovery"]["ambiguous_keys"] == 1
    assert report["ambiguity_discovery"]["resolvable_keys"] == 1
    assert report["ambiguity_discovery"]["unlinked_ambiguity_keys"] == 0
    assert result.metadata["transform_inputs"]["pronresolve_version"]
    assert (
        result.metadata["transform_inputs"]["pronresolve_index_schema_version"]
        == index.schema_version
    )
    from g2lex_data.pronresolve_binding import bind_shared_rules

    assert set(values["read"]) == {profile.anchor_ipa for profile in index.profiles}
    bound = bind_shared_rules(values, index, phoneme_encoding=record.phoneme_encoding)
    assert bound.report.as_dict()["status_counts"]["bound"] == 2
    for profile in index.profiles:
        assert bound.entries["read"][f"READING:{profile.reading_id}"] == profile.anchor_ipa


def test_same_ipa_entries_do_not_create_profiles(tmp_path: Path) -> None:
    artifact = _build_ambiguity_artifact(
        tmp_path,
        "same-ipa",
        [_ambiguity_entry("riːd", "first sense"), _ambiguity_entry("riːd", "second sense")],
    )
    result = apply(_record("en_US"), artifact, tmp_path / "same-ipa-output")
    assert result is not None
    assert result.resolver_index_path is None
    assert result.resolver_index_metadata is None
    assert result.resolution_capability is not None
    assert result.resolution_capability.to_dict() == {
        "status": "unnecessary",
        "reason": "no_resolvable_same_pos_ambiguities",
    }
    assert not tuple((tmp_path / "same-ipa-output").glob("*.pronresolve.json"))
    report = json.loads(result.report_path.read_text(encoding="utf-8"))

    assert report["runtime_profile_count"] == 0
    assert report["runtime_cue_count"] == 0
    assert report["ambiguity_discovery"]["ambiguous_keys"] == 0
    assert report["ambiguity_discovery"]["non_ambiguous_keys"] == 1
    assert not any(
        selector.startswith("READING:")
        for value in json.loads(result.input_path.read_text(encoding="utf-8")).values()
        if isinstance(value, dict)
        for selector in value
    )

def test_multi_ipa_source_entry_is_reported_unlinked_without_selectors(tmp_path: Path) -> None:
    row = _ambiguity_entry("riːd", "one entry with multiple IPA")
    row["sounds"] = [{"ipa": "[riːd]"}, {"ipa": "[rɛd]"}]
    artifact = _build_ambiguity_artifact(tmp_path, "unlinked", [row])
    output = tmp_path / "unlinked-output"
    result = apply(_record("en_US"), artifact, output)
    assert result is not None
    assert result.resolver_index_path is None
    assert result.resolution_capability is not None
    assert result.resolution_capability.status == "unnecessary"
    report = json.loads(result.report_path.read_text(encoding="utf-8"))
    values = json.loads(result.input_path.read_text(encoding="utf-8"))["read"]

    assert report["runtime_profile_count"] == 0
    assert report["ambiguity_discovery"]["ambiguous_keys"] == 1
    assert report["ambiguity_discovery"]["unlinked_ambiguity_keys"] == 1
    assert report["ambiguity_discovery"]["unlinked_keys"] == ["read/NOUN"]
    assert not tuple(output.glob("*.pronresolve.json"))
    assert not isinstance(values, dict) or not any(
        selector.startswith("READING:") for selector in values
    )


def test_other_locale_pronunciations_do_not_become_readings(tmp_path: Path) -> None:
    row = _ambiguity_entry("ˈlɪv", "locale-specific word")
    row["word"] = "live"
    row["sounds"] = [
        {"ipa": "[ˈlɪv]", "tags": ["US"]},
        {"ipa": "[ˈlaɪv]", "tags": ["GB"]},
    ]
    artifact = _build_ambiguity_artifact(tmp_path, "locale-filter", [row])
    output = tmp_path / "locale-output"
    result = apply(_record("en_US"), artifact, output)
    assert result is not None
    assert result.resolver_index_path is None
    assert result.resolution_capability is not None
    assert result.resolution_capability.status == "unnecessary"
    values = json.loads(result.input_path.read_text(encoding="utf-8"))["live"]

    assert not tuple(output.glob("*.pronresolve.json"))
    assert values == "ˈlɪv"



def test_example_only_token_is_excluded_from_policy_b_runtime_index(tmp_path: Path) -> None:
    from pronresolve import load_index

    example_token = "exampleonlytokenzz"
    rows = []
    for ipa, gloss in (("riːd", "a text interpretation"), ("rɛd", "the past form")):
        row = _ambiguity_entry(ipa, gloss)
        row["senses"] = [
            {"glosses": [gloss], "examples": [{"text": f"A {example_token} appears here."}]}
        ]
        rows.append(row)
    artifact = _build_ambiguity_artifact(tmp_path, "example-only", rows)
    result = apply(_record("en_US"), artifact, tmp_path / "example-only-output")

    assert result is not None and result.resolver_index_path is not None
    index = load_index(result.resolver_index_path)
    assert result.resolution_capability is not None
    assert result.resolution_capability.status == "available"
    assert index.profiles
    assert all(example_token not in {cue.token for cue in profile.cues} for profile in index.profiles)
    assert example_token not in result.resolver_index_path.read_text(encoding="utf-8")
    assert result.metadata["transform_inputs"]["pronresolve_index_schema_version"] == 3



def test_german_unsupported_ipa_comparison_remains_unresolved(tmp_path: Path) -> None:
    rows = [
        _ambiguity_entry(ipa, f"sense {index}", word="ag", language="de")
        for index, ipa in enumerate(("aːˈɡeː", "aˑˈɡeː"))
    ]
    artifact = _build_ambiguity_artifact(tmp_path, "german-half-long", rows, language="de")
    record = load_config().asset("de-de:lexhint-native")

    result = apply(record, artifact, tmp_path / "german-half-long-output")

    assert result is not None and result.report_path is not None
    report = json.loads(result.report_path.read_text(encoding="utf-8"))["ambiguity_discovery"]
    assert report["equivalence_errors"] == 1
    assert report["equivalence_unsafe_keys"] == 1
    assert report["equivalent_pronunciation_keys"] == 0


def test_german_phonodist_policy_preserves_prefix_stress_ambiguities(tmp_path: Path) -> None:
    from pronresolve import load_index

    pairs = {
        "umfahren": ("ʊmˈfaːʁən", "ˈʊmˌfaːʁən"),
        "übersetzen": ("ˈyːbɐˌzɛt͡sn̩", "ˌyːbɐˈzɛt͡sn̩"),
        "durchfahren": ("ˈdʊʁçˌfaːʁən", "ˌdʊʁçˈfaːʁən"),
        "unterstellen": ("ˈʊntɐˌʃtɛlən", "ˌʊntɐˈʃtɛlən"),
        "umschreiben": ("ʊmˈʃʁaɪ̯bn̩", "ˈʊmˌʃʁaɪ̯bn̩"),
    }
    rows = [
        _ambiguity_entry(ipa, f"sense {index}", word=word, language="de")
        for word, ipas in pairs.items()
        for index, ipa in enumerate(ipas)
    ]
    artifact = _build_ambiguity_artifact(tmp_path, "german-prefix", rows, language="de")
    reversed_artifact = _build_ambiguity_artifact(
        tmp_path, "german-prefix-reversed", list(reversed(rows)), language="de"
    )
    record = load_config().asset("de-de:lexhint-native")
    assert record.transform_inputs is not None
    assert record.transform_inputs["pronunciation_equivalence"] == "phonodist"
    assert record.transform_inputs["stress_policy"] == "all"
    assert record.transform_inputs["strict_equivalence"] is False

    result = apply(record, artifact, tmp_path / "german-output")
    reversed_result = apply(record, reversed_artifact, tmp_path / "german-reversed-output")
    assert result is not None and reversed_result is not None
    assert result.report_path is not None and reversed_result.report_path is not None
    assert result.resolver_index_path is not None
    assert reversed_result.resolver_index_path is not None
    index = load_index(result.resolver_index_path)
    reversed_index = load_index(reversed_result.resolver_index_path)
    assert result.resolver_index_path.read_bytes() == reversed_result.resolver_index_path.read_bytes()
    report = json.loads(result.report_path.read_text(encoding="utf-8"))
    reversed_report = json.loads(reversed_result.report_path.read_text(encoding="utf-8"))
    discovery_report = report["ambiguity_discovery"]

    assert index.to_dict() == reversed_index.to_dict()
    assert discovery_report == reversed_report["ambiguity_discovery"]
    assert discovery_report["equivalence_errors"] == 0
    assert discovery_report["equivalent_pronunciation_keys"] == 0
    assert discovery_report["equivalence_comparisons"] == len(pairs)
    assert discovery_report["resolvable_keys"] == len(pairs)
    assert {profile.word for profile in index.profiles} == set(pairs)
    assert len(index.profiles) == 2 * len(pairs)
    assert result.metadata["transform_inputs"]["pronunciation_equivalence"] == "phonodist"
    assert result.metadata["transform_inputs"]["stress_policy"] == "all"
    values = json.loads(result.input_path.read_text(encoding="utf-8"))
    from pronresolve import PhonodistEquivalence

    from g2lex_data.pronresolve_binding import bind_shared_rules

    bound = bind_shared_rules(
        values,
        index,
        phoneme_encoding=record.phoneme_encoding,
        equivalence_policy=PhonodistEquivalence(language="de", stress_policy="all"),
    )
    assert bound.report.as_dict()["status_counts"]["bound"] == len(index.profiles)
    for profile in index.profiles:
        assert bound.entries[profile.word][f"READING:{profile.reading_id}"] == profile.anchor_ipa
