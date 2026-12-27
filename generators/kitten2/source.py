from __future__ import annotations

import hashlib
import heapq
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import g2lex
from lexhint import Lexicon as LexHintLexicon

from g2lex_data.common import ASSET_DIR, MANIFEST_DIR, REPORT_DIR, sha256_file
from g2lex_data.config import AssetConfig, load_config
from g2lex_data.espeak import stable_identity_fingerprint, versions_compatible
from g2lex_data.sources import resolve_source
from g2lex_data.transforms.common import normalize_key

from .fetch_assets import load_lock

SPEC_SOURCE_ID = "en-us:gold-extended"
REGISTERED_SOURCE_ID = "en-us:gold-expanded"
CATEGORY_ORDER = (
    "simple_word",
    "name",
    "contraction",
    "compound",
    "acronym",
    "numeric_mixed",
    "multiword",
    "unsupported_input",
)
PILOT_SELECTION_POLICY = "stratified-sha256-v1"
PILOT_SELECTION_PREFIX = b"g2lex-data:kitten2-pilot:v1\0"


@dataclass(frozen=True, slots=True)
class InputSpelling:
    text: str
    source_rows: int
    source_pos: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WordGroup:
    normalized_key: str
    category: str
    spellings: tuple[InputSpelling, ...]

    @property
    def source_row_count(self) -> int:
        return sum(spelling.source_rows for spelling in self.spellings)


@dataclass(frozen=True, slots=True)
class InventoryScan:
    summary: dict[str, object]
    selected_groups: tuple[WordGroup, ...]


def _classify(word: str, source_pos: tuple[str, ...]) -> str:
    if (
        not word.strip()
        or any(unicodedata.category(char) == "Cc" for char in word)
        or not any(char.isalpha() or char.isdigit() for char in word)
    ):
        return "unsupported_input"
    if any(char.isspace() for char in word):
        return "multiword"
    if any(char.isdigit() for char in word):
        return "numeric_mixed"
    if any(char in "'’ʼ" for char in word):
        return "contraction"
    if any(char in "-‐‑‒–—" for char in word):
        return "compound"
    if "acronym" in source_pos:
        return "acronym"
    if any(
        pos.casefold().replace("_", " ") in {"name", "proper noun", "proper name", "propn"}
        for pos in source_pos
    ):
        return "name"
    return "simple_word"


def _lexhint_labels(source_path: Path) -> dict[str, set[str]]:
    labels: dict[str, set[str]] = {}
    lexicon = LexHintLexicon.from_path(source_path, language="en")
    for entry in lexicon.iter_entries():
        word = entry.word
        key = normalize_key(word)
        pos = entry.pos.casefold().replace("_", " ") if isinstance(entry.pos, str) else ""
        if pos in {"name", "proper noun", "proper name", "propn"}:
            labels.setdefault(key, set()).add(pos)
        letters = [char for char in word if char.isalpha()]
        if len(letters) > 1 and all(char.isupper() for char in letters):
            labels.setdefault(key, set()).add("acronym")
    return labels


def iter_word_groups(
    words: Iterable[str], source_labels: dict[str, set[str]] | None = None
) -> Iterator[WordGroup]:
    labels = source_labels or {}
    grouped: dict[str, list[InputSpelling]] = {}
    previous_key_bytes: bytes | None = None
    for word in words:
        if not isinstance(word, str):
            raise TypeError("gold-expanded source contains a non-string key")
        key_bytes = word.encode("utf-8")
        if previous_key_bytes is not None and key_bytes <= previous_key_bytes:
            raise ValueError("gold-expanded source keys are not in unique UTF-8 byte order")
        previous_key_bytes = key_bytes
        key = normalize_key(word)
        grouped.setdefault(key, []).append(InputSpelling(word, 1, ()))

    for key in sorted(grouped, key=lambda value: value.encode("utf-8")):
        source_pos = tuple(sorted(labels.get(key, ()), key=lambda value: value.encode("utf-8")))
        spellings = tuple(
            InputSpelling(spelling.text, spelling.source_rows, source_pos)
            for spelling in sorted(
                grouped[key], key=lambda item: item.text.encode("utf-8")
            )
        )
        yield WordGroup(key, _classify(key, source_pos), spellings)

def _rank_group(group: WordGroup) -> tuple[int, bytes]:
    key_bytes = group.normalized_key.encode("utf-8")
    digest = hashlib.sha256(PILOT_SELECTION_PREFIX + key_bytes).digest()
    return int.from_bytes(digest, "big"), key_bytes


def _add_candidate(
    heaps: dict[str, list[tuple[int, bytes, WordGroup]]], group: WordGroup, limit: int
) -> None:
    rank, key_bytes = _rank_group(group)
    heap = heaps[group.category]
    inverse_key = bytes(255 - byte for byte in key_bytes)
    item = (-rank, inverse_key, group)
    if len(heap) < limit:
        heapq.heappush(heap, item)
        return

    worst_rank = -heap[0][0]
    worst_key = bytes(255 - byte for byte in heap[0][1])
    if rank < worst_rank or (rank == worst_rank and key_bytes < worst_key):
        heapq.heapreplace(heap, item)


def _selected_candidates(
    heaps: dict[str, list[tuple[int, bytes, WordGroup]]], size: int
) -> tuple[WordGroup, ...]:
    if size == 0:
        return ()
    base, remainder = divmod(size, len(CATEGORY_ORDER))
    selected: dict[str, WordGroup] = {}
    candidates: list[tuple[int, bytes, WordGroup]] = []
    for index, category in enumerate(CATEGORY_ORDER):
        category_candidates = [
            (-negative_rank, bytes(255 - byte for byte in inverse_key), group)
            for negative_rank, inverse_key, group in heaps[category]
        ]
        category_candidates.sort(key=lambda item: (item[0], item[1]))
        quota = base + int(index < remainder)
        for _rank, _key_bytes, group in category_candidates[:quota]:
            selected[group.normalized_key] = group
        candidates.extend(category_candidates[quota:])

    remaining = size - len(selected)
    candidates.sort(key=lambda item: (item[0], item[1]))
    for _rank, _key_bytes, group in candidates:
        if remaining <= 0:
            break
        if group.normalized_key in selected:
            continue
        selected[group.normalized_key] = group
        remaining -= 1

    return tuple(sorted(selected.values(), key=lambda group: group.normalized_key.encode("utf-8")))


def scan_inventory(
    words: Iterable[str],
    pilot_size: int = 1000,
    source_labels: dict[str, set[str]] | None = None,
) -> InventoryScan:
    if not 0 <= pilot_size <= 1000:
        raise ValueError("pilot_size must be between 0 and 1000")

    digest = hashlib.sha256()
    counts: Counter[str] = Counter()
    heaps: dict[str, list[tuple[int, bytes, WordGroup]]] = {
        category: [] for category in CATEGORY_ORDER
    }
    source_entry_count = 0
    unique_literal_input_count = 0
    normalized_key_count = 0

    for group in iter_word_groups(words, source_labels):
        counts[group.category] += 1
        normalized_key_count += 1
        source_entry_count += group.source_row_count
        unique_literal_input_count += len(group.spellings)
        for spelling in group.spellings:
            encoded = spelling.text.encode("utf-8")
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
            digest.update(spelling.source_rows.to_bytes(8, "big"))
        if pilot_size:
            _add_candidate(heaps, group, pilot_size)

    selected = _selected_candidates(heaps, pilot_size)
    summary = {
        "selection_policy": PILOT_SELECTION_POLICY,
        "pilot_size_requested": pilot_size,
        "source_entry_count": source_entry_count,
        "unique_literal_input_count": unique_literal_input_count,
        "duplicate_source_row_count": source_entry_count - unique_literal_input_count,
        "normalized_key_count": normalized_key_count,
        "normalized_collision_count": unique_literal_input_count - normalized_key_count,
        "inventory_sha256": digest.hexdigest(),
        "category_key_counts": {
            category: counts[category] for category in CATEGORY_ORDER if counts[category]
        },
        "pilot_selected_key_count": len(selected),
        "pilot_selected_literal_input_count": sum(len(group.spellings) for group in selected),
        "pilot_selected_category_counts": dict(
            sorted(Counter(group.category for group in selected).items())
        ),
    }
    return InventoryScan(summary, selected)


def source_record(lock_path: Path | None = None) -> tuple[AssetConfig, dict[str, object]]:
    lock_path = lock_path or Path(__file__).with_name("upstream.lock.json")
    lock = load_lock(lock_path)
    expected = lock["source_dataset"]
    if expected["id"] != REGISTERED_SOURCE_ID:
        raise ValueError("gold-expanded source id differs from upstream lock")
    record = load_config().asset(REGISTERED_SOURCE_ID)
    if record.source_sha256 != expected["source_sha256"]:
        raise ValueError("registered gold-expanded source hash differs from upstream lock")
    if record.source_size != expected["source_size"]:
        raise ValueError("registered gold-expanded source size differs from upstream lock")
    if record.revision != expected["source_version"]:
        raise ValueError("registered gold-expanded source version differs from upstream lock")
    if record.source_provider != "lexhint":
        raise ValueError("registered gold-expanded source is not a LexHint dataset")

    resolved = resolve_source(record)
    if (
        resolved.metadata.get("sqlite_sha256") != expected["source_sha256"]
        or resolved.metadata.get("dataset_version") != expected["source_version"]
        or resolved.metadata.get("sqlite_size") != expected["source_size"]
    ):
        raise ValueError("resolved gold-expanded source identity differs from upstream lock")

    return record, {
        "requested_spec_source_id": SPEC_SOURCE_ID,
        "registered_asset_id": record.id,
        "source_id": record.source_id,
        "source_provider": record.source_provider,
        "source_format": record.source_format,
        "source_version": record.revision,
        "source_sha256": record.source_sha256,
        "source_size": record.source_size,
        "source_url": record.source_url,
        "license_expression": record.license_expression,
        "license_url": record.license_url,
        "attribution": record.attribution,
        "transform": record.transform,
        "lexhint_release_asset_sha256": resolved.metadata.get("release_asset_sha256"),
        "lexhint_version": resolved.metadata.get("lexhint_version"),
        "lexhint_release_tag": resolved.metadata.get("release_tag"),
        "lexhint_source_path": str(resolved.path),
    }


def _candidate_directories(
    candidate_root: Path,
) -> tuple[Path, Path, Path, Path]:
    root = candidate_root.expanduser().resolve()
    canonical_paths = (ASSET_DIR.resolve(), MANIFEST_DIR.resolve(), REPORT_DIR.resolve())
    if any(
        root == path or root.is_relative_to(path) or path.is_relative_to(root)
        for path in canonical_paths
    ):
        raise ValueError("candidate root must be isolated from canonical build directories")
    return root, root / "assets", root / "manifests", root / "reports"


def _validate_candidate_report(
    report: dict[str, object],
    record: AssetConfig,
    resolved: dict[str, object],
    transform_inputs: dict[str, object],
) -> dict[str, object]:
    runtime = report.get("generator_runtime")
    runtime_identity = runtime.get("runtime_identity") if isinstance(runtime, dict) else None
    stable_identity = runtime.get("stable_identity") if isinstance(runtime, dict) else None
    generator = report.get("generator")
    report_source = report.get("source")
    if not all(
        isinstance(value, dict)
        for value in (runtime, runtime_identity, stable_identity, generator, report_source)
    ):
        raise ValueError("candidate transform report is missing runtime, generator or source identity")

    expected_version = transform_inputs.get("espeak_expected_version")
    expected_revision = transform_inputs.get("espeak_git_revision")
    expected_library = transform_inputs.get("espeak_library_sha256")
    expected_data = transform_inputs.get("espeak_data_sha256")
    if not all(
        isinstance(value, str) and value
        for value in (expected_version, expected_revision, expected_library, expected_data)
    ):
        raise ValueError("registered expansion transform has incomplete eSpeak identity")

    runtime_version = runtime.get("version")
    actual_library = runtime.get("library_sha256")
    actual_data = runtime.get("data_sha256")
    runtime_revision = expected_revision if actual_library == expected_library else None
    if (
        not isinstance(runtime_version, str)
        or not versions_compatible(runtime_version, expected_version)
        or not isinstance(actual_library, str)
        or len(actual_library) != 64
        or any(char not in "0123456789abcdef" for char in actual_library)
        or not isinstance(actual_data, str)
        or len(actual_data) != 64
        or any(char not in "0123456789abcdef" for char in actual_data)
        or runtime_identity.get("engine_version") != runtime_version
        or runtime_identity.get("library_sha256") != actual_library
        or runtime_identity.get("data_sha256") != actual_data
        or runtime_identity.get("expected_library_sha256") != expected_library
        or runtime_identity.get("expected_data_sha256") != expected_data
        or runtime_identity.get("upstream_revision") != runtime_revision
        or stable_identity.get("engine_version") != runtime_version
        or stable_identity.get("library_sha256") != actual_library
        or stable_identity.get("data_sha256") != actual_data
        or stable_identity.get("upstream_revision") != runtime_revision
        or runtime.get("source_revision") != runtime_revision
    ):
        raise ValueError("candidate transform report has inconsistent actual eSpeak identity")

    fingerprint = stable_identity_fingerprint(stable_identity)
    if runtime.get("stable_identity_sha256") != fingerprint:
        raise ValueError("candidate transform report stable runtime fingerprint differs")

    expected_generator = {
        "name": "eSpeak-NG",
        "version": expected_version,
        "source_revision": expected_revision,
        "library_sha256": expected_library,
        "data_sha256": expected_data,
        "voice": transform_inputs.get("espeak_voice"),
        "output_mode": "ipa",
    }
    if any(generator.get(key) != value for key, value in expected_generator.items()):
        raise ValueError("candidate transform report generator differs from registered inputs")
    expected_source = {
        "sqlite_sha256": resolved.get("source_sha256"),
        "sqlite_size": resolved.get("source_size"),
        "dataset_version": resolved.get("source_version"),
        "release_asset_sha256": resolved.get("lexhint_release_asset_sha256"),
    }
    if any(report_source.get(key) != value for key, value in expected_source.items()):
        raise ValueError("candidate transform report source differs from the registered source")

    configured_review_status = {
        "quality_status": str(
            transform_inputs.get("quality_review_status", "sample_review_pending")
        ).strip(),
        "license_status": str(
            transform_inputs.get(
                "license_review_status", "upstream_review_required_before_publication"
            )
        ).strip(),
    }
    if (
        report.get("artifact_class") != "noncanonical-runtime-candidate"
        or report.get("candidate_for") != record.id
        or report.get("runtime_policy") != "candidate"
        or report.get("publication_authorized") is not False
        or report.get("configured_review_status") != configured_review_status
        or report.get("quality_status") != "candidate_quality_review_required"
        or report.get("license_status")
        != "candidate_license_review_required_before_publication"
    ):
        raise ValueError("candidate transform report is missing noncanonical review status")

    return {
        "version": runtime_version,
        "upstream_revision": runtime_revision,
        "library_sha256": actual_library,
        "data_sha256": actual_data,
        "stable_identity_sha256": fingerprint,
        "expected_library_sha256": expected_library,
        "expected_data_sha256": expected_data,
    }


def load_source_inventory(
    pilot_size: int = 1000,
    lock_path: Path | None = None,
    candidate_root: Path | None = None,
) -> tuple[dict[str, object], InventoryScan]:
    record, resolved = source_record(lock_path)
    transform_inputs = record.transform_inputs or {}
    lexhint_source_path = Path(str(resolved.pop("lexhint_source_path")))
    is_candidate = candidate_root is not None
    if is_candidate:
        candidate_root, asset_dir, manifest_dir, report_dir = _candidate_directories(
            candidate_root
        )
    else:
        asset_dir, manifest_dir, report_dir = ASSET_DIR, MANIFEST_DIR, REPORT_DIR

    manifest_path = manifest_dir / record.manifest_name
    asset_path = asset_dir / record.asset_name
    if not manifest_path.is_file() or not asset_path.is_file():
        if is_candidate:
            missing = [
                path.name for path in (manifest_path, asset_path) if not path.is_file()
            ]
            raise FileNotFoundError(
                "noncanonical candidate is incomplete; missing " + ", ".join(missing)
            )
        raise FileNotFoundError(
            "canonical en-us:gold-expanded build is missing; build it with "
            "`uv run --extra expansion g2lex-data build --id en-us:gold-expanded` "
            "in the pinned eSpeak build environment"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("id") != record.id:
        raise ValueError("gold-expanded manifest id differs from the registered asset")
    if is_candidate:
        if (
            manifest.get("artifact_class") != "noncanonical-runtime-candidate"
            or manifest.get("candidate_for") != record.id
            or manifest.get("canonical_publication") is not False
            or manifest.get("publication_authorized") is not False
        ):
            raise ValueError("candidate manifest is missing its noncanonical publication guard")
    elif (
        manifest.get("artifact_class") == "noncanonical-runtime-candidate"
        or manifest.get("candidate_for") is not None
        or manifest.get("canonical_publication") is False
        or manifest.get("publication_authorized") is False
    ):
        raise ValueError("candidate artifact requires explicit --candidate-root")

    manifest_source = manifest.get("source")
    manifest_transform = manifest.get("transform")
    manifest_asset = manifest.get("asset")
    if not isinstance(manifest_source, dict) or not isinstance(manifest_transform, dict):
        raise TypeError("gold-expanded manifest is missing source or transform metadata")
    if not isinstance(manifest_asset, dict):
        raise TypeError("gold-expanded manifest is missing asset metadata")
    if (
        manifest_source.get("sha256") != resolved["source_sha256"]
        or manifest_source.get("revision") != resolved["lexhint_release_tag"]
        or manifest_source.get("size") != resolved["source_size"]
        or manifest_source.get("id") != record.source_id
        or manifest_source.get("provider_type") != record.source_provider
    ):
        raise ValueError("gold-expanded manifest source identity differs from upstream lock")
    if (
        manifest_transform.get("id") != record.transform
        or manifest_transform.get("inputs") != record.transform_inputs
    ):
        raise ValueError("gold-expanded manifest transform differs from the registered transform")

    transform_report_path = report_dir / f"{record.slug}.transform-report.json"
    if not transform_report_path.is_file():
        raise FileNotFoundError(
            f"gold-expanded transform report is missing: {transform_report_path.name}"
        )
    transform_report = json.loads(transform_report_path.read_text(encoding="utf-8"))
    transform_summary = transform_report.get("summary")
    if (
        transform_report.get("transform") != record.transform
        or sha256_file(transform_report_path) != manifest_transform.get("report_sha256")
        or (is_candidate and manifest_transform.get("report_name") != transform_report_path.name)
        or not isinstance(transform_summary, dict)
    ):
        raise ValueError("gold-expanded transform report differs from its manifest")

    generator_runtime = transform_report.get("generator_runtime")
    candidate_runtime = None
    if is_candidate:
        candidate_runtime = _validate_candidate_report(
            transform_report, record, resolved, transform_inputs
        )
    else:
        expected_runtime_version = str(transform_inputs["espeak_expected_version"])
        expected_runtime = {
            "source_revision": transform_inputs["espeak_git_revision"],
            "library_sha256": transform_inputs["espeak_library_sha256"],
            "data_sha256": transform_inputs["espeak_data_sha256"],
        }
        runtime_version = (
            generator_runtime.get("version") if isinstance(generator_runtime, dict) else None
        )
        if (
            not isinstance(generator_runtime, dict)
            or not isinstance(runtime_version, str)
            or not versions_compatible(runtime_version, expected_runtime_version)
            or any(generator_runtime.get(key) != value for key, value in expected_runtime.items())
        ):
            raise ValueError("gold-expanded transform report differs from its manifest")

    try:
        source_entry_count = int(transform_summary["source_entry_count"])
        literal_key_count = int(transform_summary["literal_key_count"])
        normalized_key_count = int(transform_summary["normalized_key_count"])
        legacy_only_key_count = int(transform_summary["legacy_only_key_count"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("gold-expanded transform report is missing inventory counts") from error
    if not source_entry_count >= literal_key_count >= normalized_key_count:
        raise ValueError("gold-expanded transform inventory counts are inconsistent")
    source_accounting = {
        "source_entry_count": source_entry_count,
        "unique_literal_input_count": literal_key_count,
        "duplicate_source_row_count": source_entry_count - literal_key_count,
        "normalized_key_count": normalized_key_count,
        "normalized_collision_count": literal_key_count - normalized_key_count,
        "legacy_only_key_count": legacy_only_key_count,
    }
    if manifest_asset.get("filename") != record.asset_name:
        raise ValueError("gold-expanded manifest asset filename differs from the registry")

    asset_sha256 = sha256_file(asset_path)
    asset_size = asset_path.stat().st_size
    if manifest_asset.get("sha256") != asset_sha256 or manifest_asset.get("size") != asset_size:
        message = "candidate asset differs from its manifest" if is_candidate else (
            "gold-expanded asset differs from its canonical build manifest"
        )
        raise ValueError(message)
    asset_inspection = None
    if is_candidate:
        asset_inspection = g2lex.inspect_file(asset_path)
        if (
            manifest_asset.get("logical_sha256") != asset_inspection.get("logical_sha256")
            or manifest_asset.get("entry_count") != asset_inspection.get("entry_count")
        ):
            raise ValueError("candidate asset logical identity differs from its manifest")
        if (
            manifest_transform.get("quality_status") != "candidate_quality_review_required"
            or manifest_transform.get("license_status")
            != "candidate_license_review_required_before_publication"
        ):
            raise ValueError("candidate manifest is missing candidate review status")
    else:
        expected_asset_sha256 = load_lock(lock_path)["source_dataset"].get(
            "canonical_asset_sha256"
        )
        if expected_asset_sha256 and asset_sha256 != expected_asset_sha256:
            raise ValueError("gold-expanded canonical asset hash differs from upstream lock")

    with g2lex.open(asset_path) as lexicon:
        expected_entry_count = int(manifest_asset["entry_count"])
        if len(lexicon) != expected_entry_count:
            raise ValueError("gold-expanded asset key count differs from its build manifest")
        source_labels = _lexhint_labels(lexhint_source_path)
        scan = scan_inventory(iter(lexicon), pilot_size=pilot_size, source_labels=source_labels)

    if scan.summary["source_entry_count"] != expected_entry_count:
        raise ValueError(
            "gold-expanded source inventory count mismatch: "
            f"expected {expected_entry_count}, got {scan.summary['source_entry_count']}"
        )
    resolved.update(
        {
            "gold_expanded_source_accounting": source_accounting,
            "lexhint_schema_version": str(transform_inputs["lexhint_schema_version"]),
            "lexhint_entry_count": int(transform_inputs["lexhint_entry_count"]),
        }
    )
    if is_candidate:
        resolved.update(
            {
                "artifact_class": "noncanonical-runtime-candidate",
                "publication_authorized": False,
                "candidate_for": record.id,
                "candidate_root": str(candidate_root),
                "candidate_data_version": manifest.get("data_version"),
                "candidate_asset_name": record.asset_name,
                "candidate_asset_sha256": asset_sha256,
                "candidate_asset_size": asset_size,
                "candidate_asset_logical_sha256": manifest_asset.get("logical_sha256"),
                "candidate_asset_entry_count": expected_entry_count,
                "candidate_manifest_sha256": sha256_file(manifest_path),
                "candidate_transform_id": manifest_transform.get("id"),
                "candidate_transform_report_name": transform_report_path.name,
                "candidate_transform_report_sha256": sha256_file(transform_report_path),
                "candidate_transform_quality_status": manifest_transform.get("quality_status"),
                "candidate_transform_license_status": manifest_transform.get("license_status"),
                "candidate_generator_runtime": candidate_runtime,
            }
        )
    else:
        resolved.update(
            {
                "canonical_asset_name": record.asset_name,
                "canonical_asset_sha256": asset_sha256,
                "canonical_asset_size": asset_size,
                "canonical_asset_logical_sha256": manifest_asset.get("logical_sha256"),
                "canonical_asset_entry_count": expected_entry_count,
                "canonical_asset_data_version": manifest.get("data_version"),
                "canonical_transform_id": manifest_transform.get("id"),
                "canonical_transform_report_sha256": manifest_transform.get("report_sha256"),
                "canonical_transform_quality_status": manifest_transform.get("quality_status"),
                "canonical_transform_license_status": manifest_transform.get("license_status"),
                "gold_expanded_generator_runtime": generator_runtime,
                "canonical_manifest_sha256": sha256_file(manifest_path),
            }
        )
    return resolved, scan
