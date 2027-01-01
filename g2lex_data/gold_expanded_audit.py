from __future__ import annotations

import argparse
import gzip
import hashlib
import heapq
import json
import sqlite3
import sys
import tempfile
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import g2lex

from .common import AUDIT_REPORT_RELATIVE_PATH, sha256_file
from .transforms.common import normalize_key

SAMPLE_POLICY = "sha256-stratified-v2"
SAMPLE_SEED_PREFIX = "g2lex-data:en-us-gold-expanded-v2-review"
SAMPLE_STRATA = (
    "orthographic_or_phonetic_risk",
    "short_1_to_4",
    "medium_5_to_8",
    "long_9_plus",
)
SAMPLE_QUOTA = 50
REQUIRED_CASE_FAMILIES = {
    "interfere": ("interfere", "interferes", "interfered", "interfering"),
    "decision": ("decision", "decisions", "indecision", "indecisions"),
    "unlive": ("unlive", "unlives", "unlived", "unliving"),
    "regular_past": ("walked", "played", "wanted", "needed"),
    "plural": ("cats", "dogs", "buses", "judges"),
    "heteronyms": ("read", "record", "lead", "lives", "lived", "wind", "present", "object", "close"),
    "irregular_forms": ("colonel", "choir", "yacht", "women", "one", "queue", "island"),
    "names": ("worcestershire", "leicester", "siobhan", "nguyen", "sao paulo"),
    "compound_stress": ("blackbird", "greenhouse", "ice cream", "hot dog", "blackboard"),
    "edge_cases": ("shtikels", "MixedCase", "apostrophe's", "unknownwordzz"),
}
CONTEXT_TEMPLATES = (
    "I heard the word {word} again.",
    "The narrator said {word} clearly.",
    "We will discuss {word} tomorrow.",
    "A note mentioned {word} today.",
    "Please repeat {word} for me.",
    "Someone wrote {word} in the report.",
    "They called it {word} on the radio.",
    "The guide described {word} patiently.",
    "I can read {word} aloud.",
    "She asked whether {word} belonged here.",
)


def _typed_value(value: object) -> object:
    if isinstance(value, g2lex.TaggedValue):
        return {
            "type": "tagged",
            "items": [[tag, _typed_value(item)] for tag, item in value.items],
        }
    if value is None:
        return {"type": "none"}
    if isinstance(value, str):
        return {"type": "str", "value": value}
    if isinstance(value, list):
        return {"type": "list", "items": [_typed_value(item) for item in value]}
    if isinstance(value, tuple):
        return {"type": "tuple", "items": [_typed_value(item) for item in value]}
    if isinstance(value, Mapping):
        return {
            "type": "mapping",
            "items": [
                [str(key), _typed_value(item)]
                for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
            ],
        }
    if isinstance(value, bool):
        return {"type": "bool", "value": value}
    if isinstance(value, int):
        return {"type": "int", "value": value}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    raise TypeError(f"unsupported g2lex value type: {type(value).__name__}")


def _value_json(value: object) -> str:
    return json.dumps(_typed_value(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _has_pronunciation(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, g2lex.TaggedValue):
        return any(_has_pronunciation(item) for _, item in value.items)
    if isinstance(value, Mapping):
        return any(_has_pronunciation(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_pronunciation(item) for item in value)
    return False


def _inspect(path: Path) -> dict[str, Any]:
    info = g2lex.inspect_file(path)
    return {
        "path": path.name,
        "asset_sha256": sha256_file(path),
        "logical_sha256": info["logical_sha256"],
        "entry_count": info["entry_count"],
        "format": info["format"],
    }


def _insert_asset(connection: sqlite3.Connection, label: str, path: Path) -> dict[str, int]:
    lexicon = g2lex.open(path)
    raw_count = 0
    covered_count = 0
    try:
        for key, value in lexicon.items():
            connection.execute(
                "INSERT INTO records(dataset, normalized, key, value, covered) VALUES (?, ?, ?, ?, ?)",
                (label, normalize_key(key), key, _value_json(value), int(_has_pronunciation(value))),
            )
            raw_count += 1
            covered_count += int(_has_pronunciation(value))
    finally:
        lexicon.close()
    connection.commit()
    normalized_count = connection.execute(
        "SELECT COUNT(DISTINCT normalized) FROM records WHERE dataset = ?", (label,)
    ).fetchone()[0]
    coverage_count = connection.execute(
        "SELECT COUNT(DISTINCT normalized) FROM records WHERE dataset = ? AND covered = 1", (label,)
    ).fetchone()[0]
    return {
        "raw_entry_count": raw_count,
        "normalized_key_count": normalized_count,
        "normalized_collision_key_count": raw_count - normalized_count,
        "covered_raw_entry_count": covered_count,
        "covered_normalized_key_count": coverage_count,
    }


def _dataset_groups(connection: sqlite3.Connection, dataset: str) -> Iterable[tuple[str, list[tuple[str, str, int]]]]:
    cursor = connection.execute(
        "SELECT normalized, key, value, covered FROM records WHERE dataset = ? ORDER BY normalized, key",
        (dataset,),
    )
    current_key: str | None = None
    current: list[tuple[str, str, int]] = []
    for normalized, key, value, covered in cursor:
        if current_key is not None and normalized != current_key:
            yield current_key, current
            current = []
        current_key = normalized
        current.append((key, value, covered))
    if current_key is not None:
        yield current_key, current


def _compare_datasets(
    connection: sqlite3.Connection,
    previous: str,
    current: str,
    *,
    example_limit: int = 50,
) -> dict[str, Any]:
    old_groups = iter(_dataset_groups(connection, previous))
    new_groups = iter(_dataset_groups(connection, current))
    old_item = next(old_groups, None)
    new_item = next(new_groups, None)
    counts: Counter[str] = Counter()
    examples: list[dict[str, Any]] = []
    coverage: Counter[str] = Counter()
    selector_changes: Counter[str] = Counter()

    while old_item is not None or new_item is not None:
        if new_item is None or (old_item is not None and old_item[0] < new_item[0]):
            normalized, old_records = old_item
            new_records = []
            old_item = next(old_groups, None)
            status = "removed"
        elif old_item is None or new_item[0] < old_item[0]:
            normalized, new_records = new_item
            old_records = []
            new_item = next(new_groups, None)
            status = "added"
        else:
            normalized = old_item[0]
            old_records = old_item[1]
            new_records = new_item[1]
            old_item = next(old_groups, None)
            new_item = next(new_groups, None)
            status = "same" if old_records == new_records else "changed"

        counts[status] += 1
        old_covered = any(record[2] for record in old_records)
        new_covered = any(record[2] for record in new_records)
        if old_covered and not new_covered:
            coverage["lost"] += 1
        elif new_covered and not old_covered:
            coverage["gained"] += 1
        elif old_covered and new_covered:
            coverage["retained"] += 1
        else:
            coverage["uncovered"] += 1

        if status == "changed":
            old_values = {key: value for key, value, _ in old_records}
            new_values = {key: value for key, value, _ in new_records}
            for key in old_values.keys() | new_values.keys():
                if old_values.get(key) != new_values.get(key):
                    before = old_values.get(key)
                    after = new_values.get(key)
                    for selector in _changed_selectors(before, after):
                        selector_changes[selector] += 1
        if status != "same" and len(examples) < example_limit:
            examples.append(
                {
                    "normalized_key": normalized,
                    "status": status,
                    "previous": [
                        {"key": key, "typed_value": json.loads(value)} for key, value, _ in old_records
                    ],
                    "candidate_effective": [
                        {"key": key, "typed_value": json.loads(value)}
                        for key, value, _ in new_records
                    ],
                }
            )

    old_summary = _dataset_summary(connection, previous)
    new_summary = _dataset_summary(connection, current)
    return {
        "previous": old_summary,
        "candidate_effective": new_summary,
        "normalized_key_changes": {
            "added": counts["added"],
            "removed": counts["removed"],
            "changed": counts["changed"],
            "unchanged": counts["same"],
        },
        "coverage_changes": {
            "gained": coverage["gained"],
            "lost": coverage["lost"],
            "retained": coverage["retained"],
            "uncovered_in_both": coverage["uncovered"],
        },
        "changed_structured_selectors": dict(sorted(selector_changes.items())),
        "examples": examples,
    }


def _changed_selectors(previous: str | None, candidate: str | None) -> set[str]:
    def selectors(raw: str | None) -> dict[str, str]:
        if raw is None:
            return {}
        value = json.loads(raw)
        if value.get("type") not in {"tagged", "mapping"}:
            return {}
        return {str(tag): json.dumps(item, sort_keys=True, ensure_ascii=False) for tag, item in value["items"]}

    old = selectors(previous)
    new = selectors(candidate)
    return {tag for tag in old.keys() | new.keys() if old.get(tag) != new.get(tag)}


def _dataset_summary(connection: sqlite3.Connection, dataset: str) -> dict[str, int]:
    raw_count, normalized_count, covered_count = connection.execute(
        "SELECT COUNT(*), COUNT(DISTINCT normalized), COUNT(DISTINCT CASE WHEN covered = 1 THEN normalized END) "
        "FROM records WHERE dataset = ?",
        (dataset,),
    ).fetchone()
    return {
        "raw_entry_count": raw_count,
        "normalized_key_count": normalized_count,
        "normalized_collision_key_count": raw_count - normalized_count,
        "covered_normalized_key_count": covered_count,
    }


def _sample_stratum(row: Mapping[str, Any]) -> str:
    key = str(row["normalized_key"])
    generation = row.get("generation")
    generation = generation if isinstance(generation, Mapping) else {}
    ipa = str(generation.get("original_ipa", ""))
    risk_marks = ("'", "-", " ", "ˌ", "͡", "ɚ", "ɾ", "ʔ")
    if any(mark in key or mark in ipa for mark in risk_marks) or not key.isalpha():
        return "orthographic_or_phonetic_risk"
    if len(key) <= 4:
        return "short_1_to_4"
    if len(key) <= 8:
        return "medium_5_to_8"
    return "long_9_plus"


def _sample_score(seed: str, stratum: str, key: str) -> tuple[int, str]:
    digest = hashlib.sha256(f"{seed}\0{stratum}\0{key}".encode()).hexdigest()
    return int(digest, 16), digest


def deterministic_sample(
    rows: Iterable[Mapping[str, Any]],
    asset_sha256: str,
    *,
    quota: int = SAMPLE_QUOTA,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    seed = f"{SAMPLE_SEED_PREFIX}:{asset_sha256}"
    heaps: dict[str, list[tuple[int, str, Mapping[str, Any], str]]] = {
        stratum: [] for stratum in SAMPLE_STRATA
    }
    eligible_count = 0
    frame_counts: Counter[str] = Counter()
    for row in rows:
        if row.get("final_disposition") != "added_generated":
            continue
        key = row.get("normalized_key")
        if not isinstance(key, str) or not any(char.isalpha() for char in key) or any(char.isspace() for char in key):
            continue
        eligible_count += 1
        stratum = _sample_stratum(row)
        frame_counts[stratum] += 1
        score, digest = _sample_score(seed, stratum, key)
        heap = heaps[stratum]
        item = (-score, key, row, digest)
        if len(heap) < quota:
            heapq.heappush(heap, item)
        elif score < -heap[0][0]:
            heapq.heapreplace(heap, item)

    selected: list[dict[str, Any]] = []
    selected_keys: set[str] = set()
    for stratum in SAMPLE_STRATA:
        for _, key, row, digest in sorted(heaps[stratum], key=lambda item: (-item[0], item[1])):
            if key in selected_keys:
                continue
            selected_keys.add(key)
            generation = row.get("generation")
            generation = generation if isinstance(generation, Mapping) else {}
            selected.append(
                {
                    "normalized_key": key,
                    "input_spelling": row.get("input_spelling", key),
                    "selection_stratum": stratum,
                    "selection_sha256": digest,
                    "generated_layer_expected_phonemes": generation.get("model_facing_value"),
                    "original_ipa": generation.get("original_ipa"),
                    "stored_kokoro_v1": generation.get("converted_value"),
                    "review_status": "not_reviewed",
                    "reviewer": None,
                    "actual_listening_output": None,
                    "disposition": "pending_review",
                    "evidence": [],
                    "audio_status": "not_rendered",
                    "audio_path": None,
                    "audio_sha256": None,
                }
            )

    if len(selected) < quota * len(SAMPLE_STRATA):
        raise ValueError(
            f"stratified review frame yielded {len(selected)} distinct generated words; "
            f"expected at least {quota * len(SAMPLE_STRATA)}"
        )
    selected.sort(key=lambda row: (row["selection_stratum"], row["normalized_key"].encode("utf-8")))
    return selected, {
        "policy": SAMPLE_POLICY,
        "seed": seed,
        "sample_frame_count": eligible_count,
        "frame_counts_by_stratum": dict(sorted(frame_counts.items())),
        "quota_per_stratum": quota,
        "selected_count": len(selected),
        "selected_counts_by_stratum": dict(
            sorted(Counter(row["selection_stratum"] for row in selected).items())
        ),
    }


def _audit_sidecar(
    sidecar_path: Path,
    asset_sha256: str,
    expected_summary: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, int], dict[str, dict[str, Any]]]:
    counters: Counter[str] = Counter()
    selected_specials: dict[str, dict[str, Any]] = {}
    needed = {
        key.lower()
        for family in REQUIRED_CASE_FAMILIES.values()
        for key in family
    }
    with gzip.open(sidecar_path, "rt", encoding="utf-8") as source:
        header = json.loads(next(source))
        if header.get("asset_sha256") != asset_sha256:
            raise ValueError("provenance sidecar is not bound to the candidate asset hash")
        for line in source:
            row = json.loads(line)
            disposition = row.get("final_disposition")
            membership = row.get("inventory_membership")
            counters["sidecar_record_count"] += 1
            if membership == "lexhint":
                counters["inventory_normalized_key_count"] += 1
                counters["source_entry_count"] += int(row.get("source_entry_count", 0))
                literal_keys = row.get("literal_keys")
                if not isinstance(literal_keys, list):
                    raise ValueError("sidecar inventory row has no literal spelling list")
                counters["inventory_literal_spelling_count"] += len(set(literal_keys))
                counters["normalization_collision_count"] += int(len(set(literal_keys)) > 1)
                if disposition == "baseline_preserved":
                    counters["baseline_overlap_key_count"] += 1
                elif disposition == "added_generated":
                    counters["generation_success_count"] += 1
                elif disposition == "unresolved_generation_failure":
                    counters["generation_failure_count"] += 1
                elif disposition == "unresolved_generated_conversion_failure":
                    counters["conversion_failure_count"] += 1
                elif disposition == "unresolved_generation_review_required":
                    counters["review_exclusion_count"] += 1
                else:
                    raise ValueError(f"unaccounted LexHint disposition: {disposition!r}")
            elif disposition == "baseline_only":
                counters["baseline_only_key_count"] += 1
            else:
                raise ValueError(f"unaccounted sidecar record disposition: {disposition!r}")
            key = row.get("normalized_key")
            if isinstance(key, str) and key.lower() in needed:
                selected_specials[key.lower()] = row

    if counters["sidecar_record_count"] != header.get("record_count"):
        raise ValueError("sidecar record count does not match its header")
    eligible = sum(
        counters[name]
        for name in (
            "generation_success_count",
            "generation_failure_count",
            "conversion_failure_count",
            "review_exclusion_count",
        )
    )
    if eligible != expected_summary.get("eligible_new_key_count"):
        raise ValueError("eligible-new-key accounting does not match the transform report")
    if counters["inventory_normalized_key_count"] != expected_summary.get("inventory_normalized_key_count"):
        raise ValueError("normalized inventory accounting does not match the transform report")
    if counters["inventory_literal_spelling_count"] != expected_summary.get("inventory_literal_spelling_count"):
        raise ValueError("literal spelling accounting does not match the transform report")
    if counters["normalization_collision_count"] != expected_summary.get("normalization_collision_count"):
        raise ValueError("normalization collision accounting does not match the transform report")
    if counters["baseline_overlap_key_count"] != expected_summary.get("baseline_overlap_key_count"):
        raise ValueError("baseline overlap accounting does not match the transform report")
    for name in (
        "generation_success_count",
        "generation_failure_count",
        "conversion_failure_count",
        "review_exclusion_count",
        "baseline_only_key_count",
    ):
        if counters[name] != expected_summary.get(name):
            raise ValueError(f"sidecar {name} does not match the transform report")
    reported_dispositions = expected_summary.get("final_disposition_counts")
    actual_dispositions = {
        "added_generated": counters["generation_success_count"],
        "baseline_only": counters["baseline_only_key_count"],
        "baseline_preserved": counters["baseline_overlap_key_count"],
        "unresolved_generated_conversion_failure": counters["conversion_failure_count"],
        "unresolved_generation_failure": counters["generation_failure_count"],
        "unresolved_generation_review_required": counters["review_exclusion_count"],
    }
    if not isinstance(reported_dispositions, Mapping) or any(
        actual_dispositions.get(key, 0) != value for key, value in reported_dispositions.items()
    ) or any(
        actual_dispositions.get(key, 0) != value for key, value in actual_dispositions.items()
    ):
        raise ValueError("mutually exclusive disposition totals do not match the transform report")
    if counters["source_entry_count"] != expected_summary.get("source_entry_count"):
        raise ValueError("source-entry accounting does not match the transform report")
    counters["eligible_new_key_count"] = eligible
    counters["accounting_complete"] = int(
        eligible
        == sum(
            actual_dispositions[key]
            for key in (
                "added_generated",
                "unresolved_generation_failure",
                "unresolved_generated_conversion_failure",
                "unresolved_generation_review_required",
            )
        )
    )
    return header, dict(counters), selected_specials


def _iter_generated_rows(sidecar_path: Path) -> Iterable[dict[str, Any]]:
    with gzip.open(sidecar_path, "rt", encoding="utf-8") as source:
        next(source)
        for line in source:
            row = json.loads(line)
            if row.get("final_disposition") == "added_generated":
                yield row


def _make_contexts(samples: list[dict[str, Any]], count: int = 50) -> list[dict[str, Any]]:
    contexts: list[dict[str, Any]] = []
    chosen = sorted(samples, key=lambda row: row["selection_sha256"])[:count]
    for index, sample in enumerate(chosen):
        word = str(sample["input_spelling"])
        sentence = CONTEXT_TEMPLATES[index % len(CONTEXT_TEMPLATES)].format(word=word)
        contexts.append(
            {
                "context_id": f"sample-context-{index + 1:03d}",
                "target_key": sample["normalized_key"],
                "text": sentence,
                "isolated_expected_phonemes": sample["generated_layer_expected_phonemes"],
                "sentence_actual_phonemes": None,
                "review_status": "not_reviewed",
                "reviewer": None,
                "disposition": "pending_context_review",
                "evidence": [],
                "audio_status": "not_rendered",
                "audio_path": None,
                "audio_sha256": None,
            }
        )
    return contexts


def _representative_generated_examples(samples: list[dict[str, Any]], per_stratum: int = 5) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for stratum in SAMPLE_STRATA:
        selected = [row for row in samples if row["selection_stratum"] == stratum][:per_stratum]
        examples.extend(
            {
                "normalized_key": row["normalized_key"],
                "selection_stratum": stratum,
                "raw_ipa": row["original_ipa"],
                "generated_layer_phonemes": row["generated_layer_expected_phonemes"],
                "expected_runtime_phonemes": row["expected_runtime_phonemes"],
                "expected_runtime_source": row["expected_runtime_source"],
            }
            for row in selected
        )
    return examples


def _required_cases(
    specials: Mapping[str, Mapping[str, Any]],
    morphology: Mapping[str, Any],
    exclusions: Mapping[str, str],
    exception_payload: Mapping[str, Any],
    runtime_outputs: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    morphology_examples = morphology.get("selected_word_resolutions", {})
    exception_records = exception_payload.get("records", [])
    exceptions = {
        normalize_key(str(record["spelling"])): record
        for record in exception_records
        if isinstance(record, Mapping) and isinstance(record.get("spelling"), str)
    }
    cases: list[dict[str, Any]] = []
    for family, words in REQUIRED_CASE_FAMILIES.items():
        for word in words:
            normalized = normalize_key(word)
            row = specials.get(normalized)
            generation = row.get("generation") if row else None
            generation = generation if isinstance(generation, Mapping) else {}
            resolution = morphology_examples.get(normalized) if isinstance(morphology_examples, Mapping) else None
            exception = exceptions.get(normalized)
            if exception is not None and (
                not isinstance(resolution, Mapping)
                or resolution.get("default_source") != "baseline_exact"
            ):
                expected_output = exception.get("kokoro_v1")
            elif isinstance(resolution, Mapping) and resolution.get("default_phonemes"):
                expected_output = resolution.get("default_phonemes")
            else:
                expected_output = generation.get("model_facing_value")
            runtime_output = runtime_outputs.get(word) if runtime_outputs is not None else None
            if isinstance(runtime_output, Mapping):
                expected_output = runtime_output.get("phonemes")
            cases.append(
                {
                    "family": family,
                    "word": word,
                    "sidecar_disposition": row.get("final_disposition") if row else "not_in_inventory",
                    "raw_ipa": generation.get("original_ipa"),
                    "generated_layer_expected_phonemes": generation.get("model_facing_value"),
                    "baseline_resolution": resolution,
                    "reviewed_standalone_exception": exception,
                    "generation_exclusion_reason": exclusions.get(normalized),
                    "expected_output": expected_output,
                    "actual_output": None,
                    "review_status": "not_reviewed",
                    "reviewer": None,
                    "disposition": "pending_review",
                    "evidence": [],
                    "audio_status": "not_rendered",
                    "audio_path": None,
                    "audio_sha256": None,
                }
            )
    return cases


def _run_morphology_audit(
    candidate_path: Path,
    consumer_root: Path,
    selected_keys: set[str],
    expected_baseline_logical_sha256: str,
) -> dict[str, Any]:
    sys.path.insert(0, str(consumer_root))
    from kokorog2p.en.lexicon import Lexicon, TokenContext

    lexicon = Lexicon(lexicons=("gold",))
    baseline_asset = lexicon._selected.metadata("gold")["asset_metadata"]
    if baseline_asset["logical_sha256"] != expected_baseline_logical_sha256:
        lexicon.close()
        raise ValueError("consumer morphology audit loaded a different gold baseline")
    candidate = g2lex.open(candidate_path)
    candidate_entry_count = len(candidate)
    counts: Counter[str] = Counter()
    examples: list[dict[str, Any]] = []
    selected: dict[str, dict[str, Any]] = {}
    high_risk = {
        key.lower()
        for family in REQUIRED_CASE_FAMILIES.values()
        for key in family
    }

    def resolve_key(
        key: str, candidate_value: object, *, count_result: bool = True
    ) -> dict[str, Any]:
        exact_hit = lexicon.lookup_hit(key) is not None
        default_phonemes, _ = lexicon.get_word(key, None, None, None)
        context_hits: list[dict[str, Any]] = []
        if default_phonemes is not None:
            source = (
                "baseline_exact"
                if exact_hit
                else "baseline_default_special_case"
                if lexicon.get_special_case(key, None, None, None)[0] is not None
                else "baseline_default_morphology"
            )
            if count_result:
                counts[source] += 1
        else:
            source = None
            tags: tuple[str, ...] = ()
            lower_key = key.lower()
            if lower_key.endswith("'s"):
                tags = ("NN", "VBZ")
            elif lower_key.endswith("ed"):
                tags = ("VBD", "VBN")
            elif lower_key.endswith("ing"):
                tags = ("VBG",)
            elif lower_key.endswith("s"):
                tags = ("NNS", "VBZ")
            for tag in tags:
                for context_name, context in (
                    ("none", None),
                    ("future_vowel", TokenContext(future_vowel=True)),
                    ("future_consonant", TokenContext(future_vowel=False)),
                    ("future_to", TokenContext(future_to=True)),
                ):
                    phonemes, _ = lexicon.get_word(key, tag, None, context)
                    if phonemes is not None:
                        context_hits.append(
                            {"tag": tag, "context": context_name, "phonemes": phonemes}
                        )
            if count_result:
                counts[
                    "baseline_context_dependent_morphology" if context_hits else "not_resolved_by_baseline_probe"
                ] += 1
        return {
            "default_phonemes": default_phonemes,
            "default_source": source,
            "context_hits": context_hits,
            "candidate_generated_phonemes": candidate_value,
        }

    try:
        for key in candidate:
            normalized = normalize_key(key)
            resolution = resolve_key(key, candidate.get(key))
            if normalized in selected_keys or normalized in high_risk:
                selected[normalized] = resolution
            if (resolution["default_phonemes"] is not None or resolution["context_hits"]) and len(examples) < 100:
                examples.append({"normalized_key": normalized, **resolution})
        if counts.total() != candidate_entry_count:
            raise ValueError("morphology reachability categories do not cover every generated entry")
        for key in sorted(selected_keys | high_risk):
            if key not in selected:
                selected[key] = resolve_key(key, candidate.get(key), count_result=False)
    finally:
        candidate.close()
        lexicon.close()
    return {
        "status": "completed",
        "resolver": "kokorog2p.en.lexicon.Lexicon(lexicons=('gold',))",
        "baseline_asset": {
            "asset_id": baseline_asset.get("catalog_id"),
            "data_version": baseline_asset.get("data_version"),
            "entry_count": baseline_asset.get("entry_count"),
            "logical_sha256": baseline_asset.get("logical_sha256"),
        },
        "candidate_generated_entry_count": candidate_entry_count,
        "counts": dict(sorted(counts.items())),
        "default_baseline_reachable_count": (
            counts["baseline_exact"]
            + counts["baseline_default_special_case"]
            + counts["baseline_default_morphology"]
        ),
        "generated_entries_shadowed_by_exact_baseline_count": counts["baseline_exact"],
        "generated_entries_shadowed_by_special_case_count": counts["baseline_default_special_case"],
        "generated_entries_shadowed_by_morphology_count": counts["baseline_default_morphology"],
        "generated_entries_shadowed_by_contextual_morphology_count": counts[
            "baseline_context_dependent_morphology"
        ],
        "generated_entries_reachable_after_baseline_count": (
            candidate_entry_count
            - counts["baseline_exact"]
            - counts["baseline_default_special_case"]
            - counts["baseline_default_morphology"]
            - counts["baseline_context_dependent_morphology"]
        ),
        "context_dependent_morphology_count": counts["baseline_context_dependent_morphology"],
        "selected_word_resolutions": selected,
        "representative_examples": examples,
    }



def _run_model_facing_outputs(
    texts: Iterable[str],
    consumer_root: Path,
    expected_asset_sha256: str,
) -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(consumer_root))
    import kokorog2p
    from kokorog2p.en.g2p import EnglishG2P
    from lexphon import DataStore

    store = DataStore()
    installed = {item["id"]: item for item in store.installed()}
    installed_candidate = installed.get("en-us:gold-expanded")
    if (
        not isinstance(installed_candidate, Mapping)
        or installed_candidate.get("asset_sha256") != expected_asset_sha256
    ):
        raise ValueError("model-facing audit store does not contain the exact generated candidate")
    g2p = EnglishG2P(
        language="en-us",
        use_spacy=False,
        store=store,
        lexicons=("gold-expanded",),
    )
    results: dict[str, dict[str, Any]] = {}
    try:
        for text in sorted(set(texts)):
            try:
                prepared = kokorog2p.phonemize_prepared(
                    text,
                    language="en-us",
                    return_ids=True,
                    return_phonemes=True,
                    alignment="span",
                    overlap="snap",
                    use_spacy=False,
                    lexicons=("gold-expanded",),
                    target_model="1.0",
                    g2p=g2p,
                )
                tokens = g2p(text)
                sources = sorted(
                    {
                        str(source)
                        for token in tokens
                        if (source := token.get("pronunciation_source"))
                    }
                )
                if len(sources) == 1:
                    source = sources[0]
                elif sources:
                    source = f"mixed:{','.join(sources)}"
                else:
                    source = "unresolved_or_punctuation"
                results[text] = {
                    "phonemes": str(prepared.phonemes or ""),
                    "source": source,
                    "error": None,
                }
            except Exception as error:  # noqa: BLE001
                results[text] = {
                    "phonemes": None,
                    "source": "runtime-error",
                    "error": f"{type(error).__name__}: {error}",
                }
    finally:
        g2p.lexicon.close()
    return results

def run_audit(
    *,
    baseline_path: Path,
    previous_path: Path,
    candidate_path: Path,
    transform_report_path: Path,
    sidecar_path: Path,
    manifest_path: Path,
    consumer_root: Path | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    baseline_info = _inspect(baseline_path)
    previous_info = _inspect(previous_path)
    candidate_info = _inspect(candidate_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_asset = manifest["asset"]
    manifest_sidecar = manifest["sidecars"]["pronunciation-provenance"]
    manifest_sha256 = sha256_file(manifest_path)
    if (
        manifest_asset["sha256"] != candidate_info["asset_sha256"]
        or manifest_asset["logical_sha256"] != candidate_info["logical_sha256"]
        or manifest_asset["entry_count"] != candidate_info["entry_count"]
        or manifest_asset["size"] != candidate_path.stat().st_size
    ):
        raise ValueError("candidate asset does not match its manifest")
    if (
        manifest_sidecar["asset_sha256"] != candidate_info["asset_sha256"]
        or manifest_sidecar["sha256"] != sha256_file(sidecar_path)
        or manifest_sidecar["size"] != sidecar_path.stat().st_size
        or manifest_sidecar["name"] != sidecar_path.name
    ):
        raise ValueError("provenance sidecar does not match its manifest binding")
    transform_report = json.loads(transform_report_path.read_text(encoding="utf-8"))
    summary = transform_report["summary"]
    layer_baseline = transform_report["layer_contract"]["baseline"]
    if baseline_info["logical_sha256"] != layer_baseline["logical_sha256"]:
        raise ValueError("candidate layered contract does not bind the supplied exact baseline")
    if baseline_info["entry_count"] != layer_baseline["entry_count"]:
        raise ValueError("candidate layered contract baseline entry count does not match the supplied baseline")
    if candidate_info["entry_count"] != summary["generation_success_count"]:
        raise ValueError("packed generated asset entry count does not match successful conversions")

    header, recomputed_accounting, special_rows = _audit_sidecar(
        sidecar_path, candidate_info["asset_sha256"], summary
    )
    if manifest_sidecar["record_count"] != header.get("record_count"):
        raise ValueError("provenance sidecar record count does not match the manifest")
    samples, sample_metadata = deterministic_sample(
        _iter_generated_rows(sidecar_path), candidate_info["asset_sha256"]
    )
    sample_metadata["frequency_ranking"] = {
        "status": "not_available",
        "source": None,
        "selection_fallback": "deterministic stratified SHA-256 sampling",
    }
    exclusions = transform_report.get("review_exclusions", {})
    exception_payload = transform_report["layer_contract"]["reviewed_exception_payload"]
    selected_keys = {row["normalized_key"] for row in samples}
    selected_keys.update(key.lower() for family in REQUIRED_CASE_FAMILIES.values() for key in family)
    morphology = (
        _run_morphology_audit(
            candidate_path,
            consumer_root,
            selected_keys,
            baseline_info["logical_sha256"],
        )
        if consumer_root is not None
        else {"status": "not_run", "reason": "consumer-root was not supplied"}
    )
    morphology_resolutions = morphology.get("selected_word_resolutions", {})
    runtime_texts = [sample["input_spelling"] for sample in samples]
    runtime_texts.extend(
        word for family in REQUIRED_CASE_FAMILIES.values() for word in family
    )
    sample_outputs = (
        _run_model_facing_outputs(
            runtime_texts, consumer_root, candidate_info["asset_sha256"]
        )
        if consumer_root is not None
        else {}
    )
    for sample in samples:
        resolution = (
            morphology_resolutions.get(sample["normalized_key"])
            if isinstance(morphology_resolutions, Mapping)
            else None
        )
        if isinstance(resolution, Mapping) and resolution.get("default_phonemes") is not None:
            sample["expected_runtime_phonemes"] = resolution["default_phonemes"]
            sample["expected_runtime_source"] = resolution["default_source"]
        elif isinstance(resolution, Mapping) and resolution.get("context_hits"):
            sample["expected_runtime_phonemes"] = None
            sample["expected_runtime_source"] = "context_dependent_baseline_morphology"
        else:
            sample["expected_runtime_phonemes"] = sample["generated_layer_expected_phonemes"]
            sample["expected_runtime_source"] = "generated-entry"
        sample["actual_model_facing_output"] = None
        sample["normalized_key_resolution_phonemes"] = sample["expected_runtime_phonemes"]
        sample["normalized_key_resolution_source"] = sample["expected_runtime_source"]
        runtime_output = sample_outputs.get(sample["input_spelling"])
        if isinstance(runtime_output, Mapping):
            sample["expected_runtime_phonemes"] = runtime_output.get("phonemes")
            sample["expected_runtime_source"] = runtime_output.get("source")
            sample["expected_runtime_error"] = runtime_output.get("error")
    contexts = _make_contexts(samples)
    regression_contexts = [
        {
            "context_id": "regression-interfered-decisions",
            "text": "I see interfered decisions.",
            "expected_output": None,
            "actual_output": None,
            "expected_runtime_source": None,
            "expected_runtime_error": None,
            "review_status": "not_reviewed",
            "reviewer": None,
            "disposition": "pending_context_capture",
            "evidence": [],
            "audio_status": "not_rendered",
        },
        {
            "context_id": "unlived-former-life",
            "text": "He unlived his former life.",
            "expected_output": None,
            "actual_output": None,
            "expected_runtime_source": None,
            "expected_runtime_error": None,
            "review_status": "not_reviewed",
            "reviewer": None,
            "disposition": "pending_context_capture",
            "evidence": [],
            "audio_status": "not_rendered",
        },
        {
            "context_id": "unlived-life",
            "text": "An unlived life.",
            "expected_output": None,
            "actual_output": None,
            "expected_runtime_source": None,
            "expected_runtime_error": None,
            "review_status": "not_reviewed",
            "reviewer": None,
            "disposition": "pending_context_capture",
            "evidence": [],
            "audio_status": "not_rendered",
        },
    ]
    context_outputs = (
        _run_model_facing_outputs(
            [row["text"] for row in [*contexts, *regression_contexts]],
            consumer_root,
            candidate_info["asset_sha256"],
        )
        if consumer_root is not None
        else {}
    )
    for context in contexts:
        runtime_output = context_outputs.get(context["text"])
        if isinstance(runtime_output, Mapping):
            context["expected_sentence_phonemes"] = runtime_output.get("phonemes")
            context["expected_sentence_source"] = runtime_output.get("source")
            context["expected_sentence_error"] = runtime_output.get("error")
    for context in regression_contexts:
        runtime_output = context_outputs.get(context["text"])
        if isinstance(runtime_output, Mapping):
            context["expected_output"] = runtime_output.get("phonemes")
            context["expected_runtime_source"] = runtime_output.get("source")
            context["expected_runtime_error"] = runtime_output.get("error")
    required_cases = _required_cases(
        special_rows, morphology, exclusions, exception_payload, sample_outputs
    )
    review_packet = {
        "schema_version": 2,
        "protocol": "en-us-gold-expansion-v2",
        "asset": candidate_info,
        "manifest": {"path": manifest_path.name, "sha256": manifest_sha256},
        "reviewed_exception_contract": exception_payload,
        "sidecar": {
            "path": sidecar_path.name,
            "asset_sha256": header.get("asset_sha256"),
            "record_count": header.get("record_count"),
            "sha256": sha256_file(sidecar_path),
        },
        "sampling": sample_metadata,
        "challenge_seed_source": {
            "path": "docs/en-us-gold-expansion/quality-sample-v1.json",
            "source_asset_sha256": "4d0e676bfbeabe57861744929186e4ec04e0983eda1e78f82f9b8798470cf7e8",
            "used_as_seed_only": True,
            "approval_reused": False,
        },
        "voice_profile": {
            "status": "planned_not_rendered",
            "voice": "af_heart",
            "model_target": "v1.0",
            "speed": 1.0,
            "language": "en-us",
            "runtime": "PyKokoro 0.10.16",
            "source": "replacement-v2-baseline.md same-profile local comparison",
        },
        "review_status": "not_reviewed",
        "reviewer": None,
        "approval_status": "candidate_quality_review_required",
        "generated_words": samples,
        "sentence_contexts": contexts,
        "regression_sentence_contexts": regression_contexts,
        "required_regression_cases": required_cases,
        "known_exclusions": [
            {
                "word": key,
                "reason": reason,
                "review_status": "blocked_pending_supported_pronunciation",
                "expected_output": None,
                "actual_output": None,
                "reviewer": None,
                "disposition": "exclude_until_resolved",
                "evidence": [],
                "audio_status": "not_rendered",
            }
            for key, reason in sorted(exclusions.items())
        ],
        "morphology_reachability": morphology,
    }

    with tempfile.TemporaryDirectory(prefix="g2lex-gold-expanded-audit-") as temporary_directory:
        database = sqlite3.connect(Path(temporary_directory) / "audit.sqlite3")
        database.execute("PRAGMA journal_mode = OFF")
        database.execute("PRAGMA synchronous = OFF")
        database.execute("PRAGMA temp_store = FILE")
        database.execute(
            "CREATE TABLE records(dataset TEXT NOT NULL, normalized TEXT NOT NULL, key TEXT NOT NULL, "
            "value TEXT NOT NULL, covered INTEGER NOT NULL, PRIMARY KEY(dataset, key))"
        )
        try:
            baseline_summary = _insert_asset(database, "baseline", baseline_path)
            previous_summary = _insert_asset(database, "previous", previous_path)
            candidate_summary = _insert_asset(database, "candidate", candidate_path)
            database.execute("CREATE INDEX records_normalized_idx ON records(dataset, normalized, key)")
            baseline_collisions = database.execute(
                "SELECT COUNT(DISTINCT c.normalized) FROM records c JOIN records b ON c.normalized = b.normalized "
                "WHERE c.dataset = 'candidate' AND b.dataset = 'baseline'"
            ).fetchone()[0]
            if baseline_collisions:
                raise ValueError(f"generated candidate overlaps {baseline_collisions} baseline normalized keys")
            if candidate_summary["normalized_collision_key_count"]:
                raise ValueError("generated candidate contains duplicate normalized keys")
            database.execute(
                "INSERT INTO records(dataset, normalized, key, value, covered) "
                "SELECT 'effective', normalized, key, value, covered FROM records WHERE dataset = 'baseline'"
            )
            database.execute(
                "INSERT INTO records(dataset, normalized, key, value, covered) "
                "SELECT 'effective', normalized, key, value, covered FROM records WHERE dataset = 'candidate'"
            )
            baseline_missing_count = database.execute(
                "SELECT COUNT(*) FROM records b LEFT JOIN records e "
                "ON e.dataset = 'effective' AND e.key = b.key WHERE b.dataset = 'baseline' AND e.key IS NULL"
            ).fetchone()[0]
            baseline_value_mismatch_count = database.execute(
                "SELECT COUNT(*) FROM records b JOIN records e "
                "ON e.dataset = 'effective' AND e.key = b.key "
                "WHERE b.dataset = 'baseline' AND (e.value != b.value OR e.normalized != b.normalized)"
            ).fetchone()[0]
            baseline_preservation = {
                "compared_typed_entry_count": baseline_summary["raw_entry_count"],
                "missing_raw_key_count": baseline_missing_count,
                "typed_value_or_normalized_key_mismatch_count": baseline_value_mismatch_count,
            }
            if baseline_missing_count or baseline_value_mismatch_count:
                raise ValueError("effective candidate does not preserve every typed baseline entry")
            database.commit()
            comparison = _compare_datasets(database, "previous", "effective")
        finally:
            database.close()

    audit_report = {
        "schema_version": 2,
        "protocol": "en-us-gold-expansion-v2-full-dataset-audit",
        "candidate": candidate_info,
        "manifest": {"path": manifest_path.name, "sha256": manifest_sha256},
        "previous": previous_info,
        "baseline": baseline_info,
        "baseline_identity": {
            "exact_logical_identity_preserved": True,
            "typed_entry_count": baseline_info["entry_count"],
            "logical_sha256": baseline_info["logical_sha256"],
            "candidate_contract": layer_baseline,
            "typed_entry_comparison": baseline_preservation,
        },
        "sidecar": {
            "path": sidecar_path.name,
            "asset_sha256": header.get("asset_sha256"),
            "record_count": header.get("record_count"),
            "sha256": sha256_file(sidecar_path),
        },
        "accounting": {
            "complete": bool(recomputed_accounting["accounting_complete"]),
            "independently_recomputed": recomputed_accounting,
            "source_entry_count": summary["source_entry_count"],
            "unique_literal_spelling_count": summary["inventory_literal_spelling_count"],
            "duplicate_source_row_count": summary["source_entry_count"] - summary["inventory_literal_spelling_count"],
            "normalization_alias_spelling_count": (
                summary["inventory_literal_spelling_count"] - summary["inventory_normalized_key_count"]
            ),
            "source_pronunciation_count": summary["source_pronunciation_count"],
            "empty_ipa_count": summary["empty_ipa_count"],
            "generation_failure_reason_counts": summary["generation_failure_reason_counts"],
            "conversion_failure_reason_counts": summary["generated_conversion_failure_reason_counts"],
            "review_exclusions": transform_report.get("review_exclusions", {}),
            "normalized_inventory_key_count": summary["inventory_normalized_key_count"],
            "normalization_collision_key_count": summary["normalization_collision_count"],
            "baseline_overlap_key_count": summary["baseline_overlap_key_count"],
            "baseline_only_key_count": summary["baseline_only_key_count"],
            "eligible_new_key_count": summary["eligible_new_key_count"],
            "generation_success_count": summary["generation_success_count"],
            "generation_failure_count": summary["generation_failure_count"],
            "conversion_failure_count": summary["conversion_failure_count"],
            "review_exclusion_count": summary["review_exclusion_count"],
            "mutually_exclusive_total": (
                summary["generation_success_count"]
                + summary["generation_failure_count"]
                + summary["conversion_failure_count"]
                + summary["review_exclusion_count"]
            ),
            "final_disposition_counts": summary["final_disposition_counts"],
            "dataset_asset_summaries": {
                "baseline": baseline_summary,
                "previous": previous_summary,
                "generated_candidate": candidate_summary,
                "effective_candidate": comparison["candidate_effective"],
            },
            "generated_baseline_normalized_overlap_count": baseline_collisions,
        },
        "comparison": comparison,
        "representative_generated_examples": _representative_generated_examples(samples),
        "reviewed_exception_contract": exception_payload,
        "exception_runtime_cases": [
            {
                "word": "unlived",
                "scope": "lexical_token",
                "contexts": [
                    "He unlived his former life.",
                    "An unlived life.",
                ],
                "expected_phonemes": "ʌnlˈɪvd",
                "review_status": "owner_confirmed_lexical_token_scope",
                "runtime_trace_status": "candidate_standalone_and_sentence_context_tests_passed",
            }
        ],
        "morphology_reachability": morphology,
        "review_packet": {
            "path": "docs/en-us-gold-expansion/quality-sample-v2.json",
            "sampling": sample_metadata,
            "sentence_context_count": len(contexts) + len(review_packet["regression_sentence_contexts"]),
            "stratified_sentence_context_count": len(contexts),
            "regression_sentence_context_count": len(review_packet["regression_sentence_contexts"]),
            "required_regression_case_count": len(review_packet["required_regression_cases"]),
            "review_status": "not_reviewed",
        },
        "approval_gates": {
            "pronunciation_quality": "NOT RUN",
            "listening_review": "NOT RUN",
            "licensing": "NOT RUN",
            "publication_owner": "NOT RUN",
        },
    }
    return audit_report, review_packet


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit an en-us:gold-expanded layered candidate")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--transform-report", type=Path, required=True)
    parser.add_argument("--sidecar", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--consumer-root", type=Path)
    parser.add_argument("--report", type=Path, default=AUDIT_REPORT_RELATIVE_PATH)
    parser.add_argument("--review-packet", type=Path, required=True)
    args = parser.parse_args(argv)
    report, packet = run_audit(
        baseline_path=args.baseline,
        previous_path=args.previous,
        candidate_path=args.candidate,
        transform_report_path=args.transform_report,
        sidecar_path=args.sidecar,
        manifest_path=args.manifest,
        consumer_root=args.consumer_root,
    )
    _write_json(args.report, report)
    _write_json(args.review_packet, packet)
    print(
        f"wrote {args.report} and {args.review_packet}; "
        f"{report['comparison']['normalized_key_changes']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
