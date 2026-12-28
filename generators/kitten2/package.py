from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import g2lex

PROFILE_IDS = {"v1": "en-us:kitten2-v1", "v2": "en-us:kitten2-v2"}
PHONEME_ENCODINGS = {"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"}

CMUDICT_LICENSE_PATH = Path(__file__).with_name("CMUDICT-LICENSE.txt")
UPSTREAM_LOCK_PATH = Path(__file__).with_name("upstream.lock.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()



def _copy_cmudict_notice(notices_dir: Path, output_dir: Path) -> dict[str, str]:
    lock = json.loads(UPSTREAM_LOCK_PATH.read_text(encoding="utf-8"))
    expected_sha256 = lock["license_review"]["cmudict_notice"]["sha256"]
    if _sha256(CMUDICT_LICENSE_PATH) != expected_sha256:
        raise ValueError("CMUdict license file does not match the pinned notice")
    target = notices_dir / "CMUDICT-LICENSE.txt"
    shutil.copyfile(CMUDICT_LICENSE_PATH, target)
    if _sha256(target) != expected_sha256:
        raise ValueError("packaged CMUdict license does not match the pinned notice")
    return {"path": str(target.relative_to(output_dir)), "sha256": expected_sha256}

def _atomic_json(path: Path, value: object) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as output:
        temporary = Path(output.name)
        output.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def _records(path: Path) -> Iterator[dict[str, Any]]:
    previous: bytes | None = None
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            record = json.loads(line)
            if not isinstance(record, dict) or not isinstance(record.get("normalized_key"), str):
                raise TypeError(f"invalid generation result at line {line_number}")
            encoded = record["normalized_key"].encode("utf-8")
            if previous is not None and encoded <= previous:
                raise ValueError("generation results are not uniquely ordered by normalized key")
            previous = encoded
            yield record


def _profile_result(record: dict[str, Any], profile: str) -> dict[str, Any]:
    profiles = record.get("profiles")
    if not isinstance(profiles, dict):
        raise TypeError("generation result profiles must be an object")
    if profile not in profiles:
        raise ValueError(f"generation result is missing profile {profile}")
    result = profiles[profile]
    if not isinstance(result, dict):
        raise TypeError(f"generation result profile {profile} must be an object")
    if result.get("status") not in {"accepted", "rejected"}:
        raise ValueError(f"generation result has invalid {profile} disposition")
    return result


def _write_input_map(results_path: Path, input_path: Path, profile: str) -> tuple[int, Counter[str]]:
    accepted = 0
    status_counts: Counter[str] = Counter()
    with input_path.open("w", encoding="utf-8", newline="\n") as output:
        output.write("{")
        first = True
        for record in _records(results_path):
            result = _profile_result(record, profile)
            status_counts[str(result["status"])] += 1
            if result["status"] != "accepted":
                continue
            key = record["normalized_key"]
            phonemes = result.get("phonemes")
            if not key or not isinstance(phonemes, str) or not phonemes:
                raise ValueError(f"accepted {profile} result has an empty key or phoneme value")
            if not isinstance(result.get("token_ids"), list):
                raise TypeError(f"accepted {profile} result is missing token IDs")
            if not first:
                output.write(",")
            output.write(
                json.dumps(key, ensure_ascii=False)
                + ":"
                + json.dumps(phonemes, ensure_ascii=False)
            )
            first = False
            accepted += 1
        output.write("}\n")
        output.flush()
        os.fsync(output.fileno())
    return accepted, status_counts


def _verify_reader(
    results_path: Path,
    asset_path: Path,
    profile: str,
    accepted_count: int,
    dataset_id: str,
    phoneme_encoding: str,
) -> None:
    missing = object()
    observed = 0
    with g2lex.open(asset_path) as lexicon:
        if (
            lexicon.metadata.get("id") != dataset_id
            or lexicon.metadata.get("phoneme_encoding") != phoneme_encoding
        ):
            raise ValueError(f"typed reader metadata mismatch for {profile}")
        for record in _records(results_path):
            result = _profile_result(record, profile)
            key = record["normalized_key"]
            if result["status"] == "accepted":
                expected = result.get("phonemes")
                if lexicon.get(key, missing) != expected:
                    raise ValueError(f"typed reader round-trip mismatch for {profile}:{key}")
                observed += 1
            elif key in lexicon:
                raise ValueError(f"rejected key was packed for {profile}:{key}")
        if observed != accepted_count or len(lexicon) != accepted_count:
            raise ValueError(f"typed reader entry count mismatch for {profile}")


def package_results(
    results_path: Path,
    transform_report_path: Path,
    output_dir: Path,
    *,
    phoneme_encodings: dict[str, str],
    data_version: str = "task-0024-review-candidate",
) -> dict[str, object]:
    results_path = Path(results_path)
    transform_report_path = Path(transform_report_path)
    output_dir = Path(output_dir)
    if phoneme_encodings != PHONEME_ENCODINGS:
        raise ValueError("maintainer-approved profile-specific phoneme encoding identifiers are required")
    report = json.loads(transform_report_path.read_text(encoding="utf-8"))
    run_path = transform_report_path.parent / "run.json"
    run_manifest = json.loads(run_path.read_text(encoding="utf-8"))
    identity = run_manifest.get("identity")
    if (
        not isinstance(identity, dict)
        or run_manifest.get("run_fingerprint") != report.get("run_fingerprint")
        or identity.get("inventory_sha256") != report.get("inventory_sha256")
        or identity.get("inventory_report_sha256") != report.get("inventory_report_sha256")
    ):
        raise ValueError("transform report does not match the generation run manifest")
    transform_report_sha256 = _sha256(transform_report_path)
    if report.get("result_file", {}).get("sha256") != _sha256(results_path):
        raise ValueError("generation results do not match the transform report")
    if report.get("publication_authorized") is not False:
        raise ValueError("only an explicitly unauthorized local candidate can be packaged")
    if report.get("dataset_ids") != list(PROFILE_IDS.values()):
        raise ValueError("generation report has different dataset identities")
    if (
        report.get("quality_status") != "independent_review_required"
        or report.get("license_status") != "review_required_before_publication"
    ):
        raise ValueError("candidate quality and license status must remain explicitly unapproved")
    if output_dir.exists():
        raise FileExistsError(f"package output must be a new isolated directory: {output_dir}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir()
    try:
        assets_dir = output_dir / "assets"
        manifests_dir = output_dir / "manifests"
        staging_dir = output_dir / ".staging"
        notices_dir = output_dir / "notices"
        assets_dir.mkdir()
        manifests_dir.mkdir()
        staging_dir.mkdir()
        notices_dir.mkdir()
        cmudict_notice = _copy_cmudict_notice(notices_dir, output_dir)
        manifests = {}
        for profile, dataset_id in PROFILE_IDS.items():
            input_path = staging_dir / f"{profile}.json"
            accepted_count, status_counts = _write_input_map(results_path, input_path, profile)
            summary = report.get("summary", {}).get(profile, {})
            if (
                status_counts["accepted"] != summary.get("accepted_group_count")
                or status_counts["rejected"] != summary.get("rejected_group_count")
            ):
                raise ValueError(f"generation accounting mismatch for {profile}")
            asset_name = f"g2lex-en-us-kitten2-{profile}.g2lex"
            staged_asset = staging_dir / asset_name
            asset_path = assets_dir / asset_name
            pack_info = g2lex.pack_file(
                input_path,
                staged_asset,
                input_format="json-map",
                metadata={
                    "schema_version": 1,
                    "id": dataset_id,
                    "kind": "pronunciation",
                    "phoneme_encoding": phoneme_encodings[profile],
                    "data_version": data_version,
                    "artifact_class": "local-review-candidate",
                    "publication_authorized": False,
                    "generation_run_fingerprint": report["run_fingerprint"],
                    "transform_report_sha256": transform_report_sha256,
                },
            )
            verification = g2lex.verify_file(input_path, staged_asset, input_format="json-map")
            inspected = g2lex.inspect_file(staged_asset)
            if (
                not verification.get("lossless")
                or pack_info.get("asset_entry_count") != accepted_count
                or inspected.get("entry_count") != accepted_count
            ):
                raise ValueError(f"typed packing verification failed for {profile}")
            _verify_reader(
                results_path,
                staged_asset,
                profile,
                accepted_count,
                dataset_id,
                phoneme_encodings[profile],
            )
            os.replace(staged_asset, asset_path)
            manifest = {
                "schema_version": 1,
                "manifest_kind": "kitten2-local-review-candidate",
                "id": dataset_id,
                "profile": profile,
                "data_version": data_version,
                "phoneme_encoding": phoneme_encodings[profile],
                "phoneme_encoding_approval": "maintainer_approved",
                "consumer_compatibility_status": "actual_consumer_validation_pending",
                "generation_run_fingerprint": report["run_fingerprint"],
                "transform_report_sha256": transform_report_sha256,
                "inventory_sha256": report["inventory_sha256"],
                "inventory_report_sha256": report["inventory_report_sha256"],
                "generation_results_sha256": report["result_file"]["sha256"],
                "notices": {"cmudict_license": cmudict_notice},
                "asset": {
                    "name": asset_name,
                    "sha256": _sha256(asset_path),
                    "size": asset_path.stat().st_size,
                    "entry_count": inspected["entry_count"],
                    "logical_sha256": inspected["logical_sha256"],
                },
                "accounting": {
                    "inventory_group_count": status_counts["accepted"] + status_counts["rejected"],
                    "accepted_group_count": accepted_count,
                    "rejected_group_count": status_counts["rejected"],
                    "lossless_reader_round_trip": True,
                },
                "quality_status": report["quality_status"],
                "license_status": report["license_status"],
                "publication_authorized": False,
                "artifact_class": "local-review-candidate",
            }
            manifest_path = manifests_dir / f"en-us-kitten2-{profile}.manifest.json"
            _atomic_json(manifest_path, manifest)
            manifests[profile] = {
                "manifest": manifest_path.name,
                "manifest_sha256": _sha256(manifest_path),
                "asset": manifest["asset"],
                "verification": verification,
            }
        shutil.rmtree(staging_dir)
        package_report = {
            "schema_version": 1,
            "generation_run_fingerprint": report["run_fingerprint"],
            "transform_report_sha256": transform_report_sha256,
            "notices": {"cmudict_license": cmudict_notice},
            "consumer_compatibility_status": "actual_consumer_validation_pending",
            "profiles": manifests,
            "quality_status": report["quality_status"],
            "license_status": report["license_status"],
            "publication_authorized": False,
            "artifact_class": "local-review-candidate",
        }
        _atomic_json(output_dir / "package-report.json", package_report)
        return package_report
    except BaseException:
        shutil.rmtree(output_dir, ignore_errors=True)
        raise
