from __future__ import annotations

import importlib.metadata
import json
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, Literal

import g2lex
from lexhint import Lexicon

from ..canonical import canonical_generator_metadata
from ..common import ROOT, sha256_file
from ..config import AssetConfig, load_config
from ..espeak import EspeakBackend, EspeakIdentity
from . import TransformResult, TransformSidecar
from .common import SELECTOR_ORDER, normalize_key, normalize_pos, ordered_selectors, plain_value
from .kokoro_legacy import transform_kokoro_legacy

TRANSFORM_VERSION = "en-us-gold-lexhint-expansion-v1"
_LOSSY_SYMBOLS = frozenset("ːɫɻʍɒɐrʰʷʲ˞ⁿˠˤˀ⁽⁾")
_TIE_MARKS = frozenset("͜͡")


def _generator_runtime_record(identity: EspeakIdentity) -> dict[str, object]:
    return {
        "version": identity.version,
        "source_revision": identity.git_revision,
        "library_sha256": identity.library_sha256,
        "data_sha256": identity.data_sha256,
        "runtime_identity": identity.to_dict(),
        "stable_identity": identity.stable_dict(),
        "stable_identity_sha256": identity.stable_fingerprint,
        "execution_diagnostics": identity.execution_diagnostics_dict(),
    }


def _review_statuses(
    inputs: Mapping[str, object],
    runtime_policy: Literal["canonical", "candidate"],
) -> tuple[str, str, dict[str, str]]:
    quality_status = inputs.get("quality_review_status", "sample_review_pending")
    license_status = inputs.get(
        "license_review_status", "upstream_review_required_before_publication"
    )
    if not isinstance(quality_status, str) or not quality_status.strip():
        raise ValueError("quality_review_status must be a non-empty string")
    if not isinstance(license_status, str) or not license_status.strip():
        raise ValueError("license_review_status must be a non-empty string")

    configured = {
        "quality_status": quality_status.strip(),
        "license_status": license_status.strip(),
    }
    if runtime_policy == "candidate":
        return (
            "candidate_quality_review_required",
            "candidate_license_review_required_before_publication",
            configured,
        )
    return configured["quality_status"], configured["license_status"], configured


def convert_ipa_to_kokoro(ipa: str) -> str:
    """Convert supported US English IPA without accepting known lossy codec rewrites."""
    from kokorog2p.en.phoneme_codec import ipa_to_kokoro

    value = unicodedata.normalize("NFC", ipa).strip()
    if len(value) >= 2 and (
        (value[0] == "[" and value[-1] == "]") or (value[0] == "/" and value[-1] == "/")
    ):
        value = value[1:-1].strip()
    if not value:
        raise ValueError("IPA value is empty")

    unsupported = {char for char in value if char in _LOSSY_SYMBOLS}
    preflight = value
    for diphthong in ("eɪ", "aɪ", "aʊ", "oʊ"):
        preflight = preflight.replace(diphthong, "")
    if "əʊ" in preflight:
        unsupported.add("əʊ")
    unsupported.update(char for char in preflight if char in "aeo")
    unsupported.update(
        char for char in value if unicodedata.combining(char) and char not in _TIE_MARKS
    )
    tie_safe = value.replace("t͡ʃ", "").replace("d͡ʒ", "").replace("t͜ʃ", "").replace("d͜ʒ", "")
    unsupported.update(char for char in tie_safe if char in _TIE_MARKS)
    if any(char.isspace() for char in value):
        unsupported.add("<whitespace>")
    if unsupported:
        symbols = "".join(sorted(unsupported))
        raise ValueError(f"IPA contains symbols the pinned codec would lose or alter: {symbols}")

    converted = ipa_to_kokoro(value, british=False)
    if not converted:
        raise ValueError("codec produced an empty Kokoro pronunciation")
    return converted


def _has_pronunciation(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, Mapping):
        return any(_has_pronunciation(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_pronunciation(item) for item in value)
    return False



def _pronunciation_count(value: object) -> int:
    if isinstance(value, str):
        return int(bool(value.strip()))
    if isinstance(value, Mapping):
        return sum(_pronunciation_count(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return sum(_pronunciation_count(item) for item in value)
    return 0



def _flatten_value(
    value: object, selector: str = "DEFAULT"
) -> list[tuple[str, str | None, str | None]]:
    if isinstance(value, str) and value.strip():
        return [(selector, value, None)]
    if isinstance(value, str):
        return [(selector, None, "empty_pronunciation")]
    if isinstance(value, Mapping):
        return [
            flattened
            for child_selector, child_value in value.items()
            for flattened in _flatten_value(child_value, str(child_selector))
        ]
    if isinstance(value, (list, tuple)):
        return [flattened for child in value for flattened in _flatten_value(child, selector)]
    if value is None:
        return [(selector, None, "explicit_null")]
    return [(selector, None, "unsupported_value_type")]


def _merge_output_record(
    records: dict[str, dict[str, object]],
    pronunciation: str,
    asset_key: str,
    selector: str,
    references: list[dict[str, object]],
) -> None:
    record = records.setdefault(
        pronunciation,
        {"kokoro_v1": pronunciation, "asset_variants": [], "source_references": []},
    )
    variant = {"asset_key": asset_key, "selectors": [selector]}
    variants = record["asset_variants"]
    if variant not in variants:
        variants.append(variant)
    sources = record["source_references"]
    for reference in references:
        if reference not in sources:
            sources.append(reference)
    record["provenance_status"] = (
        "traced"
        if any(
            reference.get("source_key") is not None
            or reference.get("source_entry_index") is not None
            for reference in sources
        )
        else "unknown"
    )


def _prepare_legacy_sources(legacy_sources: list[dict[str, Any]]) -> None:
    for source in legacy_sources:
        if "_entries_by_normalized" in source:
            continue
        raw_entries: dict[str, list[tuple[str, object]]] = {}
        for raw_key, raw_value in source["entries"].items():
            raw_entries.setdefault(normalize_key(str(raw_key)), []).append((raw_key, raw_value))
        source["_entries_by_normalized"] = raw_entries


def build_legacy_provenance(
    baseline: Mapping[str, object],
    legacy_sources: list[dict[str, Any]],
    *,
    target_keys: set[str] | None = None,
) -> dict[str, dict[str, object]]:
    """Trace effective legacy outputs to gold/silver source entries and aliases."""
    _prepare_legacy_sources(legacy_sources)
    result: dict[str, dict[str, object]] = {}
    for asset_key, value in baseline.items():
        normalized_key = normalize_key(asset_key)
        if target_keys is not None and normalized_key not in target_keys:
            continue
        key_report = result.setdefault(
            normalized_key,
            {
                "output_pronunciations": {},
                "unknown_outputs": [],
                "legacy_source_candidates": [],
            },
        )
        candidates: list[dict[str, Any]] = []
        winner_selected = False
        for source in legacy_sources:
            aliases = source["aliases"]
            if asset_key not in aliases:
                continue
            source_value = aliases[asset_key]
            selected = not winner_selected
            winner_selected = winner_selected or selected
            source_phonemes = _flatten_value(source_value)
            raw_keys = [
                raw_key
                for raw_key, raw_value in source["_entries_by_normalized"].get(normalized_key, [])
                if raw_value == source_value
            ]
            source_references: list[dict[str, object]] = []
            if not raw_keys:
                raw_keys = [None]
            for raw_key in raw_keys:
                for selector, pronunciation, unknown_reason in source_phonemes:
                    source_references.append(
                        {
                            "source_id": source["source_id"],
                            "source_role": source["source_role"],
                            "source_path": source["source_path"],
                            "source_sha256": source["source_sha256"],
                            "source_key": raw_key,
                            "asset_key": asset_key,
                            "case_alias": raw_key is not None and raw_key != asset_key,
                            "source_selector": selector,
                            "source_pronunciation": pronunciation,
                            "source_selection": "selected" if selected else "shadowed",
                            "unknown_reason": unknown_reason,
                        }
                    )
            candidate = {
                "source_id": source["source_id"],
                "source_role": source["source_role"],
                "source_path": source["source_path"],
                "source_sha256": source["source_sha256"],
                "source_keys": raw_keys,
                "selected": selected,
                "source_pronunciations": [
                    {"selector": selector, "kokoro_v1": pronunciation, "unknown_reason": reason}
                    for selector, pronunciation, reason in source_phonemes
                ],
                "source_references": source_references,
                "source_value": source_value,
            }
            candidates.append(candidate)
            key_report["legacy_source_candidates"].append(
                {field: item for field, item in candidate.items() if field != "source_value"}
            )

        for selector, pronunciation, unknown_reason in _flatten_value(value):
            references = [
                reference
                for candidate in candidates
                if candidate["source_value"] == value
                for reference in candidate["source_references"]
                if reference["source_selector"] == selector
                and reference["source_pronunciation"] == pronunciation
            ]
            if pronunciation is None:
                key_report["unknown_outputs"].append(
                    {
                        "asset_key": asset_key,
                        "selectors": [selector],
                        "reason": unknown_reason or "explicit_unknown",
                        "source_references": references,
                    }
                )
            else:
                _merge_output_record(
                    key_report["output_pronunciations"],
                    pronunciation,
                    asset_key,
                    selector,
                    references,
                )
    for key_report in result.values():
        key_report["output_pronunciations"] = list(key_report["output_pronunciations"].values())
    return result



def _load_legacy_sources(record: AssetConfig) -> list[dict[str, Any]]:
    inputs = record.transform_inputs or {}
    sources = [
        {
            "source_id": record.source_id,
            "source_role": "gold",
            "source_path": record.source,
            "source_sha256": record.source_sha256,
            "path": record.source_path,
        }
    ]
    secondary_source = inputs.get("secondary_source")
    if isinstance(secondary_source, str):
        sources.append(
            {
                "source_id": inputs["secondary_source_id"],
                "source_role": "silver",
                "source_path": secondary_source,
                "source_sha256": inputs["secondary_sha256"],
                "path": ROOT / secondary_source,
            }
        )

    loaded = []
    for source in sources:
        parsed = g2lex.read_typed_lexicon(
            source["path"],
            format="kokoro-json",
            source_id=str(source["source_id"]),
            allow_tagged=True,
            allow_lists=True,
        )
        loaded.append(
            {
                **{key: source[key] for key in ("source_id", "source_role", "source_path", "source_sha256")},
                "entries": parsed.entries,
                "aliases": g2lex.CaseAliasMapping(parsed.entries),
            }
        )
    return loaded



def _untraced_existing_provenance(
    entries: list[tuple[str, object]],
) -> dict[str, object]:
    outputs: dict[str, dict[str, object]] = {}
    unknown: list[dict[str, object]] = []
    for asset_key, value in entries:
        flattened = _flatten_value(value)
        for selector, pronunciation, reason in flattened:
            if pronunciation is None:
                unknown.append(
                    {
                        "asset_key": asset_key,
                        "selectors": [selector],
                        "reason": reason or "unknown_value",
                        "source_references": [],
                    }
                )
            else:
                _merge_output_record(outputs, pronunciation, asset_key, selector, [])
        if not flattened:
            unknown.append(
                {
                    "asset_key": asset_key,
                    "selectors": ["DEFAULT"],
                    "reason": "empty_existing_value",
                    "source_references": [],
                }
            )
    return {
        "output_pronunciations": list(outputs.values()),
        "unknown_outputs": unknown,
        "legacy_source_candidates": [],
    }


def _partial_ipa(item: Mapping[str, object]) -> bool:
    ipa = str(item["normalized_ipa"]).strip()
    return ipa.startswith("-") or ipa.endswith("-")


def _selected_evidence(row: Mapping[str, Any]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_pos: dict[str, list[dict[str, object]]] = {}
    partial: list[dict[str, object]] = []
    for raw in row["pronunciations"]:
        category = raw["evidence_category"]
        if category not in {"us_tagged_ipa", "neutral_ipa"}:
            continue
        if _partial_ipa(raw):
            partial.append(raw)
            continue
        pos = normalize_pos(str(raw["pos"]))
        by_pos.setdefault(pos, []).append(raw)

    selected: list[dict[str, object]] = []
    for values in by_pos.values():
        us = [item for item in values if item["evidence_category"] == "us_tagged_ipa"]
        selected.extend(us or [item for item in values if item["evidence_category"] == "neutral_ipa"])
    return selected, partial


def _source_reference(item: Mapping[str, object]) -> dict[str, object]:
    return {
        "source_entry_index": item["source_entry_index"],
        "literal_key": item["literal_key"],
        "pos": item["pos"],
        "original_ipa": item["original_ipa"],
        "normalized_ipa": item["normalized_ipa"],
        "tags": item["tags"],
        "evidence_category": item["evidence_category"],
    }


def _convert_selected(
    key: str,
    selected: list[dict[str, object]],
    codec: Callable[[str], str],
) -> tuple[object, list[dict[str, object]], tuple[str, ...], list[dict[str, object]]]:
    by_pos: dict[str, list[str]] = {}
    converted_records: list[tuple[str, str, dict[str, object]]] = []
    failed_records: list[tuple[str, dict[str, object]]] = []
    for item in selected:
        ipa = str(item["normalized_ipa"])
        try:
            output = codec(ipa)
        except ValueError as exc:
            failed_records.append((str(exc), item))
            continue
        pos = normalize_pos(str(item["pos"]))
        values = by_pos.setdefault(pos, [])
        if output not in values:
            values.append(output)
        converted_records.append((pos, output, item))
    if not converted_records:
        reasons = "; ".join(dict.fromkeys(reason for reason, _ in failed_records))
        raise ValueError(reasons)

    sequences = tuple(tuple(values) for values in by_pos.values())
    unknown_pos = set(by_pos) - set(SELECTOR_ORDER)
    if len(set(sequences)) == 1:
        value: object = plain_value(list(sequences[0]))
    else:
        if unknown_pos:
            names = ", ".join(sorted(unknown_pos))
            raise ValueError(f"different pronunciations use unsupported POS selectors: {names}")
        defaults: list[str] = []
        for pos, output, item in converted_records:
            if item["literal_key"] == key and output not in defaults:
                defaults.append(output)
        if not defaults:
            for _, output, _ in converted_records:
                if output not in defaults:
                    defaults.append(output)
        selectors: dict[str, object] = {"DEFAULT": plain_value(defaults)}
        selectors.update({pos: plain_value(values) for pos, values in by_pos.items()})
        value = ordered_selectors(selectors)

    output_records: dict[str, dict[str, object]] = {}
    for pos, output, item in converted_records:
        output_selectors = [
            selector
            for selector, pronunciation, _ in _flatten_value(value)
            if pronunciation == output
        ]
        record = output_records.setdefault(
            output,
            {"kokoro_v1": output, "asset_variants": [], "source_references": []},
        )
        variant = {"asset_key": key, "selectors": output_selectors}
        if variant not in record["asset_variants"]:
            record["asset_variants"].append(variant)
        reference = _source_reference(item)
        reference["normalized_pos"] = pos
        reference["output_selectors"] = output_selectors
        if reference not in record["source_references"]:
            record["source_references"].append(reference)
        record["provenance_status"] = "traced"

    categories = tuple(dict.fromkeys(str(item["evidence_category"]) for _, _, item in converted_records))
    failures = [
        {"reason": reason, "source_reference": _source_reference(item)}
        for reason, item in failed_records
    ]
    return value, list(output_records.values()), categories, failures


def expand_inventory(
    existing: Mapping[str, object],
    dispositions: Iterable[dict[str, object]],
    *,
    generate_ipa: Callable[[str], str],
    codec: Callable[[str], str] = convert_ipa_to_kokoro,
    existing_provenance: Callable[[str, list[tuple[str, object]]], dict[str, object]] | None = None,
    generation_review_exclusions: Mapping[str, str] | None = None,
) -> tuple[dict[str, object], Iterable[dict[str, object]]]:
    """Preserve the baseline and add supported source IPA or labeled generator output."""
    generation_review_exclusions = generation_review_exclusions or {}
    expanded = dict(existing)
    existing_keys = {normalize_key(key) for key in existing}
    existing_by_normalized: dict[str, list[tuple[str, object]]] = {}
    for existing_key, value in existing.items():
        existing_by_normalized.setdefault(normalize_key(existing_key), []).append((existing_key, value))
    legacy_only_candidates = set(existing_by_normalized)

    def finalized() -> Iterable[dict[str, object]]:
        for row in dispositions:
            key = str(row["normalized_key"])
            legacy_only_candidates.discard(key)
            if key in existing_keys:
                row["final_disposition"] = "existing"
                existing_entries = existing_by_normalized[key]
                legacy = (
                    existing_provenance(key, existing_entries)
                    if existing_provenance is not None
                    else None
                )
                if legacy is None:
                    legacy = _untraced_existing_provenance(existing_entries)
                output_pronunciations = legacy["output_pronunciations"]
                row["output_pronunciations"] = output_pronunciations
                row["unknown_outputs"] = legacy["unknown_outputs"]
                row["legacy_source_candidates"] = legacy["legacy_source_candidates"]
                row["output_has_pronunciation"] = any(
                    _has_pronunciation(value) for _, value in existing_entries
                )
                row["output_pronunciation_count"] = len(output_pronunciations)
                yield row
                continue

            selected, partial = _selected_evidence(row)
            if partial:
                row["excluded_partial_pronunciations"] = [
                    _source_reference(item) for item in partial
                ]
            conversion_error: str | None = None
            if selected:
                try:
                    value, output_records, categories, failures = _convert_selected(key, selected, codec)
                except ValueError as exc:
                    conversion_error = str(exc)
                    row["conversion_failure"] = {
                        "reason": conversion_error,
                        "source_references": [_source_reference(item) for item in selected],
                    }
                else:
                    expanded[key] = value
                    row["selected_source_categories"] = list(categories)
                    row["output_pronunciations"] = output_records
                    row["unknown_outputs"] = []
                    if failures:
                        row["conversion_failures"] = failures
                        row["unknown_outputs"] = [
                            {
                                "asset_key": key,
                                "selectors": ["DEFAULT"],
                                "reason": "source_conversion_failure",
                                "failure": failure["reason"],
                                "source_references": [failure["source_reference"]],
                            }
                            for failure in failures
                        ]
                    if categories == ("us_tagged_ipa",):
                        row["final_disposition"] = "added_us_tagged_ipa"
                    elif categories == ("neutral_ipa",):
                        row["final_disposition"] = "added_neutral_ipa"
                    else:
                        row["final_disposition"] = "added_mixed_us_neutral_ipa"
                    row["output_has_pronunciation"] = True
                    row["output_pronunciation_count"] = len(output_records)
                    yield row
                    continue

            literal_keys = row["literal_keys"]
            generator_key = key if key in literal_keys else str(literal_keys[0])
            row["generation_trigger"] = (
                "conversion_failure" if conversion_error is not None else "no_eligible_source_ipa"
            )
            try:
                generated_ipa = generate_ipa(generator_key)
            except (OSError, RuntimeError, ValueError) as exc:
                row["final_disposition"] = "unresolved_generation_failure"
                row["generation_failure"] = str(exc)
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generation_failure",
                        "failure": str(exc),
                        "source_references": [],
                    }
                ]
                yield row
                continue

            generation_reference = {
                "source": "eSpeak-NG",
                "input_key": generator_key,
                "original_ipa": generated_ipa,
                "review_status": "unreviewed",
                "uncertainty": "generated_not_attested",
            }
            review_exclusion = generation_review_exclusions.get(key)
            if review_exclusion is not None:
                row["final_disposition"] = "unresolved_generation_review_required"
                row["generation"] = {
                    "input_key": generator_key,
                    "original_ipa": generated_ipa,
                    "generator": "eSpeak-NG",
                    "review_status": "blocked_pending_review",
                    "uncertainty": "generated_not_attested",
                    "review_exclusion_reason": review_exclusion,
                }
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generation_review_required",
                        "failure": review_exclusion,
                        "source_references": [generation_reference],
                    }
                ]
                yield row
                continue
            try:
                generated = codec(generated_ipa)
            except ValueError as exc:
                row["final_disposition"] = "unresolved_generated_conversion_failure"
                row["generated_conversion_failure"] = str(exc)
                row["generation"] = {
                    "input_key": generator_key,
                    "original_ipa": generated_ipa,
                    "generator": "eSpeak-NG",
                    "review_status": "unreviewed",
                    "uncertainty": "generated_not_attested",
                    "conversion_failure": str(exc),
                }
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generated_conversion_failure",
                        "failure": str(exc),
                        "source_references": [generation_reference],
                    }
                ]
                yield row
                continue
            expanded[key] = generated
            row["final_disposition"] = "added_generated"
            row["generation"] = {
                "input_key": generator_key,
                "original_ipa": generated_ipa,
                "kokoro_v1": generated,
                "generator": "eSpeak-NG",
                "review_status": "unreviewed",
                "uncertainty": "generated_not_attested",
            }
            row["output_pronunciations"] = [
                {
                    "kokoro_v1": generated,
                    "asset_variants": [{"asset_key": key, "selectors": ["DEFAULT"]}],
                    "source_references": [
                        {
                            "source": "eSpeak-NG",
                            "input_key": generator_key,
                            "original_ipa": generated_ipa,
                            "review_status": "unreviewed",
                            "uncertainty": "generated_not_attested",
                        }
                    ],
                    "provenance_status": "generated_unreviewed",
                }
            ]
            row["unknown_outputs"] = []
            row["output_has_pronunciation"] = True
            row["output_pronunciation_count"] = 1
            yield row

        for key in sorted(legacy_only_candidates):
            existing_entries = existing_by_normalized[key]
            legacy = (
                existing_provenance(key, existing_entries)
                if existing_provenance is not None
                else None
            )
            if legacy is None:
                legacy = _untraced_existing_provenance(existing_entries)
            output_pronunciations = legacy["output_pronunciations"]
            yield {
                "record_type": "legacy_only",
                "normalized_key": key,
                "literal_keys": [],
                "asset_keys": [asset_key for asset_key, _ in existing_entries],
                "source_entry_count": 0,
                "source_pronunciation_count": 0,
                "empty_ipa_count": 0,
                "source_evidence_categories": [],
                "pronunciations": [],
                "initial_disposition": "legacy_only",
                "final_disposition": "existing",
                "output_pronunciations": output_pronunciations,
                "unknown_outputs": legacy["unknown_outputs"],
                "legacy_source_candidates": legacy["legacy_source_candidates"],
                "output_has_pronunciation": any(
                    _has_pronunciation(value) for _, value in existing_entries
                ),
                "output_pronunciation_count": len(output_pronunciations),
                "inventory_membership": "legacy_only",
            }

    return expanded, finalized()


def _required_text(inputs: Mapping[str, object], name: str) -> str:
    value = inputs.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{TRANSFORM_VERSION} requires transform input {name}")
    return value.strip()


def _pinned_source_metadata(
    source: Path, inputs: Mapping[str, object], source_metadata: Mapping[str, object] | None
) -> dict[str, object]:
    expected_version = _required_text(inputs, "lexhint_dataset_version")
    expected_hash = _required_text(inputs, "lexhint_artifact_sha256")
    expected_size = int(inputs["lexhint_artifact_size"])
    resolved = dict(source_metadata or {})
    actual_hash = resolved.get("sqlite_sha256")
    if not isinstance(actual_hash, str):
        actual_hash = sha256_file(source)
    if actual_hash != expected_hash:
        raise ValueError(f"pinned LexHint SQLite SHA-256 mismatch: expected {expected_hash}, got {actual_hash}")
    if source.stat().st_size != expected_size:
        raise ValueError("pinned LexHint SQLite size mismatch")
    if resolved and (
        str(resolved.get("dataset_version")) != expected_version
        or str(resolved.get("source_variant")) != _required_text(inputs, "lexhint_source_variant")
        or str(resolved.get("variant")) != _required_text(inputs, "lexhint_variant")
        or str(resolved.get("schema_version")) != _required_text(inputs, "lexhint_schema_version")
    ):
        raise ValueError("resolved LexHint source identity differs from pinned transform inputs")
    if importlib.metadata.version("lexhint") != _required_text(inputs, "lexhint_version"):
        raise ValueError("installed LexHint package version differs from pinned transform inputs")
    return {
        "language": _required_text(inputs, "lexhint_language"),
        "source_variant": _required_text(inputs, "lexhint_source_variant"),
        "variant": _required_text(inputs, "lexhint_variant"),
        "dataset_version": expected_version,
        "schema_version": _required_text(inputs, "lexhint_schema_version"),
        "sqlite_sha256": actual_hash,
        "sqlite_size": expected_size,
        "release_asset_sha256": inputs.get("lexhint_release_asset_sha256"),
        "lexhint_version": _required_text(inputs, "lexhint_version"),
    }


def _generator_record(inputs: Mapping[str, object]) -> dict[str, object]:
    return {
        "name": "eSpeak-NG",
        "version": _required_text(inputs, "espeak_expected_version"),
        "source_revision": _required_text(inputs, "espeak_git_revision"),
        "voice": _required_text(inputs, "espeak_voice"),
        "output_mode": "ipa",
        "library_sha256": _required_text(inputs, "espeak_library_sha256"),
        "data_sha256": _required_text(inputs, "espeak_data_sha256"),
    }


def transform_en_us_gold_expansion(
    record: AssetConfig,
    source: Path,
    temp_dir: Path,
    *,
    source_metadata: Mapping[str, object] | None = None,
    runtime_policy: Literal["canonical", "candidate"] = "canonical",
) -> TransformResult:
    if runtime_policy not in {"canonical", "candidate"}:
        raise ValueError(f"unsupported eSpeak runtime policy: {runtime_policy}")
    if runtime_policy == "candidate" and record.id != "en-us:gold-expanded":
        raise ValueError("noncanonical eSpeak candidates are limited to en-us:gold-expanded")
    from ..lexhint_inventory import iter_inventory_dispositions, write_inventory_dispositions
    inputs = record.transform_inputs or {}
    raw_generation_exclusions = inputs.get("generation_review_exclusions", {})
    if not isinstance(raw_generation_exclusions, dict) or any(
        not isinstance(key, str)
        or not key.strip()
        or not isinstance(reason, str)
        or not reason.strip()
        for key, reason in raw_generation_exclusions.items()
    ):
        raise ValueError("generation_review_exclusions must map non-empty keys to non-empty reasons")
    generation_review_exclusions = {
        normalize_key(key): reason.strip() for key, reason in raw_generation_exclusions.items()
    }
    resolved_source = _pinned_source_metadata(source, inputs, source_metadata)
    quality_status, license_status, configured_review_status = _review_statuses(
        inputs, runtime_policy
    )
    codec_version = _required_text(inputs, "kokorog2p_version")
    if importlib.metadata.version("kokorog2p") != codec_version:
        raise ValueError("installed KokoroG2P codec version differs from pinned transform inputs")
    codec_record = {
        "name": "KokoroG2P English IPA codec",
        "package_version": codec_version,
        "wheel_sha256": _required_text(inputs, "kokorog2p_wheel_sha256"),
        "method": "kokorog2p.en.phoneme_codec.ipa_to_kokoro",
        "british": False,
    }

    lexicon = Lexicon.from_path(source, language="en")
    expected_entries = int(inputs["lexhint_entry_count"])
    if int(lexicon.metadata["entry_count"]) != expected_entries:
        raise ValueError("pinned LexHint dictionary entry count mismatch")

    temp_dir.mkdir(parents=True, exist_ok=True)
    baseline_record = load_config().asset("en-us:gold")
    baseline_result = transform_kokoro_legacy(
        baseline_record,
        baseline_record.source_path,
        temp_dir / "baseline",
    )
    baseline = json.loads(baseline_result.input_path.read_text(encoding="utf-8"))
    existing_keys = {normalize_key(key) for key in baseline}
    legacy_sources = _load_legacy_sources(baseline_record)
    _prepare_legacy_sources(legacy_sources)

    def legacy_provenance_for_key(
        key: str, entries: list[tuple[str, object]]
    ) -> dict[str, object]:
        provenance = build_legacy_provenance(dict(entries), legacy_sources).get(key)
        return provenance if provenance is not None else _untraced_existing_provenance(entries)
    generated_count = 0
    backend: EspeakBackend | None = None

    def generate_ipa(word: str) -> str:
        assert backend is not None
        return backend.phonemize_ipa(word)

    report_path = temp_dir / f"{record.slug}.pronunciation-provenance.jsonl.gz"
    try:
        backend = EspeakBackend(
            git_revision=str(inputs["espeak_git_revision"]),
            expected_version=str(inputs["espeak_expected_version"]),
            expected_library_sha256=str(inputs["espeak_library_sha256"]),
            expected_data_sha256=str(inputs["espeak_data_sha256"]),
            noncanonical_candidate=runtime_policy == "candidate",
        )
        backend.set_voice(str(inputs["espeak_voice"]))
        expanded, final_rows = expand_inventory(
            baseline,
            iter_inventory_dispositions(lexicon.iter_entries(), existing_keys=existing_keys),
            generate_ipa=generate_ipa,
            generation_review_exclusions=generation_review_exclusions,
            existing_provenance=legacy_provenance_for_key,
        )
        summary = write_inventory_dispositions(
            final_rows,
            report_path,
            expected_source_entry_count=expected_entries,
        )
        generated_count = int(summary["final_disposition_counts"].get("added_generated", 0))
        output_path = temp_dir / f"{record.slug}.json"
        output_path.write_text(
            json.dumps(expanded, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        if backend is not None:
            generator_runtime = canonical_generator_metadata(
                _generator_runtime_record(backend.identity)
            )
        else:
            generator_runtime = None
    finally:
        if backend is not None:
            backend.close()

    report = {
        "runtime_policy": runtime_policy,
        "transform": TRANSFORM_VERSION,
        "source": resolved_source,
        "codec": codec_record,
        "generator": _generator_record(inputs),
        "generator_runtime": generator_runtime,
        "baseline": {
            "asset_id": "en-us:gold",
            "effective_key_count": len(baseline),
            "normalized_key_count": len(existing_keys),
        },
        "summary": summary,
        "generated_key_count": generated_count,
        "quality_status": quality_status,
        "license_status": license_status,
        "inventory_report": {
            "name": report_path.name,
            "sha256": sha256_file(report_path),
            "size": report_path.stat().st_size,
            "format": "jsonl+gzip",
            "binding_status": "unbound_transform_stream; build binds the packed asset hash",
        },
    }
    if runtime_policy == "candidate":
        report.update(
            {
                "artifact_class": "noncanonical-runtime-candidate",
                "candidate_for": record.id,
                "publication_authorized": False,
                "configured_review_status": configured_review_status,
            }
        )
    summary_path = temp_dir / f"{record.slug}.transform-report.json"
    summary_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return TransformResult(
        output_path,
        "json-map",
        {
            "transform": TRANSFORM_VERSION,
            "transform_inputs": dict(inputs),
            "source_metadata": resolved_source,
            "codec": codec_record,
            "generator": _generator_record(inputs),
            "generator_runtime": generator_runtime,
            "summary": summary,
            "inventory_report": report["inventory_report"],
            "quality_status": report["quality_status"],
            "license_status": report["license_status"],
            "transform_report_sha256": sha256_file(summary_path),
        },
        summary_path,
        sidecars=(
            TransformSidecar(
                kind="pronunciation-provenance",
                path=report_path,
                schema_version=1,
                record_count=int(summary["sidecar_record_count"]),
            ),
        ),
    )


__all__ = [
    "TRANSFORM_VERSION",
    "convert_ipa_to_kokoro",
    "expand_inventory",
    "transform_en_us_gold_expansion",
]
