from __future__ import annotations

import pytest

from g2lex_data import build as build_module


def test_noncanonical_candidate_uses_isolated_output_dirs(tmp_path, monkeypatch) -> None:
    output_root = tmp_path / "runtime-candidate"
    captured = {}

    def fake_build(record, **kwargs):
        captured["record"] = record
        captured.update(kwargs)
        return {"id": record.id, "artifact_class": "noncanonical-runtime-candidate"}

    monkeypatch.setattr(build_module, "_build_source_record", fake_build)

    manifest = build_module.build_noncanonical_candidate(
        "en-us:gold-expanded", output_root
    )

    assert manifest["artifact_class"] == "noncanonical-runtime-candidate"
    assert captured["record"].id == "en-us:gold-expanded"
    assert captured["asset_dir"] == output_root / "assets"
    assert captured["manifest_dir"] == output_root / "manifests"
    assert captured["report_dir"] == output_root / "reports"
    assert captured["runtime_policy"] == "candidate"
    assert captured["data_version"] == "noncanonical-runtime-candidate"


def test_noncanonical_candidate_rejects_other_datasets(tmp_path) -> None:
    with pytest.raises(ValueError, match="limited to en-us:gold-expanded"):
        build_module.build_noncanonical_candidate("en-us:gold", tmp_path / "candidate")


def test_noncanonical_candidate_rejects_canonical_output_and_nonempty_dirs(tmp_path) -> None:
    with pytest.raises(ValueError, match="isolated from canonical build directories"):
        build_module.build_noncanonical_candidate(
            "en-us:gold-expanded", build_module.BUILD_DIR
        )

    output_root = tmp_path / "existing"
    output_root.mkdir()
    (output_root / "preserve.txt").write_text("leave this file alone", encoding="utf-8")
    with pytest.raises(FileExistsError, match="not empty"):
        build_module.build_noncanonical_candidate("en-us:gold-expanded", output_root)
    assert (output_root / "preserve.txt").read_text(encoding="utf-8") == "leave this file alone"
