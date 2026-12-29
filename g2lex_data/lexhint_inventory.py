from __future__ import annotations

import gzip
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from lexhint.languages import is_regional_source_tag, source_tags_match_locale
from lexhint.models import DictionaryEntry

from .transforms.common import normalize_key
from .transforms.lexhint_pronunciations import normalize_ipa

EVIDENCE_ORDER = ("us_tagged_ipa", "neutral_ipa", "other_region_only_ipa")
DISPOSITION_ORDER = (
    "existing",
    "eligible_us_tagged_ipa",
    "eligible_neutral_ipa",
    "other_region_only_ipa",
    "no_pronunciation",
)


@dataclass(slots=True)
class _KeyEvidence:
    storage_keys: set[str] = field(default_factory=set)
    literal_keys: set[str] = field(default_factory=set)
    source_entry_count: int = 0
    empty_ipa_count: int = 0
    pronunciations: list[dict[str, object]] = field(default_factory=list)
    categories: set[str] = field(default_factory=set)


def _storage_key(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def _evidence_category(tags: tuple[str, ...]) -> str:
    if tags and source_tags_match_locale(tags, "en", "en_US"):
        return "us_tagged_ipa"
    if any(is_regional_source_tag(tag) for tag in tags):
        return "other_region_only_ipa"
    return "neutral_ipa"


def _finish_group(
    storage_group: dict[str, _KeyEvidence], existing_keys: set[str]
) -> Iterator[dict[str, object]]:
    for key in sorted(storage_group):
        evidence = storage_group[key]
        if key in existing_keys:
            disposition = "existing"
        elif "us_tagged_ipa" in evidence.categories:
            disposition = "eligible_us_tagged_ipa"
        elif "neutral_ipa" in evidence.categories:
            disposition = "eligible_neutral_ipa"
        elif "other_region_only_ipa" in evidence.categories:
            disposition = "other_region_only_ipa"
        else:
            disposition = "no_pronunciation"
        categories = sorted(
            evidence.categories,
            key=lambda category: EVIDENCE_ORDER.index(category),
        )
        if not categories:
            categories = ["no_pronunciation"]
        yield {
            "normalized_key": key,
            "literal_keys": sorted(evidence.literal_keys),
            "lexhint_storage_keys": sorted(evidence.storage_keys),
            "source_entry_count": evidence.source_entry_count,
            "source_pronunciation_count": len(evidence.pronunciations),
            "empty_ipa_count": evidence.empty_ipa_count,
            "source_evidence_categories": categories,
            "initial_disposition": disposition,
            "pronunciations": evidence.pronunciations,
        }


def iter_inventory_dispositions(
    entries: Iterable[DictionaryEntry], *, existing_keys: set[str]
) -> Iterator[dict[str, object]]:
    """Account for every literal LexHint headword under the G2Lex NFC+lower key."""
    storage_group_key: str | None = None
    storage_group: dict[str, _KeyEvidence] = {}

    for entry_index, entry in enumerate(entries, start=1):
        current_storage_key = _storage_key(entry.word)
        if storage_group_key is not None and current_storage_key != storage_group_key:
            yield from _finish_group(storage_group, existing_keys)
            storage_group = {}
        storage_group_key = current_storage_key

        normalized_key = normalize_key(entry.word)
        evidence = storage_group.setdefault(normalized_key, _KeyEvidence())
        evidence.storage_keys.add(current_storage_key)
        evidence.literal_keys.add(entry.word)
        evidence.source_entry_count += 1

        for pronunciation in entry.pronunciations:
            ipa = normalize_ipa(pronunciation.ipa)
            if not ipa:
                evidence.empty_ipa_count += 1
                evidence.pronunciations.append(
                    {
                        "source_entry_index": entry_index,
                        "literal_key": entry.word,
                        "pos": entry.pos,
                        "original_ipa": pronunciation.ipa,
                        "normalized_ipa": "",
                        "tags": list(pronunciation.tags),
                        "evidence_category": "empty_ipa",
                    }
                )
                continue
            category = _evidence_category(pronunciation.tags)
            evidence.categories.add(category)
            evidence.pronunciations.append(
                {
                    "source_entry_index": entry_index,
                    "literal_key": entry.word,
                    "pos": entry.pos,
                    "original_ipa": pronunciation.ipa,
                    "normalized_ipa": ipa,
                    "tags": list(pronunciation.tags),
                    "evidence_category": category,
                }
            )

    if storage_group_key is not None:
        yield from _finish_group(storage_group, existing_keys)


def write_inventory_dispositions(
    dispositions: Iterable[dict[str, object]],
    path: Path,
    *,
    expected_source_entry_count: int | None = None,
) -> dict[str, object]:
    """Write deterministic gzip JSONL and return inventory accounting totals."""
    path.parent.mkdir(parents=True, exist_ok=True)
    initial_counts: Counter[str] = Counter()
    final_counts: Counter[str] = Counter()
    evidence_counts: Counter[str] = Counter()
    generation_trigger_counts: Counter[str] = Counter()
    conversion_failure_reason_counts: Counter[str] = Counter()
    source_variant_conversion_failure_counts: Counter[str] = Counter()
    generated_conversion_failure_reason_counts: Counter[str] = Counter()
    generation_failure_reason_counts: Counter[str] = Counter()
    sidecar_record_count = 0
    normalized_key_count = 0
    literal_key_count = 0
    legacy_only_key_count = 0
    legacy_only_asset_key_count = 0
    source_entry_count = 0
    source_pronunciation_count = 0
    empty_ipa_count = 0
    pronunciation_coverage_count = 0
    lexhint_pronunciation_coverage_count = 0
    legacy_only_pronunciation_coverage_count = 0

    with path.open("wb") as raw_stream, gzip.GzipFile(
        fileobj=raw_stream, mode="wb", filename="", mtime=0
    ) as stream:
        for row in dispositions:
            record_type = str(row.setdefault("record_type", "key"))
            if record_type not in {"key", "legacy_only"}:
                raise ValueError(f"unknown provenance sidecar record type: {record_type}")
            stream.write(
                (
                    json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    + "\n"
                ).encode("utf-8")
            )
            sidecar_record_count += 1
            has_pronunciation = row.get("output_has_pronunciation") is True
            pronunciation_coverage_count += int(has_pronunciation)
            if record_type == "key":
                normalized_key_count += 1
                literal_key_count += len(row["literal_keys"])
                lexhint_pronunciation_coverage_count += int(has_pronunciation)
            else:
                legacy_only_key_count += 1
                legacy_only_asset_key_count += len(row.get("asset_keys", []))
                legacy_only_pronunciation_coverage_count += int(has_pronunciation)
            source_entry_count += int(row["source_entry_count"])
            source_pronunciation_count += int(row["source_pronunciation_count"])
            empty_ipa_count += int(row["empty_ipa_count"])
            initial_counts[str(row["initial_disposition"])] += 1
            final_counts[str(row.get("final_disposition", row["initial_disposition"]))] += 1
            trigger = row.get("generation_trigger")
            if isinstance(trigger, str):
                generation_trigger_counts[trigger] += 1
            conversion_failure = row.get("conversion_failure")
            if isinstance(conversion_failure, dict) and isinstance(
                conversion_failure.get("reason"), str
            ):
                conversion_failure_reason_counts[conversion_failure["reason"]] += 1
            source_variant_failures = row.get("conversion_failures")
            if isinstance(source_variant_failures, list):
                for failure in source_variant_failures:
                    if isinstance(failure, dict) and isinstance(failure.get("reason"), str):
                        source_variant_conversion_failure_counts[failure["reason"]] += 1
            generated_conversion_failure = row.get("generated_conversion_failure")
            if isinstance(generated_conversion_failure, str):
                generated_conversion_failure_reason_counts[generated_conversion_failure] += 1
            generation_failure = row.get("generation_failure")
            if isinstance(generation_failure, str):
                generation_failure_reason_counts[generation_failure] += 1
            for category in row["source_evidence_categories"]:
                if category != "no_pronunciation":
                    evidence_counts[str(category)] += 1

    if expected_source_entry_count is not None and source_entry_count != expected_source_entry_count:
        raise ValueError(
            "LexHint inventory entry count mismatch: "
            f"expected {expected_source_entry_count}, got {source_entry_count}"
        )

    return {
        "accounting_complete": expected_source_entry_count is not None,
        "normalized_key_count": normalized_key_count,
        "literal_key_count": literal_key_count,
        "legacy_only_key_count": legacy_only_key_count,
        "legacy_only_asset_key_count": legacy_only_asset_key_count,
        "sidecar_record_count": sidecar_record_count,
        "source_entry_count": source_entry_count,
        "source_pronunciation_count": source_pronunciation_count,
        "empty_ipa_count": empty_ipa_count,
        "pronunciation_coverage_count": pronunciation_coverage_count,
        "lexhint_pronunciation_coverage_count": lexhint_pronunciation_coverage_count,
        "legacy_only_pronunciation_coverage_count": legacy_only_pronunciation_coverage_count,
        "initial_disposition_counts": dict(sorted(initial_counts.items())),
        "final_disposition_counts": dict(sorted(final_counts.items())),
        "generation_trigger_counts": dict(sorted(generation_trigger_counts.items())),
        "source_variant_conversion_failure_count": sum(source_variant_conversion_failure_counts.values()),
        "source_variant_conversion_failure_reason_counts": dict(
            sorted(source_variant_conversion_failure_counts.items())
        ),
        "conversion_failure_key_count": sum(conversion_failure_reason_counts.values()),
        "conversion_failure_reason_counts": dict(sorted(conversion_failure_reason_counts.items())),
        "generated_conversion_failure_key_count": sum(
            generated_conversion_failure_reason_counts.values()
        ),
        "generated_conversion_failure_reason_counts": dict(
            sorted(generated_conversion_failure_reason_counts.items())
        ),
        "generation_failure_key_count": sum(generation_failure_reason_counts.values()),
        "generation_failure_reason_counts": dict(sorted(generation_failure_reason_counts.items())),
        "source_evidence_key_counts": {
            key: evidence_counts[key] for key in EVIDENCE_ORDER if evidence_counts[key]
        },
        "inventory_report_path": path.name,
        "inventory_report_format": "jsonl+gzip",
    }


def iter_spelling_dispositions(
    entries: Iterable[object], *, existing_keys: set[str]
) -> Iterator[dict[str, object]]:
    """Stream normalized LexHint spellings without reading pronunciation fields."""
    storage_group_key: str | None = None
    storage_group: dict[str, dict[str, object]] = {}
    previous_storage_key: str | None = None

    def finish_group() -> Iterator[dict[str, object]]:
        for normalized_key in sorted(storage_group):
            record = storage_group[normalized_key]
            literal_keys = sorted(record["literal_keys"])
            yield {
                "normalized_key": normalized_key,
                "literal_keys": literal_keys,
                "lexhint_storage_keys": sorted(record["storage_keys"]),
                "source_entry_count": record["source_entry_count"],
                "source_pronunciation_count": 0,
                "empty_ipa_count": 0,
                "source_evidence_categories": [],
                "pronunciations": [],
                "initial_disposition": (
                    "existing" if normalized_key in existing_keys else "eligible_generated"
                ),
            }

    for entry in entries:
        word = getattr(entry, "word", None)
        if not isinstance(word, str) or not word:
            raise ValueError("LexHint dictionary contains an empty or invalid spelling")
        current_storage_key = _storage_key(word)
        if previous_storage_key is not None and current_storage_key < previous_storage_key:
            raise ValueError("LexHint spelling inventory is not sorted by normalized storage key")
        previous_storage_key = current_storage_key
        if storage_group_key is not None and current_storage_key != storage_group_key:
            yield from finish_group()
            storage_group = {}
        storage_group_key = current_storage_key

        normalized_key = normalize_key(word)
        record = storage_group.setdefault(
            normalized_key,
            {"literal_keys": set(), "storage_keys": set(), "source_entry_count": 0},
        )
        record["literal_keys"].add(word)
        record["storage_keys"].add(current_storage_key)
        record["source_entry_count"] += 1

    if storage_group_key is not None:
        yield from finish_group()


__all__ = ["iter_inventory_dispositions", "iter_spelling_dispositions", "write_inventory_dispositions"]
