from __future__ import annotations

import argparse
import hashlib
import heapq
import importlib.metadata
import json
import os
import platform
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from g2lex_data.transforms.common import normalize_key

from .cache import GenerationCache
from .fetch_assets import LOCK_PATH, load_lock
from .frontend import NativeFrontend
from .profiles import PROFILES, Profile

SHARD_ALGORITHM = "sha256-prefix-v1"
SHARD_PREFIX = b"g2lex-data:kitten2-shard:v1\0"
GENERATION_POLICY = "kitten2-native-acceptance-v1"
MODEL_TO_PROFILE = {"pico": "v1", "nano": "v1", "mini": "v2"}
DEPENDENCIES = ("kittenml", "misaki", "torch", "transformers", "spacy", "num2words")


def _canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def shard_for(normalized_key: str, shard_count: int) -> int:
    if shard_count < 1:
        raise ValueError("shard_count must be positive")
    digest = hashlib.sha256(SHARD_PREFIX + normalized_key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % shard_count


def runtime_identity() -> dict[str, object]:
    versions: dict[str, str | None] = {}
    for name in DEPENDENCIES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "dependencies": versions,
        "device": "cpu",
    }


def _model_profile(model: str) -> Profile:
    base = PROFILES[MODEL_TO_PROFILE[model]]
    return Profile(
        name=f"{base.name}-{model}",
        dataset_id=base.dataset_id,
        phonemizer_version=base.phonemizer_version,
        model_keys=(model,),
    )


def _run_identity(
    inventory_path: Path,
    inventory_report_path: Path,
    lock: dict[str, Any],
    lock_path: Path,
    shard_count: int,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "inventory_sha256": _sha256(inventory_path),
        "inventory_report_sha256": _sha256(inventory_report_path),
        "lock_sha256": _sha256(lock_path),
        "frontend_commit": lock["reference_frontend"]["commit"],
        "requirements_lock_sha256": lock["reference_frontend"]["requirements_lock_sha256"],
        "models": {
            name: {
                "repository": lock["models"][name]["repository"],
                "revision": lock["models"][name]["revision"],
                "phonemizer_version": lock["models"][name]["phonemizer_version"],
                "vocab_mapping_sha256": lock["models"][name]["vocab_mapping_sha256"],
                "files": {
                    relative: item["sha256"]
                    for relative, item in sorted(lock["models"][name]["files"].items())
                },
            }
            for name in MODEL_TO_PROFILE
        },
        "normalization": "g2lex_data.transforms.common.normalize_key:nfc-lower-v1",
        "generation_policy": GENERATION_POLICY,
        "shard_algorithm": SHARD_ALGORITHM,
        "shard_count": shard_count,
        "runtime": runtime_identity(),
    }


def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as output:
        temporary = Path(output.name)
        output.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def _read_inventory(path: Path) -> Iterator[dict[str, object]]:
    previous: bytes | None = None
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            record = json.loads(line)
            if not isinstance(record, dict):
                raise TypeError(f"invalid inventory record on line {line_number}")
            key = record.get("normalized_key")
            spellings = record.get("literal_spellings")
            categories = record.get("source_evidence_categories")
            source_entry_count = record.get("source_entry_count")
            if not isinstance(key, str) or not isinstance(spellings, list):
                raise TypeError(f"invalid inventory record on line {line_number}")
            if not all(isinstance(item, str) for item in spellings):
                raise ValueError(f"invalid literal spelling on inventory line {line_number}")
            spelling_bytes = [item.encode("utf-8") for item in spellings]
            if spelling_bytes != sorted(set(spelling_bytes)):
                raise ValueError(f"literal spellings are not unique and ordered on line {line_number}")
            if any(normalize_key(item) != key for item in spellings):
                raise ValueError(f"literal spelling does not normalize to its key on line {line_number}")
            if (
                not isinstance(source_entry_count, int)
                or isinstance(source_entry_count, bool)
                or source_entry_count < 1
                or not isinstance(categories, list)
                or not categories
                or not all(isinstance(item, str) and item for item in categories)
                or categories != sorted(set(categories), key=lambda item: item.encode("utf-8"))
            ):
                raise ValueError(f"invalid source accounting on inventory line {line_number}")
            encoded = key.encode("utf-8")
            if previous is not None and encoded <= previous:
                raise ValueError("inventory is not in unique normalized-key UTF-8 byte order")
            previous = encoded
            yield record


def _partition_inventory(inventory_path: Path, run_dir: Path, shard_count: int) -> dict[str, object]:
    input_dir = run_dir / "inputs"
    manifest_path = run_dir / "input-shards.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("shard_count") != shard_count or manifest.get("inventory_sha256") != _sha256(inventory_path):
            raise ValueError("existing input shard manifest does not match the run fingerprint")
        items = manifest.get("shards")
        if isinstance(items, list) and len(items) == shard_count:
            valid = all(
                isinstance(item, dict)
                and item.get("name") == f"shard-{index:04d}.jsonl"
                and (input_dir / str(item["name"])).is_file()
                and _sha256(input_dir / str(item["name"])) == item.get("sha256")
                for index, item in enumerate(items)
            )
            if valid:
                return manifest
    input_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=run_dir) as temporary_dir:
        temporary_root = Path(temporary_dir)
        temporary_inputs = temporary_root / "inputs"
        temporary_inputs.mkdir()
        paths = [temporary_inputs / f"shard-{index:04d}.jsonl" for index in range(shard_count)]
        counts = [0] * shard_count
        with ExitStack() as stack:
            outputs = [stack.enter_context(path.open("wb")) for path in paths]
            for record in _read_inventory(inventory_path):
                index = shard_for(str(record["normalized_key"]), shard_count)
                outputs[index].write(_canonical(record) + b"\n")
                counts[index] += 1
        items = []
        for index, temporary_path in enumerate(paths):
            final_path = input_dir / temporary_path.name
            os.replace(temporary_path, final_path)
            items.append(
                {"name": final_path.name, "sha256": _sha256(final_path), "group_count": counts[index]}
            )
    manifest = {
        "schema_version": 1,
        "inventory_sha256": _sha256(inventory_path),
        "shard_algorithm": SHARD_ALGORITHM,
        "shard_count": shard_count,
        "shards": items,
    }
    _atomic_json(manifest_path, manifest)
    return manifest


def _cached_result_key(
    model: str, input_text: str, identity: dict[str, object], lock: dict[str, Any]
) -> str:
    model_identity = identity["models"][model]
    value = {
        "schema_version": 2,
        "model": model,
        "input_utf8_hex": input_text.encode("utf-8").hex(),
        "run_fingerprint": hashlib.sha256(_canonical(identity)).hexdigest(),
        "frontend_commit": lock["reference_frontend"]["commit"],
        "requirements_lock_sha256": lock["reference_frontend"]["requirements_lock_sha256"],
        "model_identity": model_identity,
        "normalization": identity["normalization"],
        "generation_policy": identity["generation_policy"],
        "runtime": identity["runtime"],
    }
    return hashlib.sha256(_canonical(value)).hexdigest()


def _validate_frontend_result(result: object, input_text: str, vocabulary: dict[str, int]) -> dict[str, object]:
    if not isinstance(result, dict) or result.get("input") != input_text:
        raise ValueError("cached frontend result does not match its exact input")
    if result.get("status") not in {"accepted", "rejected"}:
        raise ValueError("frontend result has an invalid status")
    reasons = result.get("reasons")
    chunks = result.get("chunks")
    if not isinstance(reasons, list) or not all(isinstance(item, str) for item in reasons):
        raise ValueError("frontend result has invalid reason codes")
    if not isinstance(chunks, list) or not all(isinstance(item, str) for item in chunks):
        raise ValueError("frontend result has invalid chunks")
    evidence_lists = ("fallback", "skipped", "dropped", "unsupported_symbols")
    if any(not isinstance(result.get(field), list) for field in evidence_lists):
        raise ValueError("frontend result has invalid diagnostic evidence")
    if not all(isinstance(item, str) for item in result["unsupported_symbols"]):
        raise ValueError("frontend result has invalid unsupported-symbol evidence")
    if result["status"] == "accepted":
        phonemes = result.get("phonemes")
        token_ids = result.get("token_ids")
        if not isinstance(phonemes, str) or not phonemes or not isinstance(token_ids, list):
            raise ValueError("accepted frontend result has no phonemes or token IDs")
        if chunks != [phonemes] or reasons or result.get("reason") is not None:
            raise ValueError("accepted frontend result has inconsistent chunk or reason evidence")
        if result["skipped"] or result["dropped"] or result["unsupported_symbols"]:
            raise ValueError("accepted frontend result contains rejected-input evidence")
        if any(symbol not in vocabulary for symbol in phonemes):
            raise ValueError("accepted frontend result contains symbols outside its vocabulary")
        if token_ids != [vocabulary[symbol] for symbol in phonemes]:
            raise ValueError("accepted frontend result token IDs do not match its phonemes")
    elif not reasons or result.get("reason") != reasons[0] or result.get("phonemes") is not None or result.get("token_ids") is not None:
        raise ValueError("rejected frontend result lacks reasons or has partial phonemes")
    return result


def _spelling_result(
    text: str,
    *,
    model: str,
    frontend: NativeFrontend,
    cache: GenerationCache,
    identity: dict[str, object],
    lock: dict[str, Any],
    attempts: int = 3,
) -> tuple[dict[str, object], bool]:
    cache_key = _cached_result_key(model, text, identity, lock)
    cached = cache.get(cache_key, text)
    if cached is not None:
        return _validate_frontend_result(cached, text, frontend.vocabulary), True
    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            result = frontend.generate(text)
            validated = _validate_frontend_result(result, text, frontend.vocabulary)
            cache.put(cache_key, model, text, validated)
            return validated, False
        except Exception as error:  # noqa: BLE001
            last_error = error
    raise RuntimeError(f"frontend failed after {attempts} attempts for input {text!r}") from last_error


def _read_jsonl(path: Path) -> Iterator[dict[str, object]]:
    with path.open(encoding="utf-8") as source:
        for line in source:
            yield json.loads(line)


def _completion_is_valid(
    output: Path, marker: Path, fingerprint: str, expected_group_count: int
) -> bool:
    if not marker.is_file():
        return False
    record = json.loads(marker.read_text(encoding="utf-8"))
    if record.get("run_fingerprint") != fingerprint:
        raise ValueError(f"shard completion fingerprint mismatch: {marker}")
    return (
        output.is_file()
        and record.get("group_count") == expected_group_count
        and _sha256(output) == record.get("sha256")
    )

def _write_model_shard(
    input_path: Path,
    output_path: Path,
    marker_path: Path,
    *,
    model: str,
    frontend: NativeFrontend,
    cache: GenerationCache,
    identity: dict[str, object],
    lock: dict[str, Any],
) -> dict[str, int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    hits = misses = groups = 0
    with tempfile.NamedTemporaryFile(mode="wb", dir=output_path.parent, delete=False) as output:
        temporary = Path(output.name)
        for group in _read_jsonl(input_path):
            spelling_results = []
            for spelling in group["literal_spellings"]:
                result, cached = _spelling_result(
                    str(spelling),
                    model=model,
                    frontend=frontend,
                    cache=cache,
                    identity=identity,
                    lock=lock,
                )
                hits += int(cached)
                misses += int(not cached)
                spelling_results.append(result)
            record = {
                "normalized_key": group["normalized_key"],
                "literal_spellings": group["literal_spellings"],
                "source_entry_count": group["source_entry_count"],
                "source_evidence_categories": group["source_evidence_categories"],
                "model": model,
                "spelling_results": spelling_results,
            }
            output.write(_canonical(record) + b"\n")
            groups += 1
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, output_path)
    _atomic_json(
        marker_path,
        {"run_fingerprint": hashlib.sha256(_canonical(identity)).hexdigest(), "sha256": _sha256(output_path), "group_count": groups},
    )
    return {"groups": groups, "cache_hits": hits, "cache_misses": misses}


def _merge_profile_records(records: list[dict[str, object]]) -> dict[str, object]:
    if not records:
        raise ValueError("profile has no model results")
    by_model = {str(item["model"]): item["spelling_results"] for item in records}
    spellings = records[0]["literal_spellings"]
    reasons: set[str] = set()
    accepted_values: set[str] = set()
    model_mismatch = False
    spellings_evidence = []
    for spelling_index, spelling in enumerate(spellings):
        model_results = {model: values[spelling_index] for model, values in by_model.items()}
        signatures = {
            (
                result["status"],
                result.get("phonemes"),
                tuple(result.get("token_ids") or []),
                tuple(result["reasons"]),
            )
            for result in model_results.values()
        }
        model_mismatch |= len(signatures) > 1
        for result in model_results.values():
            reasons.update(str(reason) for reason in result["reasons"])
            if result["status"] == "accepted":
                accepted_values.add(str(result["phonemes"]))
        spellings_evidence.append({"input": spelling, "models": model_results})
    if model_mismatch:
        reasons.add("profile_mismatch")
    if len(accepted_values) > 1:
        reasons.add("key_collision")
    if not reasons and len(accepted_values) != 1:
        reasons.add("empty_output")
    accepted = not reasons
    reference_model = "pico" if "pico" in by_model else "mini"
    reference_result = next(
        (result for result in by_model[reference_model] if result.get("status") == "accepted"), None
    )
    return {
        "status": "accepted" if accepted else "rejected",
        "reasons": sorted(reasons),
        "phonemes": next(iter(accepted_values)) if accepted else None,
        "token_ids": reference_result.get("token_ids") if accepted and reference_result else None,
        "spelling_results": spellings_evidence,
    }


def _merge_model_records(records: list[dict[str, object]]) -> dict[str, object]:
    if len(records) != len(MODEL_TO_PROFILE):
        raise ValueError("model shard record is missing or duplicated")
    key = records[0]["normalized_key"]
    spellings = records[0]["literal_spellings"]
    source_entry_count = records[0]["source_entry_count"]
    source_categories = records[0]["source_evidence_categories"]
    if any(
        item["normalized_key"] != key
        or item["literal_spellings"] != spellings
        or item["source_entry_count"] != source_entry_count
        or item["source_evidence_categories"] != source_categories
        for item in records
    ):
        raise ValueError("model shard records have different inventory identities")
    by_model = {str(item["model"]): item for item in records}
    if set(by_model) != set(MODEL_TO_PROFILE):
        raise ValueError("model shard set does not match the locked profile models")
    profile_results = {
        "v1": _merge_profile_records([by_model["pico"], by_model["nano"]]),
        "v2": _merge_profile_records([by_model["mini"]]),
    }
    return {
        "normalized_key": key,
        "literal_spellings": spellings,
        "source_entry_count": source_entry_count,
        "source_evidence_categories": source_categories,
        "profiles": profile_results,
    }


def _merge_model_shards(input_path: Path, model_paths: list[Path], final_path: Path) -> int:
    expected_records = iter(_read_jsonl(input_path))
    model_iterators = [iter(_read_jsonl(path)) for path in model_paths]
    count = 0
    with tempfile.NamedTemporaryFile(mode="wb", dir=final_path.parent, delete=False) as output:
        temporary = Path(output.name)
        while True:
            try:
                expected = next(expected_records)
            except StopIteration:
                expected = None
            rows = []
            for iterator in model_iterators:
                try:
                    rows.append(next(iterator))
                except StopIteration:
                    rows.append(None)
            if expected is None and all(row is None for row in rows):
                break
            if expected is None or any(row is None for row in rows):
                raise ValueError("input and model shards have different record counts")
            for row in rows:
                if any(
                    row[field] != expected[field]
                    for field in (
                        "normalized_key",
                        "literal_spellings",
                        "source_entry_count",
                        "source_evidence_categories",
                    )
                ):
                    raise ValueError("model shard record does not match its inventory group")
            output.write(_canonical(_merge_model_records(rows)) + b"\n")  # type: ignore[arg-type]
            count += 1
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, final_path)
    return count


def _merge_final_shards(paths: list[Path], output_path: Path) -> int:
    def keyed(path: Path) -> Iterator[dict[str, object]]:
        previous: bytes | None = None
        for record in _read_jsonl(path):
            key = str(record["normalized_key"])
            encoded = key.encode("utf-8")
            if previous is not None and encoded <= previous:
                raise ValueError(f"final shard is not strictly ordered: {path}")
            previous = encoded
            yield record

    merged = heapq.merge(*(keyed(path) for path in paths), key=lambda row: str(row["normalized_key"]).encode("utf-8"))
    count = 0
    with tempfile.NamedTemporaryFile(mode="wb", dir=output_path.parent, delete=False) as output:
        temporary = Path(output.name)
        previous: bytes | None = None
        for record in merged:
            encoded = str(record["normalized_key"]).encode("utf-8")
            if previous is not None and encoded <= previous:
                raise ValueError("merged result contains duplicate or unordered normalized keys")
            previous = encoded
            output.write(_canonical(record) + b"\n")
            count += 1
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, output_path)
    return count


def _summary(records: Iterable[dict[str, object]]) -> dict[str, object]:
    profiles = {
        name: {
            "status": Counter(),
            "reasons": Counter(),
            "literal_count": 0,
            "evaluation_count": 0,
            "fallback_count": 0,
        }
        for name in ("v1", "v2")
    }
    category_counts: Counter[str] = Counter()
    for record in records:
        category_counts.update(str(item) for item in record["source_evidence_categories"])
        for name, result in record["profiles"].items():
            profile = profiles[name]
            profile["status"][str(result["status"])] += 1
            profile["reasons"].update(str(reason) for reason in result["reasons"])
            for spelling in result["spelling_results"]:
                profile["literal_count"] += 1
                profile["evaluation_count"] += len(spelling["models"])
                profile["fallback_count"] += int(
                    any(bool(item.get("fallback")) for item in spelling["models"].values())
                )
    summary = {}
    for name, counts in profiles.items():
        status = counts["status"]
        summary[name] = {
            "group_count": sum(status.values()),
            "accepted_group_count": status["accepted"],
            "rejected_group_count": status["rejected"],
            "literal_spelling_count": counts["literal_count"],
            "literal_spelling_evaluation_count": counts["evaluation_count"],
            "policy_excluded_spelling_count": 0,
            "fallback_input_spelling_count": counts["fallback_count"],
            "rejection_reason_group_occurrences": dict(sorted(counts["reasons"].items())),
        }
    summary["source_evidence_category_group_counts"] = dict(sorted(category_counts.items()))
    return summary


def run_production(
    inventory_path: Path,
    output_dir: Path,
    *,
    assets_dir: Path,
    cache_path: Path,
    shard_count: int = 64,
    resume: bool = False,
    lock_path: Path = LOCK_PATH,
    frontend_factory: Callable[[Profile, Path, Path], NativeFrontend] = NativeFrontend,
) -> tuple[dict[str, object], dict[str, object]]:
    if shard_count < 1 or shard_count > 256:
        raise ValueError("shard_count must be between 1 and 256")
    lock = load_lock(lock_path)
    inventory_report_path = inventory_path.parent / "inventory-report.json"
    if not inventory_report_path.is_file():
        raise FileNotFoundError("direct inventory report is required beside inventory.jsonl")
    inventory_report = json.loads(inventory_report_path.read_text(encoding="utf-8"))
    if inventory_report.get("inventory", {}).get("file_sha256") != _sha256(inventory_path):
        raise ValueError("inventory file does not match its provenance report")
    identity = _run_identity(inventory_path, inventory_report_path, lock, lock_path, shard_count)
    fingerprint = hashlib.sha256(_canonical(identity)).hexdigest()
    run_manifest_path = output_dir / "run.json"
    if output_dir.exists():
        if not resume:
            raise FileExistsError(f"run directory exists; pass --resume to verify it: {output_dir}")
        if not run_manifest_path.is_file():
            raise ValueError("cannot resume a run without its identity manifest")
        previous = json.loads(run_manifest_path.read_text(encoding="utf-8"))
        if previous.get("run_fingerprint") != fingerprint or previous.get("identity") != identity:
            raise ValueError("resume refused because the complete run fingerprint differs")
    else:
        output_dir.mkdir(parents=True)
        _atomic_json(run_manifest_path, {"run_fingerprint": fingerprint, "identity": identity})
    input_manifest = _partition_inventory(inventory_path, output_dir, shard_count)
    expected_group_count = sum(int(item["group_count"]) for item in input_manifest["shards"])
    input_dir = output_dir / "inputs"
    results_dir = output_dir / "model-results"
    cache = GenerationCache(cache_path)
    execution: dict[str, object] = {"model_runs": {}, "cache_backend": "sqlite"}
    for model in MODEL_TO_PROFILE:
        profile = _model_profile(model)
        frontend = frontend_factory(profile, assets_dir, lock_path)
        model_dir = results_dir / model
        model_dir.mkdir(parents=True, exist_ok=True)
        started = time.perf_counter()
        totals = Counter()
        for index in range(shard_count):
            shard_name = f"shard-{index:04d}.jsonl"
            source_path = input_dir / shard_name
            result_path = model_dir / shard_name
            marker_path = model_dir / f"shard-{index:04d}.done.json"
            if resume and _completion_is_valid(
                result_path,
                marker_path,
                fingerprint,
                int(input_manifest["shards"][index]["group_count"]),
            ):
                totals["resumed_shards"] += 1
                continue
            shard_result = _write_model_shard(
                source_path,
                result_path,
                marker_path,
                model=model,
                frontend=frontend,
                cache=cache,
                identity=identity,
                lock=lock,
            )
            cache.flush()
            totals.update(shard_result)
        execution["model_runs"][model] = {
            **dict(totals),
            "elapsed_seconds": time.perf_counter() - started,
        }
        del frontend
    cache.close()
    final_shard_dir = output_dir / "final-shards"
    final_shard_dir.mkdir(parents=True, exist_ok=True)
    final_paths = []
    for index in range(shard_count):
        final_path = final_shard_dir / f"shard-{index:04d}.jsonl"
        model_paths = [results_dir / model / final_path.name for model in MODEL_TO_PROFILE]
        _merge_model_shards(input_dir / final_path.name, model_paths, final_path)
        final_paths.append(final_path)
    final_path = output_dir / "results.jsonl"
    group_count = _merge_final_shards(final_paths, final_path)
    summary = _summary(_read_jsonl(final_path))
    if group_count != expected_group_count or any(
        summary[profile]["group_count"] != expected_group_count for profile in ("v1", "v2")
    ):
        raise ValueError("final result accounting does not match inventory group count")
    report = {
        "schema_version": 1,
        "dataset_ids": ["en-us:kitten2-v1", "en-us:kitten2-v2"],
        "run_fingerprint": fingerprint,
        "inventory_sha256": identity["inventory_sha256"],
        "inventory_report_sha256": identity["inventory_report_sha256"],
        "inventory_logical_key_sha256": inventory_report["inventory"]["logical_key_sha256"],
        "generation_policy": GENERATION_POLICY,
        "shard_algorithm": SHARD_ALGORITHM,
        "shard_count": shard_count,
        "summary": summary,
        "result_file": {
            "name": final_path.name,
            "size": final_path.stat().st_size,
            "sha256": _sha256(final_path),
        },
        "quality_status": "independent_review_required",
        "license_status": "review_required_before_publication",
        "publication_authorized": False,
        "artifact_class": "local-review-candidate",
    }
    _atomic_json(output_dir / "transform-report.json", report)
    _atomic_json(output_dir / "execution.json", execution)
    return report, execution


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build complete local Kitten2 generation evidence by deterministic shards.")
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--assets-dir", type=Path, default=Path("build/kitten2/assets"))
    parser.add_argument("--cache", type=Path, default=Path("build/kitten2/production-cache.sqlite3"))
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--lock", type=Path, default=LOCK_PATH)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report, execution = run_production(
            args.inventory,
            args.output_dir,
            assets_dir=args.assets_dir,
            cache_path=args.cache,
            shard_count=args.shards,
            resume=args.resume,
            lock_path=args.lock,
        )
    except (OSError, TypeError, ValueError, RuntimeError, sqlite3.Error, KeyError) as error:
        print(f"kitten2 production: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"report": report, "execution": execution}, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
