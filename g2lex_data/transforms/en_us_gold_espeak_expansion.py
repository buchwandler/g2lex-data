from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import json
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Literal

import g2lex
from lexhint import Lexicon

from ..common import sha256_file
from ..config import AssetConfig, load_config
from ..espeak import EspeakBackend, EspeakIdentity
from . import TransformResult, TransformSidecar
from .common import normalize_key
from .en_us_gold_expansion import (
    _load_legacy_sources,
    _pinned_source_metadata,
    _required_text,
    _review_statuses,
    _untraced_existing_provenance,
    build_legacy_provenance,
)
from .kokoro_legacy import transform_kokoro_legacy

TRANSFORM_VERSION = "en-us-gold-espeak-expansion-v2"
CONVERTER_NAME = "kokorog2p.phonemes.from_espeak"
FRONTEND_PROFILE = "hexgrad-misaki-v1"


def _module_sha256(name: str) -> str:
    module = importlib.import_module(name)
    module_path = getattr(module, "__file__", None)
    if not isinstance(module_path, str):
        raise TypeError(f"cannot identify installed converter module {name}")
    return sha256_file(Path(module_path))


def _convert_espeak_ipa(ipa: str) -> tuple[str, str]:
    """Return the stored converter value and its final Misaki v1 realization."""
    from kokorog2p.en.phoneme_codec import MISAKI_V1
    from kokorog2p.en.realization import (
        finalize_english_phonemes,
        validate_final_english_phonemes,
    )
    from kokorog2p.phonemes import from_espeak, strip_espeak_language_markers

    if not isinstance(ipa, str):
        raise TypeError("eSpeak returned a non-text IPA value")
    value = unicodedata.normalize("NFC", ipa)
    if not value.strip():
        raise ValueError("eSpeak returned empty IPA")
    for char in value:
        category = unicodedata.category(char)
        if category in {"Cc", "Cs", "Co", "Cn"} or (
            category == "Cf" and char != "\u200d"
        ):
            raise ValueError(f"eSpeak IPA contains unsupported control U+{ord(char):04X}")

    without_language_markers = strip_espeak_language_markers(value)
    if "(" in without_language_markers or ")" in without_language_markers:
        raise ValueError("eSpeak IPA contains a malformed language marker")

    converted = from_espeak(value, british=False)
    if any(char.isspace() for char in converted):
        raise ValueError("KokoroG2P converter produced multi-token output")
    if not converted.strip():
        raise ValueError("KokoroG2P eSpeak converter produced empty output")
    model_facing = finalize_english_phonemes(converted, profile=MISAKI_V1)
    if not model_facing.strip():
        raise ValueError("KokoroG2P finalization produced empty output")
    if not validate_final_english_phonemes(model_facing, british=False):
        allowed = set("T")
        from kokorog2p.vocab import get_english_vocab

        allowed.update(get_english_vocab(british=False))
        unsupported = sorted(
            char for char in set(model_facing) if char not in allowed and not char.isspace()
        )
        symbols = "".join(unsupported)
        raise ValueError(f"KokoroG2P output contains unsupported model symbols: {symbols}")
    return converted, model_facing


def _same_typed_value(left: object, right: object) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _same_typed_value(left[key], right[key]) for key in left
        )
    if isinstance(left, (list, tuple)):
        return len(left) == len(right) and all(
            _same_typed_value(a, b) for a, b in zip(left, right)
        )
    return left == right


def _selected_spelling(normalized_key: str, literal_keys: object) -> str:
    if not isinstance(literal_keys, list) or not literal_keys:
        raise ValueError(f"LexHint key {normalized_key!r} has no literal spelling")
    if any(not isinstance(key, str) or not key for key in literal_keys):
        raise ValueError(f"LexHint key {normalized_key!r} has an invalid literal spelling")
    spellings = sorted(set(literal_keys))
    return normalized_key if normalized_key in spellings else spellings[0]


def expand_spelling_inventory(
    baseline: Mapping[str, object],
    dispositions: Iterable[dict[str, object]],
    *,
    generate_ipa: Callable[[str], str],
    generation_review_exclusions: Mapping[str, str] | None = None,
    converter: Callable[[str], tuple[str, str]] = _convert_espeak_ipa,
    existing_provenance: Callable[
        [str, list[tuple[str, object]]], dict[str, object]
    ]
    | None = None,
    accounting: dict[str, int] | None = None,
) -> tuple[dict[str, object], dict[str, object], Iterable[dict[str, object]]]:
    """Preserve the typed gold baseline and generate only absent LexHint spellings."""
    exclusions = generation_review_exclusions or {}
    combined = dict(baseline)
    generated: dict[str, object] = {}
    baseline_by_normalized: dict[str, list[tuple[str, object]]] = {}
    for key, value in baseline.items():
        baseline_by_normalized.setdefault(normalize_key(key), []).append((key, value))

    counts = accounting if accounting is not None else {}
    counts.update(
        {
            "inventory_normalized_key_count": 0,
            "inventory_literal_spelling_count": 0,
            "normalization_collision_count": 0,
            "baseline_overlap_key_count": 0,
            "eligible_new_key_count": 0,
            "generation_success_count": 0,
            "generation_failure_count": 0,
            "conversion_failure_count": 0,
            "review_exclusion_count": 0,
        }
    )

    def finalized() -> Iterable[dict[str, object]]:
        seen: set[str] = set()
        for row in dispositions:
            key = row.get("normalized_key")
            if not isinstance(key, str) or not key:
                raise ValueError("LexHint spelling row has an invalid normalized key")
            if key in seen:
                raise ValueError(f"duplicate normalized LexHint key: {key}")
            seen.add(key)
            literal_keys = row.get("literal_keys")
            input_spelling = _selected_spelling(key, literal_keys)
            counts["inventory_normalized_key_count"] += 1
            counts["inventory_literal_spelling_count"] += len(set(literal_keys))
            counts["normalization_collision_count"] += int(len(set(literal_keys)) > 1)
            row["input_spelling"] = input_spelling
            row["inventory_membership"] = "lexhint"
            row["source_pronunciation_count"] = 0
            row["empty_ipa_count"] = 0
            row["source_evidence_categories"] = []
            row["pronunciations"] = []

            baseline_entries = baseline_by_normalized.get(key)
            if baseline_entries is not None:
                counts["baseline_overlap_key_count"] += 1
                row["final_disposition"] = "baseline_preserved"
                provenance = (
                    existing_provenance(key, baseline_entries)
                    if existing_provenance is not None
                    else None
                )
                if provenance is None:
                    provenance = _untraced_existing_provenance(baseline_entries)
                outputs = provenance["output_pronunciations"]
                row["output_pronunciations"] = outputs
                row["unknown_outputs"] = provenance["unknown_outputs"]
                row["legacy_source_candidates"] = provenance["legacy_source_candidates"]
                row["output_has_pronunciation"] = any(
                    _has_pronunciation(value) for _, value in baseline_entries
                )
                row["output_pronunciation_count"] = len(outputs)
                yield row
                continue

            counts["eligible_new_key_count"] += 1
            exclusion = exclusions.get(key)
            if exclusion is not None:
                counts["review_exclusion_count"] += 1
                row["final_disposition"] = "unresolved_generation_review_required"
                row["generation"] = {
                    "input_spelling": input_spelling,
                    "generator": "eSpeak-NG",
                    "review_status": "blocked_pending_review",
                    "review_exclusion_reason": exclusion,
                }
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generation_review_required",
                        "failure": exclusion,
                        "source_references": [],
                    }
                ]
                yield row
                continue

            row["generation_trigger"] = "spelling_inventory_only"
            try:
                original_ipa = generate_ipa(input_spelling)
            except (OSError, RuntimeError, TypeError, ValueError) as exc:
                counts["generation_failure_count"] += 1
                failure = str(exc)
                row["final_disposition"] = "unresolved_generation_failure"
                row["generation_failure"] = failure
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generation_failure",
                        "failure": failure,
                        "source_references": [],
                    }
                ]
                yield row
                continue

            try:
                converted, model_facing = converter(original_ipa)
            except (TypeError, ValueError) as exc:
                counts["conversion_failure_count"] += 1
                failure = str(exc)
                conversion = {
                    "input_spelling": input_spelling,
                    "original_ipa": original_ipa,
                    "converter": CONVERTER_NAME,
                    "converter_profile": FRONTEND_PROFILE,
                    "conversion_failure": failure,
                    "review_status": "unreviewed",
                }
                row["final_disposition"] = "unresolved_generated_conversion_failure"
                row["generated_conversion_failure"] = failure
                row["generation"] = conversion
                row["output_has_pronunciation"] = False
                row["output_pronunciation_count"] = 0
                row["output_pronunciations"] = []
                row["unknown_outputs"] = [
                    {
                        "asset_key": key,
                        "selectors": ["DEFAULT"],
                        "reason": "generated_conversion_failure",
                        "failure": failure,
                        "source_references": [conversion],
                    }
                ]
                yield row
                continue

            counts["generation_success_count"] += 1
            combined[key] = converted
            generated[key] = converted
            conversion = {
                "input_spelling": input_spelling,
                "original_ipa": original_ipa,
                "converted_value": converted,
                "model_facing_value": model_facing,
                "converter": CONVERTER_NAME,
                "converter_profile": FRONTEND_PROFILE,
                "review_status": "unreviewed",
                "uncertainty": "generated_not_attested",
            }
            row["final_disposition"] = "added_generated"
            row["generation"] = conversion
            row["output_pronunciations"] = [
                {
                    "kokoro_v1": converted,
                    "asset_variants": [{"asset_key": key, "selectors": ["DEFAULT"]}],
                    "source_references": [conversion],
                    "provenance_status": "generated_unreviewed",
                }
            ]
            row["unknown_outputs"] = []
            row["output_has_pronunciation"] = True
            row["output_pronunciation_count"] = 1
            yield row

        baseline_only_keys = sorted(set(baseline_by_normalized) - seen)
        counts["baseline_only_key_count"] = len(baseline_only_keys)
        for key in baseline_only_keys:
            baseline_entries = baseline_by_normalized[key]
            provenance = (
                existing_provenance(key, baseline_entries)
                if existing_provenance is not None
                else None
            )
            if provenance is None:
                provenance = _untraced_existing_provenance(baseline_entries)
            outputs = provenance["output_pronunciations"]
            yield {
                "record_type": "legacy_only",
                "normalized_key": key,
                "literal_keys": [],
                "asset_keys": [asset_key for asset_key, _ in baseline_entries],
                "inventory_membership": "baseline_only",
                "source_entry_count": 0,
                "source_pronunciation_count": 0,
                "empty_ipa_count": 0,
                "source_evidence_categories": [],
                "pronunciations": [],
                "initial_disposition": "baseline_only",
                "final_disposition": "baseline_only",
                "output_pronunciations": outputs,
                "unknown_outputs": provenance["unknown_outputs"],
                "legacy_source_candidates": provenance["legacy_source_candidates"],
                "output_has_pronunciation": any(
                    _has_pronunciation(value) for _, value in baseline_entries
                ),
                "output_pronunciation_count": len(outputs),
            }

        accounted = (
            counts["generation_success_count"]
            + counts["generation_failure_count"]
            + counts["conversion_failure_count"]
            + counts["review_exclusion_count"]
        )
        if counts["eligible_new_key_count"] != accounted:
            raise ValueError("new LexHint key accounting is incomplete")

    return combined, generated, finalized()


def _has_pronunciation(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, Mapping):
        return any(_has_pronunciation(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_pronunciation(item) for item in value)
    return False


def _stable_generator_runtime(identity: EspeakIdentity) -> dict[str, object]:
    return {
        "version": identity.version,
        "source_revision": identity.git_revision,
        "library_sha256": identity.library_sha256,
        "data_sha256": identity.data_sha256,
        "stable_identity": identity.stable_dict(),
        "stable_identity_sha256": identity.stable_fingerprint,
    }


def _generation_exclusions(inputs: Mapping[str, object]) -> dict[str, str]:
    raw = inputs.get("generation_review_exclusions", {})
    if not isinstance(raw, dict) or any(
        not isinstance(key, str)
        or not key.strip()
        or not isinstance(reason, str)
        or not reason.strip()
        for key, reason in raw.items()
    ):
        raise ValueError("generation_review_exclusions must map non-empty keys to non-empty reasons")
    return {normalize_key(key): reason.strip() for key, reason in raw.items()}

def _canonical_payload_sha256(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _reviewed_exception_payload(inputs: Mapping[str, object]) -> dict[str, object]:
    schema_version = inputs.get("reviewed_exception_schema_version")
    raw_records = inputs.get("reviewed_exceptions")
    if type(schema_version) is not int or schema_version != 2:
        raise ValueError("unsupported reviewed exception schema version")
    if not isinstance(raw_records, list) or not raw_records:
        raise ValueError("reviewed_exceptions must be a non-empty list")

    records: list[dict[str, object]] = []
    seen: set[str] = set()
    for raw in raw_records:
        if not isinstance(raw, dict):
            raise TypeError("reviewed exception record must be an object")
        spelling = raw.get("spelling")
        pronunciation = raw.get("kokoro_v1")
        selectors = raw.get("selectors")
        evidence = raw.get("evidence")
        record_id = raw.get("id")
        scope = raw.get("scope")
        review_status = raw.get("review_status")
        overrides_baseline = raw.get("overrides_exact_baseline")
        if not isinstance(spelling, str) or not spelling:
            raise ValueError("reviewed exception spelling must be non-empty")
        normalized_key = normalize_key(spelling)
        if normalized_key in seen:
            raise ValueError(f"duplicate reviewed exception key: {normalized_key}")
        seen.add(normalized_key)
        if not isinstance(pronunciation, str) or not pronunciation:
            raise ValueError(f"reviewed exception pronunciation is invalid for {spelling!r}")
        if not isinstance(selectors, list) or any(not isinstance(item, str) for item in selectors):
            raise ValueError(f"reviewed exception selectors are invalid for {spelling!r}")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"reviewed exception evidence is missing for {spelling!r}")
        if (
            record_id != "unlived-lexical-token-v2"
            or normalized_key != "unlived"
            or pronunciation != "ʌnlˈɪvd"
            or scope != "lexical_token"
            or review_status != "owner_confirmed_lexical_token_scope"
            or overrides_baseline is not False
        ):
            raise ValueError(f"reviewed exception is outside the approved unlived scope: {spelling!r}")
        records.append(
            {
                "id": record_id,
                "spelling": spelling,
                "normalized_key": normalized_key,
                "phoneme_encoding": "kokoro-v1",
                "kokoro_v1": pronunciation,
                "scope": scope,
                "scope_definition": (
                    "one lexical token after consumer tokenization, whether standalone or in sentence context; "
                    "does not override an exact baseline entry"
                ),
                "selectors": selectors,
                "evidence": evidence.strip(),
                "review_status": review_status,
                "overrides_exact_baseline": False,
            }
        )

    if seen != {"unlived"}:
        raise ValueError("reviewed exception payload must contain only the scoped unlived record")
    payload = {"schema_version": schema_version, "records": records}
    return {**payload, "sha256": _canonical_payload_sha256(payload)}


def _version_pinned_backend(
    inputs: Mapping[str, object], runtime_policy: Literal["canonical", "candidate"]
) -> EspeakBackend:
    expected_version = _required_text(inputs, "espeak_expected_version")
    backend = EspeakBackend(
        expected_version=expected_version,
        noncanonical_candidate=runtime_policy == "candidate",
    )
    return backend



def transform_en_us_gold_espeak_expansion(
    record: AssetConfig,
    source: Path,
    temp_dir: Path,
    *,
    source_metadata: Mapping[str, object] | None = None,
    runtime_policy: Literal["canonical", "candidate"] = "canonical",
) -> TransformResult:
    if runtime_policy not in {"canonical", "candidate"}:
        raise ValueError(f"unsupported eSpeak runtime policy: {runtime_policy}")
    if record.id != "en-us:gold-expanded" or record.transform != TRANSFORM_VERSION:
        raise ValueError("eSpeak expansion v2 is limited to en-us:gold-expanded")

    from ..lexhint_inventory import iter_spelling_dispositions, write_inventory_dispositions

    inputs = record.transform_inputs or {}
    resolved_source = _pinned_source_metadata(source, inputs, source_metadata)
    codec_version = _required_text(inputs, "kokorog2p_version")
    if importlib.metadata.version("kokorog2p") != codec_version:
        raise ValueError("installed KokoroG2P converter version differs from pinned transform inputs")
    converter_name = _required_text(inputs, "kokorog2p_espeak_converter")
    frontend_profile = _required_text(inputs, "kokorog2p_frontend_profile")
    if converter_name != CONVERTER_NAME or frontend_profile != FRONTEND_PROFILE:
        raise ValueError("configured eSpeak converter or Kokoro frontend profile is unsupported")
    codec_record = {
        "name": converter_name,
        "package_version": codec_version,
        "artifact_sha256": _required_text(inputs, "kokorog2p_wheel_sha256"),
        "module_sha256": _module_sha256("kokorog2p.phonemes"),
        "realization_module_sha256": _module_sha256("kokorog2p.en.realization"),
        "british": False,
        "frontend_profile": frontend_profile,
        "stored_value_stage": "after from_espeak; before finalize_english_phonemes",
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
    baseline_logical_sha256 = g2lex.read_typed_lexicon(
        baseline_result.input_path,
        format=baseline_result.input_format,
        source_id=baseline_record.source_id,
    ).logical_sha256
    baseline_keys = {normalize_key(key) for key in baseline}
    legacy_sources = _load_legacy_sources(baseline_record)
    reviewed_exception_payload = _reviewed_exception_payload(inputs)
    minimum_consumer_version = _required_text(inputs, "minimum_consumer_version")

    def baseline_provenance_for_key(
        key: str, entries: list[tuple[str, object]]
    ) -> dict[str, object]:
        provenance = build_legacy_provenance(dict(entries), legacy_sources).get(key)
        return provenance if provenance is not None else _untraced_existing_provenance(entries)

    backend: EspeakBackend | None = None
    accounting: dict[str, int] = {}
    provenance_path = temp_dir / f"{record.slug}.pronunciation-provenance.jsonl.gz"
    exclusions = _generation_exclusions(inputs)
    try:
        backend = _version_pinned_backend(inputs, runtime_policy)
        backend.set_voice(_required_text(inputs, "espeak_voice"))
        combined, generated, rows = expand_spelling_inventory(
            baseline,
            iter_spelling_dispositions(lexicon.iter_entries(), existing_keys=baseline_keys),
            generate_ipa=backend.phonemize_ipa,
            generation_review_exclusions=exclusions,
            existing_provenance=baseline_provenance_for_key,
            accounting=accounting,
        )
        inventory_summary = write_inventory_dispositions(
            rows,
            provenance_path,
            expected_source_entry_count=expected_entries,
        )
        for key, value in baseline.items():
            if key not in combined or not _same_typed_value(value, combined[key]):
                raise ValueError(f"effective gold baseline value changed for {key!r}")
        generated_normalized_keys = {normalize_key(key) for key in generated}
        if generated_normalized_keys.intersection(baseline_keys):
            raise ValueError("generated layer contains a normalized baseline key")
        output_path = temp_dir / f"{record.slug}.json"
        output_path.write_text(
            json.dumps(generated, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        serialized = json.loads(output_path.read_text(encoding="utf-8"))
        if not _same_typed_value(generated, serialized):
            raise ValueError("serialized generated-only layer changed typed values")
        generated_logical_sha256 = g2lex.read_typed_lexicon(
            output_path, format="json-map", source_id=record.source_id
        ).logical_sha256
        generator_runtime = _stable_generator_runtime(backend.identity)
    finally:
        if backend is not None:
            backend.close()

    summary = {**inventory_summary, **accounting}
    layer_contract = {
        "contract_version": 2,
        "schema_version": 1,
        "asset_role": "generated-only",
        "phoneme_encoding": record.phoneme_encoding,
        "minimum_consumer_version": minimum_consumer_version,
        "baseline": {
            "asset_id": "en-us:gold",
            "entry_count": len(baseline),
            "logical_sha256": baseline_logical_sha256,
        },
        "generated": {
            "asset_id": record.id,
            "entry_count": len(generated),
            "logical_sha256": generated_logical_sha256,
        },
        "reviewed_exception_payload": reviewed_exception_payload,
        "provenance": {
            "kind": "pronunciation-provenance",
            "schema_version": 1,
            "required": True,
            "asset_binding": "exact_asset_sha256",
        },
    }
    quality_status, license_status, configured_review_status = _review_statuses(inputs, runtime_policy)
    report = {
        "runtime_policy": runtime_policy,
        "transform": TRANSFORM_VERSION,
        "source": resolved_source,
        "codec": codec_record,
        "generator": {
            "name": "eSpeak-NG",
            "version": generator_runtime["version"],
            "version_pin": _required_text(inputs, "espeak_expected_version"),
            "voice": _required_text(inputs, "espeak_voice"),
            "output_mode": "ipa",
            "binary_hash_policy": "provenance_only",
        },
        "generator_runtime": generator_runtime,
        "layer_contract": layer_contract,
        "baseline": {
            "asset_id": "en-us:gold",
            "effective_key_count": len(baseline),
            "normalized_key_count": len(baseline_keys),
            "logical_sha256": baseline_logical_sha256,
            "exact_values_preserved": True,
        },
        "summary": summary,
        "review_exclusions": dict(sorted(exclusions.items())),
        "quality_status": quality_status,
        "license_status": license_status,
        "configured_review_status": configured_review_status,
        "inventory_report": {
            "name": provenance_path.name,
            "sha256": sha256_file(provenance_path),
            "size": provenance_path.stat().st_size,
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
            }
        )

    report_path = temp_dir / f"{record.slug}.transform-report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return TransformResult(
        output_path,
        "json-map",
        {
            "transform": TRANSFORM_VERSION,
            "layer_contract": layer_contract,
            "transform_inputs": dict(inputs),
            "source_metadata": resolved_source,
            "codec": codec_record,
            "generator": report["generator"],
            "generator_runtime": generator_runtime,
            "summary": summary,
            "inventory_report": report["inventory_report"],
            "quality_status": report["quality_status"],
            "license_status": report["license_status"],
            "transform_report_sha256": sha256_file(report_path),
        },
        report_path,
        sidecars=(
            TransformSidecar(
                kind="pronunciation-provenance",
                path=provenance_path,
                schema_version=1,
                record_count=int(summary["sidecar_record_count"]),
            ),
        ),
    )


__all__ = [
    "CONVERTER_NAME",
    "FRONTEND_PROFILE",
    "TRANSFORM_VERSION",
    "_convert_espeak_ipa",
    "expand_spelling_inventory",
    "transform_en_us_gold_espeak_expansion",
]
