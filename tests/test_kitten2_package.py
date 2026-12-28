from __future__ import annotations

import hashlib
import json
from pathlib import Path

import g2lex
import pytest

from generators.kitten2 import package as package_module
from generators.kitten2.package import package_results


def _profile(status: str, phonemes: str | None) -> dict[str, object]:
    return {
        "status": status,
        "reasons": [] if status == "accepted" else ["empty_output"],
        "phonemes": phonemes,
        "token_ids": [0] if status == "accepted" else None,
    }


def _inputs(tmp_path: Path) -> tuple[Path, Path]:
    results = tmp_path / "results.jsonl"
    records = [
        {
            "normalized_key": "alpha",
            "profiles": {"v1": _profile("accepted", "a"), "v2": _profile("accepted", "b")},
        },
        {
            "normalized_key": "beta",
            "profiles": {"v1": _profile("rejected", None), "v2": _profile("accepted", "a")},
        },
    ]
    results.write_text("".join(json.dumps(item, sort_keys=True) + "\n" for item in records), encoding="utf-8")
    report = tmp_path / "transform-report.json"
    report.write_text(
        json.dumps(
            {
                "dataset_ids": ["en-us:kitten2-v1", "en-us:kitten2-v2"],
                "run_fingerprint": "fixture-run",
                "inventory_sha256": "fixture-inventory",
                "inventory_report_sha256": "fixture-source-report",
                "result_file": {"sha256": hashlib.sha256(results.read_bytes()).hexdigest()},
                "summary": {
                    "v1": {"accepted_group_count": 1, "rejected_group_count": 1},
                    "v2": {"accepted_group_count": 2, "rejected_group_count": 0},
                },
                "quality_status": "independent_review_required",
                "license_status": "review_required_before_publication",
                "publication_authorized": False,
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "run.json").write_text(
        json.dumps(
            {
                "run_fingerprint": "fixture-run",
                "identity": {
                    "inventory_sha256": "fixture-inventory",
                    "inventory_report_sha256": "fixture-source-report",
                },
            }
        ),
        encoding="utf-8",
    )
    return results, report


def test_package_round_trips_every_profile_entry_with_typed_reader(tmp_path: Path) -> None:
    results, report = _inputs(tmp_path)
    output = tmp_path / "candidate-package"

    package_report = package_results(
        results,
        report,
        output,
        phoneme_encodings={"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"},
    )

    assert package_report["publication_authorized"] is False
    source_notice = Path(__file__).parents[1] / "generators" / "kitten2" / "CMUDICT-LICENSE.txt"
    notice_path = output / "notices" / "CMUDICT-LICENSE.txt"
    notice_sha256 = hashlib.sha256(source_notice.read_bytes()).hexdigest()
    assert notice_path.read_bytes() == source_notice.read_bytes()
    assert package_report["notices"]["cmudict_license"] == {
        "path": "notices/CMUDICT-LICENSE.txt",
        "sha256": notice_sha256,
    }
    assert package_report["profiles"]["v1"]["asset"]["entry_count"] == 1
    assert package_report["profiles"]["v2"]["asset"]["entry_count"] == 2
    for profile, expected in {"v1": {"alpha": "a"}, "v2": {"alpha": "b", "beta": "a"}}.items():
        asset = output / "assets" / f"g2lex-en-us-kitten2-{profile}.g2lex"
        with g2lex.open(asset) as lexicon:
            assert dict(lexicon.items()) == expected
        manifest = json.loads(
            (output / "manifests" / f"en-us-kitten2-{profile}.manifest.json").read_text(encoding="utf-8")
        )
        assert manifest["notices"] == package_report["notices"]
        assert manifest["phoneme_encoding_approval"] == "maintainer_approved"
        assert manifest["consumer_compatibility_status"] == "actual_consumer_validation_pending"
        assert manifest["publication_authorized"] is False

    with pytest.raises(FileExistsError, match="new isolated directory"):
        package_results(
            results,
            report,
            output,
            phoneme_encodings={"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"},
        )


def test_package_refuses_results_tampered_after_report_creation(tmp_path: Path) -> None:
    results, report = _inputs(tmp_path)
    results.write_text(results.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="do not match"):
        package_results(
            results,
            report,
            tmp_path / "candidate-package",
            phoneme_encodings={"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"},
        )


def test_package_refuses_a_transform_report_not_bound_to_run_manifest(tmp_path: Path) -> None:
    results, report = _inputs(tmp_path)
    payload = json.loads(report.read_text(encoding="utf-8"))
    payload["run_fingerprint"] = "tampered-run"
    report.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="run manifest"):
        package_results(
            results,
            report,
            tmp_path / "candidate-package",
            phoneme_encodings={"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"},
        )



def test_package_refuses_unpinned_cmudict_notice(tmp_path: Path, monkeypatch) -> None:
    results, report = _inputs(tmp_path)
    changed_notice = tmp_path / "CMUDICT-LICENSE.txt"
    changed_notice.write_text("changed notice", encoding="utf-8")
    monkeypatch.setattr(package_module, "CMUDICT_LICENSE_PATH", changed_notice)
    output = tmp_path / "candidate-package"

    with pytest.raises(ValueError, match="does not match the pinned notice"):
        package_results(
            results,
            report,
            output,
            phoneme_encodings={"v1": "kitten2-native-v1", "v2": "kitten2-native-v2"},
        )

    assert not output.exists()



def test_package_refuses_unapproved_phoneme_encoding_ids(tmp_path: Path) -> None:
    results, report = _inputs(tmp_path)
    output = tmp_path / "candidate-package"

    with pytest.raises(ValueError, match="maintainer-approved profile-specific"):
        package_results(
            results,
            report,
            output,
            phoneme_encodings={"v1": "wrong-v1", "v2": "kitten2-native-v2"},
        )

    assert not output.exists()
