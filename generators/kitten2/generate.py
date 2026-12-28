from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

from g2lex_data.common import (
    ASSET_DIR,
    CATALOG_PATH,
    DIST_DIR,
    MANIFEST_DIR,
    REPORT_DIR,
    sha256_file,
)

from .cache import GenerationCache, cache_key
from .fetch_assets import load_lock, verify_assets
from .frontend import NativeFrontend
from .profiles import PROFILES, Profile, get_profile
from .source import WordGroup, load_source_inventory

LOCK_PATH = Path(__file__).with_name("upstream.lock.json")
DEFAULT_ASSETS_DIR = Path("build/kitten2/assets")
DEFAULT_CACHE_PATH = Path("build/kitten2/generation-cache.sqlite3")
DEFAULT_OUTPUT_DIR = Path("build/kitten2/pilot")



def _validate_candidate_output_dir(output_dir: Path, candidate_root: Path) -> Path:
    resolved_output = output_dir.resolve()
    protected_roots = (
        ASSET_DIR,
        MANIFEST_DIR,
        REPORT_DIR,
        DIST_DIR,
        CATALOG_PATH.parent,
        DEFAULT_OUTPUT_DIR,
    )
    for root in protected_roots:
        if resolved_output.is_relative_to(root.resolve()):
            raise ValueError(f"candidate pilot output is not isolated from canonical path: {root}")

    resolved_candidate = candidate_root.resolve()
    if resolved_output.is_relative_to(resolved_candidate) or resolved_candidate.is_relative_to(
        resolved_output
    ):
        raise ValueError("candidate pilot output must be separate from the candidate root")
    if resolved_output.exists():
        raise FileExistsError(f"candidate pilot output directory already exists: {resolved_output}")
    return resolved_output


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as output:
            temp_path = Path(output.name)
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def _frontend_error(input_text: str, error: Exception) -> dict[str, object]:
    return {
        "input": input_text,
        "status": "rejected",
        "reason": "frontend_error",
        "reasons": ["frontend_error"],
        "phonemes": None,
        "chunks": [],
        "token_ids": None,
        "fallback": [],
        "skipped": [],
        "dropped": [],
        "unsupported_symbols": [],
        "error_type": type(error).__name__,
        "error": str(error),
    }


def _spelling_result(
    *,
    input_text: str,
    profile: Profile,
    frontend: NativeFrontend,
    cache: GenerationCache,
    lock: dict[str, Any],
    source_inventory_sha256: str,
) -> tuple[dict[str, object], bool]:
    key = cache_key(
        lock=lock,
        profile=profile,
        input_text=input_text,
        source_inventory_sha256=source_inventory_sha256,
    )
    cached = cache.get(key, input_text)
    if cached is not None:
        return cached, True

    try:
        result = frontend.generate(input_text)
    except Exception as error:  # noqa: BLE001
        return _frontend_error(input_text, error), False
    cache.put(key, profile.name, input_text, result)
    return result, False


def _generate_group(
    group: WordGroup,
    *,
    profile: Profile,
    frontend: NativeFrontend,
    cache: GenerationCache,
    lock: dict[str, Any],
    source_inventory_sha256: str,
) -> tuple[dict[str, object], int, int]:
    spelling_results = []
    cache_hits = 0
    cache_misses = 0
    for spelling in group.spellings:
        result, was_cached = _spelling_result(
            input_text=spelling.text,
            profile=profile,
            frontend=frontend,
            cache=cache,
            lock=lock,
            source_inventory_sha256=source_inventory_sha256,
        )
        cache_hits += int(was_cached)
        cache_misses += int(not was_cached)
        spelling_results.append(
            {
                **result,
                "source_rows": spelling.source_rows,
                "source_pos": list(spelling.source_pos),
            }
        )

    signatures = {
        (result["status"], result.get("phonemes"), tuple(result.get("reasons", [])))
        for result in spelling_results
    }
    reasons = list(
        dict.fromkeys(reason for result in spelling_results for reason in result.get("reasons", []))
    )
    if len(signatures) > 1:
        reasons.append("key_collision")
    accepted_values = {
        str(result["phonemes"]) for result in spelling_results if result.get("status") == "accepted"
    }
    if len(accepted_values) > 1:
        reasons.append("key_collision")
    reasons = list(dict.fromkeys(reasons))
    accepted = not reasons and len(accepted_values) == 1
    record = {
        "profile": profile.name,
        "dataset_id": profile.dataset_id,
        "normalized_key": group.normalized_key,
        "category": group.category,
        "source_row_count": group.source_row_count,
        "source_spellings": [spelling.text for spelling in group.spellings],
        "status": "accepted" if accepted else "rejected",
        "reason": None if accepted else (reasons[0] if reasons else "empty_output"),
        "reasons": reasons if reasons else ([] if accepted else ["empty_output"]),
        "phonemes": next(iter(accepted_values)) if accepted else None,
        "spelling_results": spelling_results,
    }
    return record, cache_hits, cache_misses


def _profile_summary(
    records: list[dict[str, object]], cache_hits: int, cache_misses: int
) -> dict[str, object]:
    status_counts = Counter(str(record["status"]) for record in records)
    reason_counts: Counter[str] = Counter()
    fallback_counts: Counter[str] = Counter()
    fallback_input_count = 0
    skipped_input_count = 0
    dropped_symbol_count = 0
    for record in records:
        for reason in record["reasons"]:
            reason_counts[str(reason)] += 1
        for spelling_result in record["spelling_results"]:
            fallback = spelling_result.get("fallback", [])
            fallback_input_count += int(bool(fallback))
            for event in fallback:
                if isinstance(event, (list, tuple)) and len(event) >= 3:
                    fallback_counts[str(event[2])] += 1
            skipped_input_count += int(bool(spelling_result.get("skipped")))
            dropped_symbol_count += int(bool(spelling_result.get("dropped")))
    return {
        "pilot_key_count": len(records),
        "accepted_key_count": status_counts["accepted"],
        "rejected_key_count": status_counts["rejected"],
        "accepted_key_fraction": status_counts["accepted"] / len(records) if records else 0.0,
        "rejection_reason_key_counts": dict(sorted(reason_counts.items())),
        "fallback_input_count": fallback_input_count,
        "fallback_source_counts": dict(sorted(fallback_counts.items())),
        "skipped_input_key_count": skipped_input_count,
        "dropped_symbol_key_count": dropped_symbol_count,
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
    }


def _compare_profiles(records_by_profile: dict[str, list[dict[str, object]]]) -> dict[str, int]:
    if "v1" not in records_by_profile or "v2" not in records_by_profile:
        return {}
    v1 = {str(record["normalized_key"]): record for record in records_by_profile["v1"]}
    v2 = {str(record["normalized_key"]): record for record in records_by_profile["v2"]}
    counts = Counter()
    for key in sorted(v1.keys() & v2.keys(), key=lambda value: value.encode("utf-8")):
        left, right = v1[key], v2[key]
        left_accepted = left["status"] == "accepted"
        right_accepted = right["status"] == "accepted"
        if left_accepted and right_accepted:
            counts[
                "identical_outputs" if left["phonemes"] == right["phonemes"] else "changed_outputs"
            ] += 1
        elif left_accepted:
            counts["accepted_only_v1"] += 1
        elif right_accepted:
            counts["accepted_only_v2"] += 1
        else:
            counts["rejected_both"] += 1
    return {
        name: counts[name]
        for name in (
            "identical_outputs",
            "changed_outputs",
            "accepted_only_v1",
            "accepted_only_v2",
            "rejected_both",
        )
    }


def _dependency_versions() -> dict[str, str | None]:
    names = ("kittenml", "misaki", "torch", "transformers", "spacy", "num2words")
    versions: dict[str, str | None] = {}
    for name in names:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def run_pilot(
    *,
    profiles: tuple[Profile, ...],
    assets_dir: Path,
    cache_path: Path,
    output_dir: Path,
    pilot_size: int,
    lock_path: Path = LOCK_PATH,
    candidate_root: Path | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    lock = load_lock(lock_path)
    if candidate_root is not None:
        output_dir = _validate_candidate_output_dir(output_dir, candidate_root)
    source_started = time.perf_counter()
    source_metadata, scan = load_source_inventory(
        pilot_size=pilot_size, lock_path=lock_path, candidate_root=candidate_root
    )
    source_scan_seconds = time.perf_counter() - source_started
    for profile in profiles:
        verify_assets(lock, assets_dir, profile.model_keys)
    inventory_sha256 = str(scan.summary["inventory_sha256"])
    cache = GenerationCache(cache_path)
    records_by_profile: dict[str, list[dict[str, object]]] = {}
    profile_summaries: dict[str, dict[str, object]] = {}
    profile_seconds: dict[str, float] = {}

    for profile in profiles:
        profile_started = time.perf_counter()
        frontend = NativeFrontend(profile, assets_dir, lock_path)
        records = []
        cache_hits = 0
        cache_misses = 0
        for group in scan.selected_groups:
            record, hits, misses = _generate_group(
                group,
                profile=profile,
                frontend=frontend,
                cache=cache,
                lock=lock,
                source_inventory_sha256=inventory_sha256,
            )
            records.append(record)
            cache_hits += hits
            cache_misses += misses
        profile_seconds[profile.name] = time.perf_counter() - profile_started
        records_by_profile[profile.name] = records
        profile_summaries[profile.name] = {
            "dataset_id": profile.dataset_id,
            "phonemizer_version": profile.phonemizer_version,
            "model_keys": list(profile.model_keys),
            **_profile_summary(records, cache_hits, cache_misses),
        }
        payload = "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
            for record in records
        )
        _atomic_write(output_dir / f"pilot-{profile.name}.jsonl", payload)

    cache.close()
    report = {
        "schema_version": 1,
        "upstream": {
            "repository": lock["reference_frontend"]["repository"],
            "commit": lock["reference_frontend"]["commit"],
            "lock_sha256": sha256_file(lock_path),
            "requirements_lock_sha256": lock["reference_frontend"]["requirements_lock_sha256"],
            "generator_schema_version": lock["generator_schema_version"],
        },
        "source": source_metadata,
        "source_artifact_class": source_metadata.get("artifact_class", "canonical"),
        "source_inventory": scan.summary,
        "profiles": profile_summaries,
        "v1_v2_comparison": _compare_profiles(records_by_profile),
        "reference_parity": "independent_validation_pending",
        "publication_authorized": False,
    }
    execution = {
        "source_scan_seconds": source_scan_seconds,
        "profile_generation_seconds": profile_seconds,
        "dependency_versions": _dependency_versions(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "source": source_metadata,
        "source_artifact_class": source_metadata.get("artifact_class", "canonical"),
        "device": "cpu",
        "cache_backend": "sqlite",
    }
    _atomic_write(
        output_dir / "pilot-report.json",
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
    )
    _atomic_write(
        output_dir / "pilot-execution.json",
        json.dumps(execution, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
    )
    return report, execution


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a deterministic KittenTTS 2 pilot only.")
    parser.add_argument("--lock", type=Path, default=LOCK_PATH)
    parser.add_argument("--assets-dir", type=Path, default=DEFAULT_ASSETS_DIR)
    parser.add_argument(
        "--candidate-root",
        type=Path,
        help="explicitly use a verified local noncanonical candidate root",
    )
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--pilot-size", type=int, default=1000)
    parser.add_argument("--profile", choices=tuple(PROFILES), action="append")
    parser.add_argument(
        "--verify-source-only",
        action="store_true",
        help="verify the selected canonical or explicitly selected candidate source without loading KittenTTS",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.verify_source_only:
            source_metadata, scan = load_source_inventory(
                pilot_size=0, lock_path=args.lock, candidate_root=args.candidate_root
            )
            print(
                json.dumps(
                    {"verified": True, "source": source_metadata, "inventory": scan.summary},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if not 1 <= args.pilot_size <= 1000:
            raise ValueError("pilot-size must be between 1 and 1000")
        names = tuple(args.profile or PROFILES)
        if len(set(names)) != len(names):
            raise ValueError("profile may be selected only once")
        profiles = tuple(get_profile(name) for name in names)
        report, execution = run_pilot(
            profiles=profiles,
            assets_dir=args.assets_dir,
            cache_path=args.cache,
            output_dir=args.output_dir,
            pilot_size=args.pilot_size,
            lock_path=args.lock,
            candidate_root=args.candidate_root,
        )
    except (OSError, ValueError, RuntimeError, ImportError, sqlite3.Error, KeyError) as error:
        print(f"kitten2 pilot: {error}", file=sys.stderr)
        return 1

    print(json.dumps({"profiles": report["profiles"], "execution": execution}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
